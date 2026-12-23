"""Exam result calculation, merit lists, and report card generation."""

import frappe
from frappe.utils import flt

def calculate_result(exam, student, school_class=None):
"""Calculate total marks, percentage, grade and position for a student in an exam."""
marks = frappe.get_all(
"Student Marks",
filters={"exam": exam, "student": student},
fields=["subject", "marks_obtained", "max_marks", "percentage", "grade", "absent"]
)

if not marks:
return None

total_obtained = sum(flt(m.marks_obtained) for m in marks if not m.absent)
total_max = sum(flt(m.max_marks) for m in marks)
overall_percentage = (total_obtained / total_max * 100) if total_max else 0

exam_doc = frappe.get_cached_doc("School Exam", exam)
passing_percentage = flt(exam_doc.passing_percentage) or 33

# Check if passed
passed = True
for m in marks:
if m.absent:
passed = False
break
subject_passing = (flt(m.percentage) >= passing_percentage)
if not subject_passing:
passed = False
break

# Calculate grade
grade = None
if exam_doc.grade_scale:
grade_scale = frappe.get_cached_doc("Grade Scale", exam_doc.grade_scale)
for g in grade_scale.grades:
if overall_percentage >= flt(g.threshold):
grade = g.grade_name
break

result = {
"exam": exam,
"student": student,
"total_obtained": total_obtained,
"total_max": total_max,
"percentage": overall_percentage,
"grade": grade,
"status": "Passed" if passed else "Failed",
"subjects": marks
}

return result

def calculate_class_positions(exam, school_class, section=None):
"""Calculate position/rank for all students in a class."""
filters = {"school_class": school_class}
if section:
filters["section"] = section

students = frappe.get_all("Student", filters={"status": "Active", **filters}, pluck="name")

results = []
for student in students:
result = calculate_result(exam, student, school_class)
if result and result["status"] == "Passed":
results.append({
"student": student,
"percentage": result["percentage"],
"total_obtained": result["total_obtained"]
})

# Sort by percentage descending
results.sort(key=lambda x: flt(x["percentage"]), reverse=True)

# Assign positions
positions = {}
current_position = 1
for idx, r in enumerate(results):
positions[r["student"]] = current_position
if idx < len(results) - 1 and results[idx + 1]["percentage"] != r["percentage"]:
current_position = idx + 2

return positions

def get_marksheet(exam, student):
"""Generate marksheet data for a student."""
student_doc = frappe.get_doc("Student", student)
exam_doc = frappe.get_doc("School Exam", exam)

result = calculate_result(exam, student, student_doc.school_class)
if not result:
return None

# Get position
positions = calculate_class_positions(exam, student_doc.school_class, student_doc.section)
position = positions.get(student)

return {
"student": student_doc.as_dict(),
"exam": exam_doc.as_dict(),
"result": result,
"position": position,
"total_students": len(positions)
}

@frappe.whitelist()
def get_student_result(exam, student):
"""API endpoint to get student result."""
return get_marksheet(exam, student)
