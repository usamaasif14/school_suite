"""Fee-head balances.

ERPNext records payments against whole invoices. Schools also need to know how much of each fee head
was paid. These records are always rebuilt from ERPNext's Payment Ledger, so they cannot drift from
the accounts.
"""

import frappe
from frappe.utils import flt

LEDGER, ALLOCATION = "Fee Ledger Entry", "Fee Payment Allocation"


def on_invoice_submit(doc, method=None):
	if doc.is_return or not doc.get("school_student"):
		return
	student = frappe.db.get_value("Student", doc.school_student, ["student_name", "family"], as_dict=True)
	for item in doc.items:
		if not item.get("fee_head"):
			continue
		net = flt(item.base_net_amount, 2)
		gross = flt(item.get("fee_gross")) or net
		frappe.get_doc(
			{
				"doctype": LEDGER,
				"student": doc.school_student,
				"student_name": student.student_name,
				"family": student.family,
				"session": doc.school_session,
				"school_class": doc.school_class,
				"section": doc.school_section,
				"fee_head": item.fee_head,
				"fee_month": doc.fee_month or doc.posting_date,
				"posting_date": doc.posting_date,
				"due_date": doc.due_date,
				"sales_invoice": doc.name,
				"invoice_item": item.name,
				"charge_key": item.get("fee_charge_key") or f"INVOICE|{item.name}",
				"gross_amount": gross,
				"discount_amount": gross - net,
				"net_amount": net,
				"paid_amount": 0,
				"outstanding_amount": net,
			}
		).insert(ignore_permissions=True)
	rebuild(doc.name)


def on_invoice_cancel(doc, method=None):
	if doc.is_return:
		return
	frappe.db.delete(ALLOCATION, {"sales_invoice": doc.name})
	frappe.db.delete(LEDGER, {"sales_invoice": doc.name})


def on_payment_ledger_entry(doc, method=None):
	if (
		doc.against_voucher_type == "Sales Invoice"
		and doc.voucher_no != doc.against_voucher_no
		and frappe.db.exists(LEDGER, {"sales_invoice": doc.against_voucher_no})
	):
		rebuild(doc.against_voucher_no)


def get_payments(invoice):
	return frappe.db.sql(
		"""select voucher_type, voucher_no, min(posting_date) as posting_date, -sum(amount) as amount
		from `tabPayment Ledger Entry`
		where against_voucher_type = 'Sales Invoice' and against_voucher_no = %(inv)s
			and voucher_no != %(inv)s and delinked = 0 and docstatus = 1
		group by voucher_type, voucher_no having amount > 0.004
		order by posting_date, min(creation), voucher_no""",
		{"inv": invoice},
		as_dict=True,
	)


def rebuild(invoice):
	"""Share each payment over the invoice's fee heads, in Payment Priority order."""
	entries = frappe.db.sql(
		"""select l.name, l.student, l.school_class, l.fee_head, l.net_amount
		from `tabFee Ledger Entry` l
		left join `tabFee Head` h on h.name = l.fee_head
		left join `tabSales Invoice Item` i on i.name = l.invoice_item
		where l.sales_invoice = %s order by h.display_order, i.idx for update""",
		invoice,
		as_dict=True,
	)
	if not entries:
		return
	frappe.db.delete(ALLOCATION, {"sales_invoice": invoice})
	left = {e.name: flt(e.net_amount, 2) for e in entries}
	for payment in get_payments(invoice):
		amount = flt(payment.amount, 2)
		for entry in entries:
			share = flt(min(amount, left[entry.name]), 2)
			if share <= 0:
				continue
			left[entry.name] = flt(left[entry.name] - share, 2)
			amount = flt(amount - share, 2)
			frappe.get_doc(
				{
					"doctype": ALLOCATION,
					"fee_ledger_entry": entry.name,
					"sales_invoice": invoice,
					"student": entry.student,
					"school_class": entry.school_class,
					"fee_head": entry.fee_head,
					"payment_type": payment.voucher_type,
					"payment_no": payment.voucher_no,
					"payment_date": payment.posting_date,
					"amount": share,
				}
			).insert(ignore_permissions=True)
	for entry in entries:
		frappe.db.set_value(
			LEDGER,
			entry.name,
			{"outstanding_amount": left[entry.name], "paid_amount": flt(entry.net_amount - left[entry.name], 2)},
			update_modified=False,
		)


def reconcile():
	"""Nightly check: fix any invoice whose fee-head balance differs from the accounts."""
	different = frappe.db.sql(
		"""select s.name from `tabSales Invoice` s
		join (select sales_invoice, sum(outstanding_amount) as due from `tabFee Ledger Entry` group by sales_invoice) l
			on l.sales_invoice = s.name
		where s.docstatus = 1 and abs(l.due - s.outstanding_amount) > 0.01""",
		pluck=True,
	)
	for invoice in different:
		rebuild(invoice)
	return different
