"""Parent Portal - Parents can login and view their children's data."""

import frappe
from frappe import _
from frappe.utils import getdate, today, get_first_day, get_last_day

@frappe.whitelist()
def get_portal_data():
	"""Get all data for logged-in parent."""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please login to access the portal"), frappe.PermissionError)
	
	# Find family linked to this user
	family = frappe.db.get_value("School Family", {"portal_user": user})
	if not family:
		frappe.throw(_("No family record found for this user"), frappe.PermissionError)
	
	family_doc = frappe.get_doc("School Family", family)
	
	# Get children
	students = frappe.get_all(
		"Student",
		filters={"family": family, "status": "Active"},
		fields=["name", "student_name", "school_class", "section", "roll_no", "date_of_birth", "image"]
	)
	
	return {
		"family": family_doc.as_dict(),
		"students": students,
		"fees": get_family_fees(family),
		"attendance": get_students_attendance(students),
		"notices": get_notices(students),
		"complaints": get_family_complaints(family)
	}

def get_family_fees(family):
	"""Get outstanding fees and payment history."""
	from school_suite.fees.engine import outstanding_invoices
	
	outstanding = outstanding_invoices(family)
	
	# Get payment history (last 10)
	payments = frappe.get_all(
		"Fee Collection",
		filters={"family": family, "docstatus": 1},
		fields=["name", "posting_date", "total_amount", "mode_of_payment"],
		order_by="posting_date desc",
		limit=10
	)
	
	return {
		"outstanding": outstanding,
		"total_due": sum(inv.outstanding for inv in outstanding),
		"payment_history": payments
	}

def get_students_attendance(students):
	"""Get attendance summary for all children."""
	from school_suite.attendance.engine import summary
	
	result = {}
	for student in students:
		# Today's attendance
		today_attendance = frappe.db.get_value(
			"Student Attendance",
			{"student": student.name, "attendance_date": today()},
			["status", "check_in", "check_out"],
			as_dict=True
		)
		
		# This month summary
		month_summary = summary(student.name, get_first_day(today()), today())
		
		result[student.name] = {
			"today": today_attendance,
			"month": month_summary
		}
	
	return result

def get_notices(students):
	"""Get latest notices for student's classes."""
	classes = {s.school_class for s in students}
	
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
	
	# Filter notices for student's classes
	relevant = []
	for notice in notices:
		if notice.all_classes:
			relevant.append(notice)
		else:
			notice_classes = set(frappe.get_all("Fee Run Class", {"parent": notice.name}, pluck="school_class"))
			if classes & notice_classes:
				relevant.append(notice)
	
	return relevant

def get_family_complaints(family):
	"""Get complaints filed by family."""
	return frappe.get_all(
		"School Complaint",
		filters={"family": family},
		fields=["name", "subject", "description", "status", "creation"],
		order_by="creation desc",
		limit=10
	)

@frappe.whitelist()
def get_student_results(student):
	"""Get exam results for a student."""
	user = frappe.session.user
	
	# Verify parent has access to this student
	family = frappe.db.get_value("School Family", {"portal_user": user})
	student_family = frappe.db.get_value("Student", student, "family")
	
	if family != student_family:
		frappe.throw(_("You don't have permission to view this student"), frappe.PermissionError)
	
	# Get all exam results
	exams = frappe.get_all(
		"Student Marks",
		filters={"student": student},
		fields=["exam", "subject", "marks_obtained", "max_marks", "percentage", "grade", "absent"],
		order_by="creation desc"
	)
	
	# Group by exam
	exam_results = {}
	for mark in exams:
		if mark.exam not in exam_results:
			exam_results[mark.exam] = {
				"exam": mark.exam,
				"subjects": []
			}
		exam_results[mark.exam]["subjects"].append(mark)
	
	return list(exam_results.values())

@frappe.whitelist()
def download_fee_voucher(invoice):
	"""Download fee voucher PDF."""
	user = frappe.session.user
	family = frappe.db.get_value("School Family", {"portal_user": user})
	
	# Verify access
	invoice_family = frappe.db.get_value("Sales Invoice", invoice, "customer")
	if family != invoice_family:
		frappe.throw(_("Access denied"), frappe.PermissionError)
	
	# Return PDF
	from frappe.utils.print_format import download_pdf
	return download_pdf("Sales Invoice", invoice, "Fee Voucher")

@frappe.whitelist()
def file_complaint(subject, description):
	"""File a new complaint."""
	user = frappe.session.user
	family = frappe.db.get_value("School Family", {"portal_user": user})
	
	if not family:
		frappe.throw(_("No family record found"), frappe.PermissionError)
	
	complaint = frappe.get_doc({
		"doctype": "School Complaint",
		"family": family,
		"subject": subject,
		"description": description,
		"source": "Parent Portal"
	})
	complaint.insert(ignore_permissions=True)
	
	return complaint.name

@frappe.whitelist()
def request_leave(student, from_date, to_date, reason):
	"""Submit leave request for student."""
	user = frappe.session.user
	family = frappe.db.get_value("School Family", {"portal_user": user})
	student_family = frappe.db.get_value("Student", student, "family")
	
	if family != student_family:
		frappe.throw(_("Access denied"), frappe.PermissionError)
	
	# Create leave attendance records
	from frappe.utils import date_diff, add_days
	
	current_date = getdate(from_date)
	end_date = getdate(to_date)
	
	created = []
	while current_date <= end_date:
		# Check if attendance already exists
		existing = frappe.db.exists("Student Attendance", {
			"student": student,
			"attendance_date": current_date
		})
		
		if not existing:
			attendance = frappe.get_doc({
				"doctype": "Student Attendance",
				"student": student,
				"attendance_date": current_date,
				"status": "Leave",
				"remarks": f"Leave requested by parent: {reason}",
				"source": "Parent Portal"
			})
			attendance.insert(ignore_permissions=True)
			created.append(str(current_date))
		
		current_date = add_days(current_date, 1)
	
	return {"success": True, "dates": created}
