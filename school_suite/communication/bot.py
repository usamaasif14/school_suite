"""Chat bot for parents: fees, attendance, notices, complaints. English, Urdu and Roman Urdu.

A parent is recognised only by the phone number WhatsApp reports, and sees only their own family's
data. Answers come straight from the database, so the bot cannot invent figures.
"""

import re

import frappe
from frappe.utils import add_days, flt, format_date, formatdate, get_first_day, now_datetime, today

from school_suite.attendance.engine import summary
from school_suite.communication.messages import add_to_queue, conf
from school_suite.fees.engine import money, outstanding_invoices
from school_suite.utils import module_enabled, normalize_phone

KEEP_MESSAGES = 100

TEXT = {
	"English": {
		"menu": "Assalam-o-Alaikum {name}! How can I help you?\n1. Fees\n2. Attendance\n3. Notices\n4. Complaint or message to the office\n5. School contact\n6. Change language\n\nReply with a number.",
		"unknown_number": "This number is not registered with the school. Please ask the school office to add it.",
		"not_understood": "Sorry, I did not understand that.",
		"no_dues": "No fees are due. Thank you!",
		"dues": "Fees due:",
		"total": "Total: {amount}",
		"due": "due {date}",
		"overdue": "overdue since {date}",
		"attendance": "Attendance:",
		"today": "Today: {status}",
		"not_marked": "not marked yet",
		"month": "This month: Present {p}, Late {l}, Absent {a}, Leave {v}",
		"no_children": "No active student is linked to this number.",
		"notices": "Latest notices:",
		"no_notices": "There are no new notices.",
		"ask_complaint": "Please write your message for the school office. Send 0 to cancel.",
		"complaint_saved": "Thank you. Your message was sent to the office. Reference: {ref}",
		"cancelled": "Cancelled.",
		"contact": "Please contact the school office during school hours.",
		"language": "Choose a language:\n1. English\n2. اردو\n3. Roman Urdu",
		"language_set": "Language changed to English.",
		"off": "This service is not available.",
		"Present": "Present", "Late": "Late", "Absent": "Absent", "Leave": "Leave", "Half Day": "Half day",
	},
	"Urdu": {
		"menu": "السلام علیکم {name}! میں آپ کی کیا مدد کر سکتا ہوں؟\n1. فیس\n2. حاضری\n3. نوٹس\n4. شکایت یا دفتر کے لیے پیغام\n5. سکول سے رابطہ\n6. زبان تبدیل کریں\n\nنمبر لکھ کر جواب دیں۔",
		"unknown_number": "یہ نمبر سکول میں رجسٹرڈ نہیں ہے۔ براہ کرم سکول کے دفتر سے رابطہ کریں۔",
		"not_understood": "معذرت، میں سمجھ نہیں سکا۔",
		"no_dues": "کوئی فیس واجب الادا نہیں۔ شکریہ!",
		"dues": "واجب الادا فیس:",
		"total": "کل: {amount}",
		"due": "آخری تاریخ {date}",
		"overdue": "{date} سے تاخیر",
		"attendance": "حاضری:",
		"today": "آج: {status}",
		"not_marked": "ابھی نہیں لگی",
		"month": "اس ماہ: حاضر {p}، تاخیر {l}، غیر حاضر {a}، چھٹی {v}",
		"no_children": "اس نمبر سے کوئی طالب علم منسلک نہیں۔",
		"notices": "تازہ نوٹس:",
		"no_notices": "کوئی نیا نوٹس نہیں ہے۔",
		"ask_complaint": "دفتر کے لیے اپنا پیغام لکھیں۔ منسوخ کرنے کے لیے 0 بھیجیں۔",
		"complaint_saved": "شکریہ۔ آپ کا پیغام دفتر کو بھیج دیا گیا۔ حوالہ نمبر: {ref}",
		"cancelled": "منسوخ کر دیا گیا۔",
		"contact": "براہ کرم سکول کے اوقات میں دفتر سے رابطہ کریں۔",
		"language": "زبان منتخب کریں:\n1. English\n2. اردو\n3. Roman Urdu",
		"language_set": "زبان اردو کر دی گئی ہے۔",
		"off": "یہ سہولت دستیاب نہیں ہے۔",
		"Present": "حاضر", "Late": "تاخیر سے", "Absent": "غیر حاضر", "Leave": "چھٹی", "Half Day": "آدھا دن",
	},
	"Roman Urdu": {
		"menu": "Assalam-o-Alaikum {name}! Main aap ki kya madad kar sakta hoon?\n1. Fees\n2. Hazri\n3. Notice\n4. Shikayat ya office ke liye paigham\n5. School se rabta\n6. Zaban tabdeel karein\n\nNumber likh kar jawab dein.",
		"unknown_number": "Yeh number school mein registered nahi hai. Baraye meharbani school office se rabta karein.",
		"not_understood": "Maazrat, main samajh nahi saka.",
		"no_dues": "Koi fees baqi nahi hai. Shukriya!",
		"dues": "Baqi fees:",
		"total": "Total: {amount}",
		"due": "aakhri tareekh {date}",
		"overdue": "{date} se late",
		"attendance": "Hazri:",
		"today": "Aaj: {status}",
		"not_marked": "abhi nahi lagi",
		"month": "Is mahine: Hazir {p}, Late {l}, Ghair hazir {a}, Chutti {v}",
		"no_children": "Is number se koi student munsalik nahi.",
		"notices": "Taza notice:",
		"no_notices": "Koi naya notice nahi hai.",
		"ask_complaint": "Office ke liye apna paigham likhein. Cancel karne ke liye 0 bhejein.",
		"complaint_saved": "Shukriya. Aap ka paigham office ko bhej diya gaya. Reference: {ref}",
		"cancelled": "Cancel kar diya gaya.",
		"contact": "Baraye meharbani school ke auqat mein office se rabta karein.",
		"language": "Zaban muntakhib karein:\n1. English\n2. اردو\n3. Roman Urdu",
		"language_set": "Zaban Roman Urdu kar di gayi hai.",
		"off": "Yeh sahoolat dastiyab nahi hai.",
		"Present": "Hazir", "Late": "Late", "Absent": "Ghair hazir", "Leave": "Chutti", "Half Day": "Aadha din",
	},
}

