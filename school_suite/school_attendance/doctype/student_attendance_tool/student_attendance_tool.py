import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from school_suite.permissions import in_scope
from school_suite.utils import require_module


class StudentAttendanceTool(Document):
	pass


def get_class_students(school_class, section=None):
	filters = {"status": "Active", "school_class": school_class}
	if section:
		filters["section"] = section
	students = frappe.get_all(
		"Student",
		filters,
		["name", "student_name", "roll_no", "school_class", "section"],
		order_by="roll_no, name",
	)
	return [s for s in students if in_scope(s, frappe.session.user)]


@frappe.whitelist()
def load(school_class: str, attendance_date: str, section: str | None = None):
	frappe.has_permission("Student Attendance Tool", "read", throw=True)
	marked = {
		a.student: a
		for a in frappe.get_all(
			"Student Attendance",
			{"attendance_date": attendance_date, "school_class": school_class},
			["student", "status", "remarks", "source"],
		)
	}
	rows = []
	for s in get_class_students(school_class, section):
		a = marked.get(s.name)
		rows.append(
			{
				"student": s.name,
				"student_name": s.student_name,
				"roll_no": s.roll_no,
				"status": a.status if a else "Present",
				"remarks": a.remarks if a else None,
			}
		)
	return {"students": rows, "marked": len([r for r in rows if r["student"] in marked])}


@frappe.whitelist(methods=["POST"])
def save_attendance(school_class: str, attendance_date: str, students: list | str, section: str | None = None):
	frappe.has_permission("Student Attendance Tool", "write", throw=True)
	require_module("attendance")
	if getdate(attendance_date) > getdate(today()):
		frappe.throw(_("Attendance cannot be marked for a future date"))
	allowed = {s.name for s in get_class_students(school_class, section)}
	saved = 0
	for row in frappe.parse_json(students):
		if row.get("student") not in allowed:
			frappe.throw(_("You cannot mark attendance for {0}").format(row.get("student")), frappe.PermissionError)
		if row.get("status") not in ("Present", "Late", "Absent", "Leave", "Half Day"):
			frappe.throw(_("Choose a status for {0}").format(row.get("student")))
		name = frappe.db.get_value(
			"Student Attendance", {"student": row["student"], "attendance_date": attendance_date}
		)
		doc = frappe.get_doc("Student Attendance", name) if name else frappe.new_doc("Student Attendance")
		if name and doc.status == row["status"] and (doc.remarks or "") == (row.get("remarks") or ""):
			continue
		doc.update(
			{
				"student": row["student"],
				"attendance_date": attendance_date,
				"status": row["status"],
				"remarks": row.get("remarks"),
				"source": "Manual",
			}
		)
		doc.flags.ignore_permissions = True  # checked above for the whole class
		doc.save()
		saved += 1
	return saved
