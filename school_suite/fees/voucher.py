import frappe
from frappe.utils import flt, formatdate

from school_suite.utils import settings


def get_voucher(invoice):
	"""Everything the fee voucher needs. Used by the print format."""
	doc = frappe.get_doc("Sales Invoice", invoice) if isinstance(invoice, str) else invoice
	student = frappe.db.get_value(
		"Student", doc.school_student, ["name", "student_name", "guardian_name", "roll_no", "family"], as_dict=True
	) or frappe._dict()
	arrears = flt(
		frappe.db.sql(
			"""select sum(outstanding_amount) from `tabSales Invoice`
			where school_student = %s and docstatus = 1 and name != %s and outstanding_amount > 0
				and (due_date < %s or (due_date = %s and creation < %s))""",
			(doc.school_student, doc.name, doc.due_date, doc.due_date, doc.creation),
		)[0][0]
	)
	return frappe._dict(
		student=student,
		month=formatdate(doc.fee_month or doc.posting_date, "MMMM yyyy"),
		lines=[
			frappe._dict(
				head=i.get("fee_head") or i.item_name,
				gross=flt(i.get("fee_gross")) or flt(i.amount),
				discount=flt(i.get("fee_discount")),
				net=flt(i.amount),
			)
			for i in doc.items
		],
		arrears=arrears,
		payable=arrears + flt(doc.outstanding_amount),
		note=settings().voucher_note,
		copies=["School Copy", "Bank Copy", "Parent Copy"],
	)
