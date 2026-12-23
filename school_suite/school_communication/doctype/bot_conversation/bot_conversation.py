import frappe
from frappe import _
from frappe.model.document import Document

from school_suite.communication.bot import add_message, send_reply
from school_suite.communication.whatsapp import in_service_window


class BotConversation(Document):
	@frappe.whitelist()
	def send_office_reply(self):
		self.check_permission("write")
		text = (self.reply or "").strip()
		if not text:
			frappe.throw(_("Write a reply first"))
		if not in_service_window(self.mobile):
			frappe.throw(_("WhatsApp only allows a reply within 24 hours of the parent's last message"))
		add_message(self, "Out", text)
		self.reply, self.needs_reply = None, 0
		self.save()
		send_reply(self, text)
