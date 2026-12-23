"""Teachers only see students of the classes and sections they are in charge of."""

import frappe

WIDE_ROLES = {"System Manager", "School Admin", "School Accountant", "School Office"}


def is_restricted(user) -> bool:
	return user != "Administrator" and not (WIDE_ROLES & set(frappe.get_roles(user)))


def teacher_scope(user):
	"""(classes, sections) the user is in charge of."""
	employee = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"})
	if not employee:
		return [], []
	return (
		frappe.get_all("School Class", {"class_teacher": employee}, pluck="name"),
		frappe.get_all("School Section", {"class_teacher": employee}, pluck="name"),
	)


def _query(table, user):
	user = user or frappe.session.user
	if not is_restricted(user):
		return ""
	classes, sections = teacher_scope(user)
	parts = []
	for field, values in (("school_class", classes), ("section", sections)):
		if values:
			parts.append(f"`tab{table}`.`{field}` in ({', '.join(frappe.db.escape(v) for v in values)})")
	return f"({' or '.join(parts)})" if parts else "1=0"


def student_query(user=None):
	return _query("Student", user)


def student_attendance_query(user=None):
	return _query("Student Attendance", user)


def in_scope(doc, user) -> bool:
	if not is_restricted(user):
		return True
	classes, sections = teacher_scope(user)
	return doc.get("school_class") in classes or bool(doc.get("section") and doc.get("section") in sections)


def student_has_permission(doc, ptype=None, user=None, **kwargs):
	return in_scope(doc, user or frappe.session.user)


def student_attendance_has_permission(doc, ptype=None, user=None, **kwargs):
	return in_scope(doc, user or frappe.session.user)
