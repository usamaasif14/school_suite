"""Student Portal - Students can login and view their own data."""

import frappe
from frappe import _
from frappe.utils import today, get_first_day

@frappe.whitelist()
def get_student_portal_data():
	"""Get all data for logged-in student."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please login to access the portal"), frappe.PermissionError)
	
	# Find student linked to this user
	student = frappe.db.get_value("Student", {"portal_user": user, "status": "Active"})
	if not student:
		frappe.throw(_("No student record found for this user"), frappe.PermissionError)
	
	student_doc = frappe.get_doc("Student", student)
	
	return {
		"profile": get_student_profile(student_doc),
		"attendance": get_my_attendance(student),
		"fees": get_my_fees(student_doc),
		"results": get_my_results(student),
		"notices": get_my_notices(student_doc),
		"timetable": get_my_timetable(student_doc)
	}

def get_student_profile(student_doc):
	"""Get student profile information."""
	return {
		"name": student_doc.name,
		"student_name": student_doc.student_name,
		"gr_number": student_doc.gr_number,
		"school_class": student_doc.school_class,
		"section": student_doc.section,
		"roll_no": student_doc.roll_no,
		"date_of_birth": student_doc.date_of_birth,
		"gender": student_doc.gender,
		"blood_group": student_doc.blood_group,
		"image": student_doc.image,
		"guardian_name": student_doc.guardian_name,
		"mobile": student_doc.mobile
	}

def get_my_attendance(student):
	"""Get attendance summary for logged-in student."""
	from school_suite.attendance.engine import summary
	
	# Today's attendance
	today_attendance = frappe.db.get_value(
		"Student Attendance",
		{"student": student, "attendance_date": today()},
		["status", "check_in", "check_out", "late_minutes"],
		as_dict=True
	)
	
	# This month summary
	month_summary = summary(student, get_first_day(today()), today())
	
	# Last 10 days
	recent = frappe.get_all(
		"Student Attendance",
		filters={"student": student},
		fields=["attendance_date", "status", "check_in", "check_out", "late_minutes"],
		order_by="attendance_date desc",
		limit=10
	)
	
	return {
		"today": today_attendance,
		"month": month_summary,
		"recent": recent
	}

def get_my_fees(student_doc):
	"""Get fee information for student."""
	# Outstanding invoices
	outstanding = frappe.get_all(
		"Sales Invoice",
		filters={
			"customer": student_doc.family,
			"docstatus": 1,
			"outstanding_amount": (">", 0)
		},
		fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount"],
		order_by="due_date"
	)
	
	# Payment history
	payments = frappe.get_all(
		"Fee Collection",
		filters={"family": student_doc.family, "docstatus": 1},
		fields=["name", "posting_date", "total_amount", "mode_of_payment"],
		order_by="posting_date desc",
		limit=5
	)
	
	return {
		"outstanding": outstanding,
		"total_due": sum(inv.outstanding_amount for inv in outstanding),
		"payments": payments
	}

def get_my_results(student):
	"""Get exam results for student."""
	# Get all exam results grouped by exam
	marks = frappe.get_all(
		"Student Marks",
		filters={"student": student},
		fields=["exam", "subject", "marks_obtained", "max_marks", "percentage", "grade", "absent"],
		order_by="creation desc"
	)
	
	# Group by exam
	exam_results = {}
	for mark in marks:
		if mark.exam not in exam_results:
			exam_doc = frappe.get_cached_doc("School Exam", mark.exam)
			exam_results[mark.exam] = {
				"exam_name": exam_doc.exam_name,
				"term": exam_doc.term,
				"subjects": [],
				"total_obtained": 0,
				"total_max": 0
			}
		exam_results[mark.exam]["subjects"].append(mark)
		if not mark.absent:
			exam_results[mark.exam]["total_obtained"] += mark.marks_obtained or 0
		exam_results[mark.exam]["total_max"] += mark.max_marks or 0
	
	# Calculate percentages
	for exam in exam_results.values():
		if exam["total_max"] > 0:
			exam["percentage"] = (exam["total_obtained"] / exam["total_max"]) * 100
		else:
			exam["percentage"] = 0
	
	return list(exam_results.values())

def get_my_notices(student_doc):
	"""Get notices for student's class."""
	notices = frappe.get_all(
		"School Notice",
		filters={
			"docstatus": 1,
			"publish_date": ("<=", today())
		},
		fields=["name", "title", "body", "publish_date", "all_classes"],
		order_by="publish_date desc",
		limit=10
	)
	
	# Filter for student's class
	relevant = []
	for notice in notices:
		if notice.all_classes:
			relevant.append(notice)
		else:
			notice_classes = set(frappe.get_all("Fee Run Class", {"parent": notice.name}, pluck="school_class"))
			if student_doc.school_class in notice_classes:
				relevant.append(notice)
	
	return relevant

def get_my_timetable(student_doc):
	"""Get timetable for student's class (placeholder for future implementation)."""
	# This will be implemented in Phase 2 when timetable module is added
	return []

@frappe.whitelist()
def download_my_marksheet(exam):
	"""Download marksheet for an exam."""
	user = frappe.session.user
	student = frappe.db.get_value("Student", {"portal_user": user, "status": "Active"})
	
	if not student:
		frappe.throw(_("Access denied"), frappe.PermissionError)
	
	# Verify student has results for this exam
	has_results = frappe.db.exists("Student Marks", {"student": student, "exam": exam})
	if not has_results:
		frappe.throw(_("No results found for this exam"), frappe.ValidationError)
	
	# Generate marksheet (this would use a print format)
	from school_suite.school_exams.engine import get_marksheet
	marksheet_data = get_marksheet(exam, student)
	
	return marksheet_data

@frappe.whitelist()
def update_my_profile(mobile=None, emergency_contact=None):
	"""Update limited profile fields."""
	user = frappe.session.user
	student = frappe.db.get_value("Student", {"portal_user": user, "status": "Active"})
	
	if not student:
		frappe.throw(_("Access denied"), frappe.PermissionError)
	
	student_doc = frappe.get_doc("Student", student)
	
	if mobile:
		student_doc.mobile = mobile
	if emergency_contact:
		student_doc.emergency_contact = emergency_contact
	
	student_doc.save(ignore_permissions=True)
	
	return {"success": True}
