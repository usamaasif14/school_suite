import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today

from school_suite.communication.messages import queue
from school_suite.fees.engine import money, outstanding_invoices
from school_suite.utils import require_module, settings


class FeeCollection(Document):
	def validate(self):
		require_module("fees")
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount Received must be more than zero"))
		if getdate(self.posting_date) > getdate(today()):
			frappe.throw(_("Posting Date cannot be in the future"))
		if self.student and frappe.db.get_value("Student", self.student, "family") != self.family:
			frappe.throw(_("Student {0} does not belong to this family").format(self.student))
		self.allocate()

	def allocate(self):
		"""Oldest dues first. Anything left over is kept as an advance for the next fee."""
		self.set("invoices", [])
		self.total_due, left = 0, flt(self.amount, 2)
		for row in outstanding_invoices(self.family, self.student):
			due = flt(row.outstanding, 2)
			share = min(left, due)
			left = flt(left - share, 2)
			self.total_due += due
			self.append(
				"invoices",
				{
					"sales_invoice": row.sales_invoice,
					"student_name": row.student_name,
					"fee_month": row.fee_month,
					"outstanding": due,
					"allocated": share,
				},
			)
		self.advance_amount = left
		self.remaining_due = flt(self.total_due - (flt(self.amount) - left), 2)

	@frappe.whitelist()
	def get_dues(self):
		self.check_permission("read")
		if self.family:
			self.allocate()

	def before_submit(self):
		# Lock the family so that two cashiers cannot settle the same dues at once.
		frappe.db.get_value("School Family", self.family, "name", for_update=True)
		self.allocate()

	def on_submit(self):
		self.db_set("payment_entry", self.make_payment_entry().name)
		queue(
			"Fee Receipt",
			self.family,
			{
				"guardian_name": self.guardian_name,
				"amount": money(self.amount),
				"receipt": self.name,
				"balance": money(self.remaining_due),
			},
			dedupe_key=f"receipt|{self.name}",
		)

	def make_payment_entry(self):
		from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_mode_of_payment_account
		from erpnext.accounts.party import get_party_account

		company = settings().company
		customer = frappe.db.get_value("School Family", self.family, "customer")
		paid_to = (get_mode_of_payment_account(self.mode_of_payment, company) or {}).get("account")
		if not paid_to:
			frappe.throw(_("Set an account for {0} in Mode of Payment").format(self.mode_of_payment))
		payment = frappe.new_doc("Payment Entry")
		payment.update(
			{
				"payment_type": "Receive",
				"company": company,
				"posting_date": self.posting_date,
				"mode_of_payment": self.mode_of_payment,
				"party_type": "Customer",
				"party": customer,
				"paid_from": get_party_account("Customer", customer, company),
				"paid_to": paid_to,
				"paid_amount": self.amount,
				"received_amount": self.amount,
				"source_exchange_rate": 1,
				"target_exchange_rate": 1,
				"reference_no": self.reference_no or self.name,
				"reference_date": self.posting_date,
				"fee_collection": self.name,
				"references": [
					{
						"reference_doctype": "Sales Invoice",
						"reference_name": row.sales_invoice,
						"allocated_amount": row.allocated,
					}
					for row in self.invoices
					if flt(row.allocated) > 0
				],
			}
		)
		payment.flags.ignore_permissions = True
		payment.insert()
		payment.submit()
		return payment

	def on_cancel(self):
		self.ignore_linked_doctypes = ("Payment Entry", "GL Entry", "Payment Ledger Entry")
		if self.payment_entry and frappe.db.get_value("Payment Entry", self.payment_entry, "docstatus") == 1:
			payment = frappe.get_doc("Payment Entry", self.payment_entry)
			payment.flags.ignore_permissions = True
			payment.flags.ignore_links = True
			payment.cancel()
