import frappe
from frappe import _
from frappe.utils import date_diff, today

from school_suite.utils import normalize_phone


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.as_on = filters.as_on or today()
	conditions = ["l.outstanding_amount > 0", "l.due_date < %(as_on)s"]
	for field in ("school_class", "section", "family"):
		if filters.get(field):
			conditions.append(f"l.{field} = %({field})s")
	rows = frappe.db.sql(
		f"""select l.student, max(l.student_name) student_name, max(s.school_class) school_class,
			max(s.section) section, l.family, max(f.guardian_name) guardian_name, max(f.mobile) mobile,
			count(distinct l.sales_invoice) invoices, min(l.due_date) oldest_due,
			sum(l.outstanding_amount) outstanding
		from `tabFee Ledger Entry` l
		left join `tabStudent` s on s.name = l.student
		left join `tabSchool Family` f on f.name = l.family
		where {" and ".join(conditions)}
		group by l.student, l.family order by outstanding desc""",
		filters,
		as_dict=True,
	)
	for row in rows:
		row.days = date_diff(filters.as_on, row.oldest_due)
		row.mobile = normalize_phone(row.mobile) or row.mobile
	return [
		{"fieldname": "student", "label": _("GR No"), "fieldtype": "Link", "options": "Student", "width": 100},
		{"fieldname": "student_name", "label": _("Student"), "fieldtype": "Data", "width": 160},
		{"fieldname": "school_class", "label": _("Class"), "fieldtype": "Link", "options": "School Class", "width": 100},
		{"fieldname": "section", "label": _("Section"), "fieldtype": "Link", "options": "School Section", "width": 100},
		{"fieldname": "family", "label": _("Family"), "fieldtype": "Link", "options": "School Family", "width": 120},
		{"fieldname": "guardian_name", "label": _("Guardian"), "fieldtype": "Data", "width": 150},
		{"fieldname": "mobile", "label": _("Mobile"), "fieldtype": "Data", "width": 130},
		{"fieldname": "invoices", "label": _("Unpaid Vouchers"), "fieldtype": "Int", "width": 120},
		{"fieldname": "oldest_due", "label": _("Oldest Due Date"), "fieldtype": "Date", "width": 120},
		{"fieldname": "days", "label": _("Days Late"), "fieldtype": "Int", "width": 90, "disable_total": 1},
		{"fieldname": "outstanding", "label": _("Outstanding"), "fieldtype": "Currency", "width": 130},
	], rows
