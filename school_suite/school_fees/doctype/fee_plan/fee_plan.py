import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class FeePlan(Document):
	def validate(self):
		seen = set()
		for row in self.items:
			if row.fee_head in seen:
				frappe.throw(_("Fee Head {0} is listed twice").format(row.fee_head))
			seen.add(row.fee_head)
			if flt(row.amount) <= 0:
				frappe.throw(_("Row {0}: Amount must be more than zero").format(row.idx))
			frequency = frappe.db.get_value("Fee Head", row.fee_head, "frequency")
			if frequency == "Annual" and not row.charge_month:
				frappe.throw(_("Row {0}: choose the month in which {1} is charged").format(row.idx, row.fee_head))
			if frequency == "Occasional":
				frappe.throw(_("Row {0}: {1} is an Occasional head. Use a Custom fee run.").format(row.idx, row.fee_head))
