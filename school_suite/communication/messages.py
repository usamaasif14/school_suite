"""Message queue. Nothing is sent while a user waits: messages are queued, then sent every minute."""

import re

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, now_datetime, today

from school_suite.communication import whatsapp
from school_suite.utils import module_enabled, normalize_phone

FIELD = {"English": "english", "Urdu": "urdu", "Roman Urdu": "roman"}
PLACEHOLDER = re.compile(r"\{(\w+)\}")
MAX_ATTEMPTS = 3


def conf():
	return frappe.get_cached_doc("Message Settings")


def fill(template, values):
	"""Plain replacement only, so template text can never run code."""
	return PLACEHOLDER.sub(lambda m: str(values.get(m[1], "")), template or "")


def queue(event, family, values, student=None, dedupe_key=None):
	"""Queue a template message to a family. Returns the Message Log name, or None if nothing was queued."""
	if not module_enabled("messaging"):
		return None
	template = frappe.db.get_value("Message Template", {"event": event, "enabled": 1}, "*", as_dict=True)
	if not template:
		return None
	person = frappe.db.get_value(
		"School Family", family, ["mobile", "whatsapp", "preferred_language", "receive_messages"], as_dict=True
	)
	if not person or not person.receive_messages:
		return None
	language = person.preferred_language or "English"
	body = template.get(f"body_{FIELD[language]}")
	if not body:
		language, body = "English", template.body_english
	settings = conf()
	channel = settings.channel or "WhatsApp"
	mobile = normalize_phone(person.whatsapp or person.mobile if channel == "WhatsApp" else person.mobile)
	text = fill(body, values)
	if settings.signature:
		text += f"\n{settings.signature}"
	return add_to_queue(
		mobile,
		text,
		channel,
		event=event,
		family=family,
		student=student,
		dedupe_key=dedupe_key,
		template_name=template.get(f"whatsapp_{FIELD[language]}"),
		template_language="ur" if language == "Urdu" else "en",
		template_values=frappe.as_json([str(values.get(k, "")) for k in PLACEHOLDER.findall(body)]),
	)


def add_to_queue(mobile, text, channel, dedupe_key=None, **extra):
	if dedupe_key and frappe.db.exists("Message Log", {"dedupe_key": dedupe_key}):
		return None
	log = frappe.get_doc(
		{
			"doctype": "Message Log",
			"mobile": mobile,
			"message": text,
			"channel": channel,
			"status": "Queued" if mobile else "Failed",
			"error": None if mobile else _("No valid phone number"),
			"send_after": now_datetime(),
			"dedupe_key": dedupe_key or None,
			**extra,
		}
	).insert(ignore_permissions=True)
	return log.name


def cancel_queued(dedupe_key):
	frappe.db.set_value("Message Log", {"dedupe_key": dedupe_key, "status": "Queued"}, "status", "Cancelled")


def dispatch(limit=60):
	settings = conf()
	# A worker that died half way: do not resend, the parent may already have the message.
	frappe.db.sql(
		"""update `tabMessage Log` set status = 'Failed', error = 'Interrupted while sending'
		where status = 'Sending' and modified < %s""",
		add_to_date(now_datetime(), minutes=-10),
	)
	if daily_limit := cint(settings.daily_limit):
		sent = frappe.db.count(
			"Message Log", {"status": ("in", ["Sent", "Delivered", "Read"]), "modified": (">=", today())}
		)
		limit = min(limit, max(0, daily_limit - sent))
	names = limit and frappe.db.sql(
		"""select name from `tabMessage Log` where status = 'Queued' and send_after <= %s
		order by creation limit %s for update skip locked""",
		(now_datetime(), limit),
		pluck=True,
	)
	if not names:
		return 0
	frappe.db.set_value("Message Log", {"name": ("in", names)}, "status", "Sending")
	if not frappe.in_test:
		frappe.db.commit()
	for name in names:
		deliver(frappe.get_doc("Message Log", name), settings)
		if not frappe.in_test:
			frappe.db.commit()
	return len(names)


def deliver(log, settings):
	attempts = cint(log.attempts) + 1
	if settings.test_mode:
		log.db_set({"status": "Test", "attempts": attempts})
		return
	try:
		if log.channel == "WhatsApp":
			provider_id = whatsapp.send(log, settings)
		else:
			provider_id = send_sms(log)
		log.db_set({"status": "Sent", "attempts": attempts, "provider_id": provider_id, "error": None})
	except Exception as e:
		frappe.clear_messages()
		error = frappe.utils.strip_html(str(e))[:500]
		permanent = isinstance(e, whatsapp.PermanentError)
		if log.channel == "WhatsApp" and settings.sms_fallback and (permanent or attempts >= MAX_ATTEMPTS):
			log.db_set({"channel": "SMS", "status": "Queued", "attempts": 0, "error": error})
		elif permanent or attempts >= MAX_ATTEMPTS:
			log.db_set({"status": "Failed", "attempts": attempts, "error": error})
		else:
			retry = add_to_date(now_datetime(), minutes=5 * attempts)
			log.db_set({"status": "Queued", "attempts": attempts, "error": error, "send_after": retry})


def send_sms(log):
	"""Uses the gateway configured in Frappe's own SMS Settings, so any HTTP provider works."""
	from frappe.core.doctype.sms_settings.sms_settings import send_via_gateway

	if not frappe.db.get_single_value("SMS Settings", "sms_gateway_url"):
		raise whatsapp.PermanentError(_("SMS Settings are not filled in"))
	send_via_gateway({"receiver_list": [log.mobile], "message": (log.message or "").encode(), "success_msg": False})
	return None


def send_now(name):
	"""Send one message without waiting for the next minute. Used for chat replies."""
	status = frappe.db.get_value("Message Log", name, "status", for_update=True)
	if status != "Queued":
		return
	frappe.db.set_value("Message Log", name, "status", "Sending")
	if not frappe.in_test:
		frappe.db.commit()
	deliver(frappe.get_doc("Message Log", name), conf())
