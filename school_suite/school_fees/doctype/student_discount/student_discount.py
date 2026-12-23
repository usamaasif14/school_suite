import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class StudentDiscount(Document):
	def validate(self):
		if flt(self.value) <= 0:
			frappe.throw(_("Discount must be more than zero"))
		if self.discount_type == "Percentage" and flt(self.value) > 100:
			frappe.throw(_("Discount cannot be more than 100%"))
		if self.to_date and getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date must be after From Date"))
