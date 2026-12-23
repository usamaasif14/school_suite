import frappe
from frappe import _


def execute(filters=None):
	rows = frappe.db.sql(
		"""select s.school_class, s.section, sum(s.gender = 'Male') boys, sum(s.gender = 'Female') girls, count(*) total
		from `tabStudent` s left join `tabSchool Class` c on c.name = s.school_class
		where s.status = 'Active'
		group by s.school_class, s.section order by max(c.display_order), s.school_class, s.section""",
		as_dict=True,
	)
	return [
		{"fieldname": "school_class", "label": _("Class"), "fieldtype": "Link", "options": "School Class", "width": 160},
		{"fieldname": "section", "label": _("Section"), "fieldtype": "Link", "options": "School Section", "width": 160},
		{"fieldname": "boys", "label": _("Boys"), "fieldtype": "Int", "width": 100},
		{"fieldname": "girls", "label": _("Girls"), "fieldtype": "Int", "width": 100},
		{"fieldname": "total", "label": _("Total"), "fieldtype": "Int", "width": 100},
	], rows
