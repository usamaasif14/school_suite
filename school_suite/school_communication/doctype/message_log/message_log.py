import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class MessageLog(Document):
	@frappe.whitelist()
	def resend(self):
		if not {"System Manager", "School Admin", "School Office"} & set(frappe.get_roles()):
			raise frappe.PermissionError
		if self.status not in ("Failed", "Cancelled", "Test"):
			frappe.throw(_("Only failed, cancelled or test messages can be sent again"))
		if not self.mobile:
			frappe.throw(_("No valid phone number"))
		self.db_set({"status": "Queued", "attempts": 0, "error": None, "send_after": now_datetime()})