# Checked in this order; the first match wins.
INTENTS = [
	("complaint", r"\b(4|complain\w*|complaint|shikayat|shikayt|message|paigham|problem|masla)\b|شکایت|پیغام|مسئلہ"),
	("language", r"\b(6|language|zaban|zuban|urdu|english)\b|زبان|اردو"),
	("fees", r"\b(1|fee|fees|fess|dues|due|voucher|challan|balance|baqaya|baqi|payment)\b|فیس|بقایا|واجبات"),
	("attendance", r"\b(2|attendance|hazri|haazri|hazir|absent|present|late|chutti)\b|حاضری|حاضر|چھٹی"),
	("notices", r"\b(3|notice|notices|news|circular|elan|ailan)\b|نوٹس|اعلان"),
	("contact", r"\b(5|contact|phone|number|address|office|rabta|pata|timing|timings)\b|رابطہ|دفتر|پتہ"),
	("menu", r"\b(0|hi|hello|hey|menu|start|help|salam|salaam|assalam\w*|aoa|asalam\w*)\b|سلام|مینو|مدد"),
]
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
LANGUAGES = {"1": "English", "2": "Urdu", "3": "Roman Urdu"}


def find_intent(text):
	text = text.translate(DIGITS).lower().strip()
	# A digit only means a menu choice when it is the whole message ("class 5 fee" is about fees).
	if not re.fullmatch(r"\d[.)]?", text):
		text = re.sub(r"\d", " ", text)
	for intent, pattern in INTENTS:
		if re.search(pattern, text):
			return intent
	return None


def find_family(mobile):
	"""The family with this number. If two families share it, nobody's data is shown."""
	local = mobile[-10:]
	matches = {
		f.name
		for f in frappe.db.sql(
			"""select name, mobile, whatsapp, mother_mobile from `tabSchool Family`
			where mobile like %(n)s or whatsapp like %(n)s or mother_mobile like %(n)s""",
			{"n": f"%{local}"},
			as_dict=True,
		)
		if mobile in {normalize_phone(f.mobile), normalize_phone(f.whatsapp), normalize_phone(f.mother_mobile)}
	}
	return matches.pop() if len(matches) == 1 else None


def receive(mobile, text, provider_id=None):
	"""An incoming message. Saves it, works out the answer and queues the reply."""
	mobile = re.sub(r"\D", "", mobile or "")
	if not mobile or not module_enabled("bot"):
		return None
	if provider_id and frappe.db.exists("Bot Message", {"provider_id": provider_id}):
		return None  # the provider sent the same message twice
	name = frappe.db.get_value("Bot Conversation", {"mobile": mobile}, for_update=True)
	chat = frappe.get_doc("Bot Conversation", name) if name else frappe.new_doc("Bot Conversation")
	family = find_family(mobile)
	if not name:
		chat.mobile = mobile
		chat.language = (
			(family and frappe.db.get_value("School Family", family, "preferred_language"))
			or frappe.db.get_single_value("School Settings", "default_language")
			or "English"
		)
	chat.family = family
	chat.last_message_at = now_datetime()
	add_message(chat, "In", text, provider_id)
	reply = answer(chat, text)
	add_message(chat, "Out", reply)
	chat.flags.ignore_permissions = True
	chat.save()
	send_reply(chat, reply)
	return reply


