"""Two ways for attendance machines to connect.

1. ZKTeco-style "ADMS / Cloud Server" push. In the machine's Cloud Server menu, enter the site's
   address. The machine then posts to /iclock/cdata by itself.
2. JSON API for any other machine or a small bridge program:
   POST /api/method/school_suite.attendance.device_protocol.push
   Header X-Device-Key: <API Key of the Attendance Device>
   {"serial_number": "...", "punches": [{"user_id": "12", "time": "2026-01-31 07:55:00", "direction": "In"}]}
"""

import hmac
import json

import frappe
from frappe.utils import get_datetime, now_datetime
from werkzeug.wrappers import Response

from school_suite.attendance.engine import record_punch

PATHS = ("cdata", "getrequest", "devicecmd", "ping", "registry", "push")
DIRECTIONS = {"0": "In", "1": "Out", "2": "Out", "3": "In", "4": "In", "5": "Out"}


def text(body, status=200):
	return Response(body, status=status, content_type="text/plain; charset=utf-8")


def get_device(serial_number):
	"""The enabled device, or None if it is not registered or is calling from another address."""
	name = serial_number and frappe.db.get_value(
		"Attendance Device", {"serial_number": serial_number, "enabled": 1}
	)
	if not name:
		return None
	device = frappe.get_doc("Attendance Device", name)
	if device.allowed_ip and device.allowed_ip.strip() != frappe.local.request_ip:
		return None
	return device


def seen(device, punched=False):
	values = {"last_seen": now_datetime()}
	if punched:
		values["last_punch"] = now_datetime()
	device.db_set(values, update_modified=False)


def parse_attlog(body):
	"""Each line: user id, time, in/out code, verify mode, ... separated by tabs."""
	for line in (body or "").splitlines():
		parts = line.strip("\r\n ").split("\t")
		if len(parts) < 2:
			continue
		try:
			when = get_datetime(parts[1].strip())
		except Exception:
			continue
		if when:
			yield parts[0].strip(), when, DIRECTIONS.get(parts[2].strip()) if len(parts) > 2 else None


class DeviceRenderer:
	def __init__(self, path, http_status_code=None):
		self.path = (path or "").strip("/ ")

	def can_render(self):
		if not self.path.startswith("iclock/"):
			return False
		return self.path.removeprefix("iclock/").removesuffix(".aspx") in PATHS

	def render(self):
		request = frappe.local.request
		action = self.path.removeprefix("iclock/").removesuffix(".aspx")
		device = get_device(request.args.get("SN"))
		if not device:
			return text("ERROR: device not registered", 403)

		if action == "cdata" and request.method == "GET":
			seen(device)
			response = text(
				"\n".join(
					[
						f"GET OPTION FROM: {device.serial_number}",
						"ATTLOGStamp=None",
						"OPERLOGStamp=9999",
						"ATTPHOTOStamp=9999",
						"ErrorDelay=60",
						"Delay=30",
						"TransTimes=00:00;12:00",
						"TransInterval=1",
						"TransFlag=TransData AttLog",
						"Realtime=1",
						"Encrypt=None",
						"",
					]
				)
			)
		elif action == "cdata" and request.args.get("table", "").upper() == "ATTLOG":
			count = 0
			for user_id, when, _code in parse_attlog(request.get_data(as_text=True)):
				# The in/out code is only right if people press the key, so it is not trusted.
				record_punch(device, user_id, when)
				count += 1
			seen(device, punched=True)
			response = text(f"OK: {count}")
		else:
			seen(device)
			response = text("OK")
		frappe.db.commit()  # devices also use GET, which Frappe does not commit
		return response


@frappe.whitelist(allow_guest=True, methods=["POST"])
def push(serial_number: str, punches: list | str):
	device = get_device(serial_number)
	expected = device and device.get_password("api_key", raise_exception=False)
	given = frappe.get_request_header("X-Device-Key") or ""
	if not expected or not hmac.compare_digest(expected.encode(), given.encode()):
		raise frappe.AuthenticationError
	punches = json.loads(punches) if isinstance(punches, str) else punches
	if len(punches) > 5000:
		frappe.throw("Send at most 5000 punches at a time")
	saved = sum(
		bool(
			record_punch(
				device,
				p.get("user_id"),
				p.get("time"),
				p.get("direction") if p.get("direction") in ("In", "Out") else None,
			)
		)
		for p in punches
	)
	seen(device, punched=True)
	return {"received": len(punches), "new": saved}
