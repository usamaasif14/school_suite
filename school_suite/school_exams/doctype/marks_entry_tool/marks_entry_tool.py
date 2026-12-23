import frappe
from frappe import _
from frappe.model.document import Document

class MarksEntryTool(Document):
pass

@frappe.whitelist()
def get_students_for_marks(exam, school_class, section, subject):
filters = {"status": "Active", "school_class": school_class}
if section:
filters["section"] = section

students = frappe.get_all(
"Student",
filters=filters,
fields=["name", "student_name", "roll_no"],
order_by="roll_no, name"
)

exam_doc = frappe.get_doc("School Exam", exam)
max_marks = 100
for subj in exam_doc.subjects:
if subj.subject == subject:
max_marks = subj.max_marks
break

result = []
for student in students:
marks_doc = frappe.db.get_value(
"Student Marks",
{"exam": exam, "student": student.name, "subject": subject},
["name", "marks_obtained", "absent"],
as_dict=True
)
result.append({
"student": student.name,
"student_name": student.student_name,
"roll_no": student.roll_no,
"marks_obtained": marks_doc.marks_obtained if marks_doc else None,
"absent": marks_doc.absent if marks_doc else 0,
"max_marks": max_marks
})

return result

@frappe.whitelist(methods=["POST"])
def save_marks(exam, subject, students):
students = frappe.parse_json(students)
exam_doc = frappe.get_doc("School Exam", exam)

max_marks = 100
for subj in exam_doc.subjects:
if subj.subject == subject:
max_marks = subj.max_marks
break

saved = 0
for row in students:
if not row.get("student"):
continue

name = frappe.db.get_value(
"Student Marks",
{"exam": exam, "student": row["student"], "subject": subject}
)

doc = frappe.get_doc("Student Marks", name) if name else frappe.new_doc("Student Marks")

doc.update({
"exam": exam,
"student": row["student"],
"subject": subject,
"max_marks": max_marks,
"marks_obtained": row.get("marks_obtained") if not row.get("absent") else 0,
"absent": row.get("absent", 0)
})

doc.flags.ignore_permissions = True
doc.save()
saved += 1

return saved
