import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class AcademicSession(Document):
	def validate(self):
		if getdate(self.start_date) >= getdate(self.end_date):
			frappe.throw(_("End Date must be after Start Date"))
