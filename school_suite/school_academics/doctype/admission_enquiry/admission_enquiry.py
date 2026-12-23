import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import today

from school_suite.utils import settings


class AdmissionEnquiry(Document):
	@frappe.whitelist()
	def admit(self, family: str | None = None):
		"""Creates the family (unless one is chosen) and the student."""
		self.check_permission("write")
		if self.student:
			frappe.throw(_("Already admitted as {0}").format(self.student))
		frappe.has_permission("Student", "create", throw=True)
		if not family:
			family = frappe.get_doc(
				{
					"doctype": "School Family",
					"guardian_name": self.guardian_name,
					"mobile": self.mobile,
					"email": self.email,
					"address": self.address,
					"preferred_language": settings().default_language or "English",
				}
			).insert().name
		student = frappe.get_doc(
			{
				"doctype": "Student",
				"student_name": self.student_name,
				"gender": self.gender,
				"date_of_birth": self.date_of_birth,
				"family": family,
				"session": settings().current_session,
				"school_class": self.applying_class,
				"previous_school": self.previous_school,
				"admission_date": today(),
			}
		).insert()
		self.db_set({"student": student.name, "status": "Admitted"})
		return student.name
