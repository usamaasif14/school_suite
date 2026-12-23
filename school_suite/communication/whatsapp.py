"""WhatsApp Business through Meta's official Cloud API."""

import hashlib
import hmac
import json

import frappe
import requests
from frappe import _
from frappe.utils import add_to_date, now_datetime
from werkzeug.wrappers import Response


class PermanentError(Exception):
	"""Retrying will not help."""


def in_service_window(mobile):
	"""Free text is only allowed within 24 hours of the parent's last message."""
	last = frappe.db.get_value("Bot Conversation", {"mobile": mobile}, "last_message_at")
	return bool(last and last > add_to_date(now_datetime(), hours=-23, minutes=-50))


def send(log, settings):
	token = settings.get_password("access_token", raise_exception=False)
	if not (token and settings.phone_number_id):
		raise PermanentError(_("WhatsApp is not set up in Message Settings"))
	payload = {"messaging_product": "whatsapp", "to": log.mobile}
	if in_service_window(log.mobile):
		payload.update({"type": "text", "text": {"body": log.message[:4096]}})
	elif log.template_name:
		template = {"name": log.template_name, "language": {"code": log.template_language or "en"}}
		values = json.loads(log.template_values or "[]")
		if values:
			template["components"] = [
				# Meta rejects empty values and line breaks inside template values
				{"type": "body", "parameters": [{"type": "text", "text": " ".join(v.split()) or "-"} for v in values]}
			]
		payload.update({"type": "template", "template": template})
	else:
		raise PermanentError(_("This message needs an approved WhatsApp template name in Message Template"))

	response = requests.post(
		f"https://graph.facebook.com/{settings.api_version or 'v23.0'}/{settings.phone_number_id}/messages",
		headers={"Authorization": f"Bearer {token}"},
		json=payload,
		timeout=20,
	)
	if response.ok:
		return response.json()["messages"][0]["id"]
	try:
		message = response.json()["error"]["message"]
	except Exception:
		message = response.text[:300]
	error = f"WhatsApp {response.status_code}: {message}"
	if response.status_code == 429 or response.status_code >= 500:
		raise Exception(error)
	raise PermanentError(error)


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def webhook():
	settings = frappe.get_cached_doc("Message Settings")
	request = frappe.local.request
	if request.method == "GET":
		expected = settings.get_password("verify_token", raise_exception=False)
		given = request.args.get("hub.verify_token") or ""
		if expected and hmac.compare_digest(expected.encode(), given.encode()):
			return Response(request.args.get("hub.challenge") or "", content_type="text/plain")
		raise frappe.PermissionError

	secret = settings.get_password("app_secret", raise_exception=False)
	body = request.get_data()
	signature = request.headers.get("X-Hub-Signature-256") or ""
	if not secret or not hmac.compare_digest(
		"sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(), signature
	):
		raise frappe.PermissionError
	handle_event(json.loads(body))
	return "ok"


def handle_event(data):
	from school_suite.communication import bot

	for entry in data.get("entry", []):
		for change in entry.get("changes", []):
			value = change.get("value", {})
			for status in value.get("statuses", []):
				update_status(status)
			for message in value.get("messages", []):
				kind = message.get("type")
				text = message.get("text", {}).get("body") if kind == "text" else None
				if kind == "button":
					text = message.get("button", {}).get("text")
				bot.receive(message.get("from"), text or "", message.get("id"))


def update_status(status):
	new = {"sent": "Sent", "delivered": "Delivered", "read": "Read", "failed": "Failed"}.get(status.get("status"))
	log = frappe.db.get_value("Message Log", {"provider_id": status.get("id")}, ["name", "status"], as_dict=True)
	order = ["Sent", "Delivered", "Read"]
	if not log or not new:
		return
	if new == "Failed":
		error = (status.get("errors") or [{}])[0].get("title")
		frappe.db.set_value("Message Log", log.name, {"status": new, "error": error})
	elif log.status not in order or order.index(new) > order.index(log.status):
		frappe.db.set_value("Message Log", log.name, "status", new)
