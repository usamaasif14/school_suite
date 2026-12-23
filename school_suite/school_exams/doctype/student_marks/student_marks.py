import frappe
from frappe.model.document import Document
from frappe.utils import flt

class StudentMarks(Document):
def validate(self):
if not self.absent and self.marks_obtained is not None:
if self.marks_obtained > self.max_marks:
frappe.throw(f"Marks obtained ({self.marks_obtained}) cannot exceed max marks ({self.max_marks})")
self.percentage = (self.marks_obtained / self.max_marks * 100) if self.max_marks else 0
self.calculate_grade()
elif self.absent:
self.marks_obtained = 0
self.percentage = 0
self.grade = "Absent"

def calculate_grade(self):
if not self.percentage:
return
exam = frappe.get_cached_doc("School Exam", self.exam)
if not exam.grade_scale:
return
grade_scale = frappe.get_cached_doc("Grade Scale", exam.grade_scale)
for grade in grade_scale.grades:
if flt(self.percentage) >= flt(grade.threshold):
self.grade = grade.grade_name
break
