import frappe
from frappe.model.document import Document

class GradeScale(Document):
def validate(self):
# Sort grades by threshold descending
self.grades = sorted(self.grades, key=lambda x: float(x.threshold or 0), reverse=True)