def add_message(chat, direction, text, provider_id=None):
	chat.append(
		"messages",
		{"direction": direction, "message": text[:4000], "sent_at": now_datetime(), "provider_id": provider_id},
	)
	if len(chat.messages) > KEEP_MESSAGES:
		chat.set("messages", chat.messages[-KEEP_MESSAGES:])


def send_reply(chat, text):
	log = add_to_queue(chat.mobile, text, "WhatsApp", event="Chat Reply", family=chat.family)
	frappe.enqueue("school_suite.communication.messages.send_now", queue="short", enqueue_after_commit=True, name=log)


def answer(chat, text):
	"""The reply for a message. Changes chat.state / chat.language but sends nothing."""
	t = TEXT[chat.language or "English"]
	if not chat.family:
		return t["unknown_number"]
	family = frappe.get_doc("School Family", chat.family)
	clean = text.translate(DIGITS).strip()

	if chat.state == "complaint" and clean:
		chat.state = None
		if clean == "0":
			return t["cancelled"]
		complaint = frappe.get_doc(
			{"doctype": "School Complaint", "family": family.name, "description": clean[:2000], "source": "Chat Bot"}
		).insert(ignore_permissions=True)
		chat.needs_reply = 1
		return t["complaint_saved"].format(ref=complaint.name)

	if chat.state == "language":
		chat.state = None
		if clean in LANGUAGES:
			chat.language = LANGUAGES[clean]
			family.db_set("preferred_language", chat.language)
			t = TEXT[chat.language]
			return t["language_set"] + "\n\n" + t["menu"].format(name=family.guardian_name)

	intent = find_intent(clean)
	if intent in ("complaint", "language"):
		chat.state = intent
		return t["ask_complaint" if intent == "complaint" else "language"]
	if intent == "fees":
		return fees_answer(family, t)
	if intent == "attendance":
		return attendance_answer(family, t)
	if intent == "notices":
		return notices_answer(family, t)
	if intent == "contact":
		return conf().office_message or t["contact"]
	menu = t["menu"].format(name=family.guardian_name)
	return menu if intent == "menu" or not clean else t["not_understood"] + "\n\n" + menu


def children(family):
	return frappe.get_all(
		"Student", {"family": family.name, "status": "Active"}, ["name", "student_name", "school_class"], order_by="name"
	)


def fees_answer(family, t):
	if not module_enabled("fees"):
		return t["off"]
	invoices = outstanding_invoices(family.name)
	if not invoices:
		return t["no_dues"]
	lines = [t["dues"]]
	for i in invoices[:15]:
		when = t["overdue" if str(i.due_date) < today() else "due"].format(date=format_date(i.due_date))
		month = formatdate(i.fee_month, "MMM yyyy") if i.fee_month else ""
		lines.append(f"- {i.student_name or ''} {month}: {money(i.outstanding)} ({when})")
	lines.append(t["total"].format(amount=money(sum(flt(i.outstanding) for i in invoices))))
	return "\n".join(lines)


def attendance_answer(family, t):
	if not module_enabled("attendance"):
		return t["off"]
	students = children(family)
	if not students:
		return t["no_children"]
	lines = [t["attendance"]]
	for s in students:
		status = frappe.db.get_value("Student Attendance", {"student": s.name, "attendance_date": today()}, "status")
		count = summary(s.name, get_first_day(today()), today())
		lines += [
			f"\n{s.student_name} ({s.school_class})",
			t["today"].format(status=t.get(status, status) if status else t["not_marked"]),
			t["month"].format(
				p=count.get("Present", 0) + count.get("Half Day", 0),
				l=count.get("Late", 0),
				a=count.get("Absent", 0),
				v=count.get("Leave", 0),
			),
		]
	return "\n".join(lines)


def notices_answer(family, t):
	classes = {s.school_class for s in children(family)}
	found = []
	for n in frappe.get_all(
		"School Notice",
		{"docstatus": 1, "publish_date": ("between", [add_days(today(), -30), today()])},
		["name", "title", "body", "publish_date", "all_classes"],
		order_by="publish_date desc, creation desc",
	):
		if n.all_classes or classes & set(frappe.get_all("Fee Run Class", {"parent": n.name}, pluck="school_class")):
			found.append(f"\n{n.title} ({format_date(n.publish_date)})\n{n.body}")
		if len(found) == 3:
			break
	return "\n".join([t["notices"], *found]) if found else t["no_notices"]


@frappe.whitelist(methods=["POST"])
def try_bot(family: str, message: str, state: str | None = None):
	"""Lets the office see how the bot would answer, without messaging anyone or saving anything."""
	frappe.has_permission("School Family", "write", doc=family, throw=True)
	chat = frappe._dict(
		family=family,
		state=state,
		language=frappe.db.get_value("School Family", family, "preferred_language") or "English",
	)
	frappe.db.savepoint("try_bot")
	reply = answer(chat, message)
	frappe.db.rollback(save_point="try_bot")
	return {"reply": reply, "state": chat.state}
