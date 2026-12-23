import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.from_date or not filters.to_date:
		frappe.throw(_("Choose the From and To dates"))
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be before To Date"))
	by_class = " and school_class = %(school_class)s" if filters.school_class else ""
	billed = frappe.db.sql(
		f"""select fee_head, sum(gross_amount) gross, sum(discount_amount) discount, sum(net_amount) net,
			sum(outstanding_amount) outstanding
		from `tabFee Ledger Entry` where posting_date between %(from_date)s and %(to_date)s {by_class}
		group by fee_head""",
		filters,
		as_dict=True,
	)
	received = dict(
		frappe.db.sql(
			f"""select fee_head, sum(amount) from `tabFee Payment Allocation`
			where payment_date between %(from_date)s and %(to_date)s {by_class} group by fee_head""",
			filters,
		)
	)
	billed = {row.fee_head: row for row in billed}
	rows = []
	for head in frappe.get_all("Fee Head", pluck="name", order_by="display_order, name"):
		if head in billed or head in received:
			rows.append({"fee_head": head, **billed.get(head, {}), "received": flt(received.get(head))})
	money = lambda name, label: {"fieldname": name, "label": label, "fieldtype": "Currency", "width": 170}  # noqa: E731
	return [
		{"fieldname": "fee_head", "label": _("Fee Head"), "fieldtype": "Link", "options": "Fee Head", "width": 180},
		money("gross", _("Billed")),
		money("discount", _("Discount")),
		money("net", _("Net Billed")),
		money("outstanding", _("Still Unpaid From These Bills")),
		money("received", _("Received In This Period")),
	], rows
