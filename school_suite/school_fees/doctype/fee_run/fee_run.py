import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from school_suite.fees import engine
from school_suite.utils import month_start, require_module, settings


class FeeRun(Document):
	def validate(self):
		require_module("fees")
		self.fee_month = month_start(self.fee_month)
		start, end = frappe.db.get_value("Academic Session", self.session, ["start_date", "end_date"])
		if not month_start(start) <= self.fee_month <= getdate(end):
			frappe.throw(_("Fee Month is outside session {0}").format(self.session))
		if getdate(self.due_date) < getdate(self.posting_date):
			frappe.throw(_("Due Date cannot be before the Posting Date"))
		if not self.all_classes and not self.classes:
			frappe.throw(_("Choose at least one class"))
		if self.run_type == "Custom" and (not self.fee_head or flt(self.amount) <= 0):
			frappe.throw(_("Choose a Fee Head and an Amount"))
		conf = settings()
		if self.run_type == "Late Fee" and not (conf.late_fee_head and flt(conf.late_fee_amount) > 0):
			frappe.throw(_("Set the Late Fee Head and Late Fee Amount in School Settings"))
		if self.run_type == "Absent Fine" and not (conf.absent_fine_head and flt(conf.absent_fine_amount) > 0):
			frappe.throw(_("Set the Absent Fine Head and Absent Fine Per Day in School Settings"))

	@frappe.whitelist()
	def preview(self):
		"""What would be billed, without billing it."""
		self.check_permission("read")
		plans, rows = {}, []
		for student in engine.get_students(self):
			if student.school_class not in plans:
				plans[student.school_class] = engine.get_plan(self.session, student.school_class)
			charges = engine.get_charges(self, student, plans[student.school_class])
			if charges:
				rows.append(
					{
						"student": f"{student.name} {student.student_name}",
						"school_class": student.school_class,
						"heads": ", ".join(c.fee_head for c in charges),
						"discount": sum(c.discount for c in charges),
						"net": sum(c.gross - c.discount for c in charges),
					}
				)
		return {"rows": rows[:200], "count": len(rows), "total": sum(r["net"] for r in rows)}

	def on_submit(self):
		self.start()

	@frappe.whitelist()
	def start(self):
		"""Also used to continue after errors: students already billed are skipped."""
		self.check_permission("submit")
		if self.docstatus != 1:
			frappe.throw(_("Submit the Fee Run first"))
		if self.status in ("Queued", "Running"):
			frappe.throw(_("This Fee Run is already in progress"))
		self.db_set("status", "Queued")
		frappe.enqueue(
			"school_suite.fees.engine.generate",
			queue="long",
			timeout=3600,
			job_id=f"fee-run-{self.name}",
			deduplicate=True,
			enqueue_after_commit=True,
			run_name=self.name,
		)

	def on_cancel(self):
		if self.status in ("Queued", "Running"):
			frappe.throw(_("Wait until the Fee Run has finished"))
		self.ignore_linked_doctypes = ("Sales Invoice", "GL Entry", "Payment Ledger Entry")
		paid = frappe.db.sql(
			"""select count(*) from `tabSales Invoice`
			where fee_run = %s and docstatus = 1 and outstanding_amount < grand_total""",
			self.name,
		)[0][0]
		if paid:
			frappe.throw(_("{0} invoice(s) already have payments, so this Fee Run cannot be cancelled").format(paid))
		for name in frappe.get_all("Sales Invoice", {"fee_run": self.name, "docstatus": 1}, pluck="name"):
			invoice = frappe.get_doc("Sales Invoice", name)
			invoice.flags.ignore_permissions = True
			invoice.cancel()
		self.db_set({"status": "Cancelled", "invoices_created": 0, "total_billed": 0})
