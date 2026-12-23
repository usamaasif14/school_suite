import frappe
from frappe import _
from frappe.utils import get_last_day, getdate

from school_suite.utils import month_start

CODES = {"Present": "P", "Late": "L", "Absent": "A", "Leave": "LV", "Half Day": "HD"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.month or not filters.school_class:
		return [], []
	start = month_start(filters.month)
	end = getdate(get_last_day(start))
	conditions = {"school_class": filters.school_class, "status": "Active"}
	if filters.section:
		conditions["section"] = filters.section
	# get_list applies the teacher's class limits
	students = frappe.get_list(
		"Student", conditions, ["name", "student_name", "roll_no"], order_by="roll_no, name", limit_page_length=0
	)
	marks = {}
	if students:
		for a in frappe.get_all(
			"Student Attendance",
			{"student": ("in", [s.name for s in students]), "attendance_date": ("between", [start, end])},
			["student", "attendance_date", "status"],
		):
			marks[a.student, getdate(a.attendance_date).day] = CODES[a.status]
	columns = [
		{"fieldname": "roll_no", "label": _("Roll No"), "fieldtype": "Data", "width": 70},
		{"fieldname": "student", "label": _("GR No"), "fieldtype": "Link", "options": "Student", "width": 90},
		{"fieldname": "student_name", "label": _("Student"), "fieldtype": "Data", "width": 150},
	]
	days = range(1, end.day + 1)
	columns += [{"fieldname": f"d{d}", "label": str(d), "fieldtype": "Data", "width": 45} for d in days]
	columns += [{"fieldname": c.lower(), "label": _(label), "fieldtype": "Int", "width": 75} for label, c in CODES.items()]
	rows = []
	for s in students:
		row = {"roll_no": s.roll_no, "student": s.name, "student_name": s.student_name}
		row.update({c.lower(): 0 for c in CODES.values()})
		for d in days:
			if code := marks.get((s.name, d)):
				row[f"d{d}"] = code
				row[code.lower()] += 1
		rows.append(row)
	return columns, rows
