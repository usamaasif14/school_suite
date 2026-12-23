import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import getseries
from frappe.utils import getdate

from school_suite.attendance.engine import check_device_id
from school_suite.communication.messages import queue
from school_suite.utils import settings


class Student(Document):
	def autoname(self):
		if not self.gr_number:
			prefix = settings().gr_prefix or ""
			while True:
				self.gr_number = prefix + getseries(f"STUDENT-GR-{prefix}", 5)
				if not frappe.db.exists("Student", self.gr_number):
					break
		self.gr_number = self.gr_number.strip()
		self.name = self.gr_number

	def validate(self):
		if self.date_of_birth and getdate(self.date_of_birth) >= getdate(self.admission_date):
			frappe.throw(_("Date of Birth must be before the Admission Date"))
		if self.section and frappe.db.get_value("School Section", self.section, "school_class") != self.school_class:
			frappe.throw(_("Section {0} does not belong to class {1}").format(self.section, self.school_class))
		self.device_user_id = (self.device_user_id or "").strip() or None
		if self.status == "Active":
			self.left_date = self.leaving_reason = None
			check_device_id(self.device_user_id, student=self.name)
		if not self.class_admitted_in:
			self.class_admitted_in = self.school_class
		if not self.is_new() and self.has_value_changed("family"):
			if frappe.db.exists("Fee Ledger Entry", {"student": self.name}):
				frappe.throw(_("The family cannot be changed after fees were billed. Cancel the invoices first."))

	def after_insert(self):
		queue(
			"Student Welcome",
			self.family,
			{"student_name": self.student_name, "class_name": self.school_class, "gr_number": self.name},
			student=self.name,
			dedupe_key=f"welcome|{self.name}",
		)

	def on_update(self):
		self.sync_enrolment()

	def sync_enrolment(self):
		"""One enrolment per session keeps the class history."""
		name = frappe.db.get_value("Student Enrolment", {"student": self.name, "session": self.session})
		doc = frappe.get_doc("Student Enrolment", name) if name else frappe.new_doc("Student Enrolment")
		doc.update(
			{
				"student": self.name,
				"session": self.session,
				"school_class": self.school_class,
				"section": self.section,
				"roll_no": self.roll_no,
				"status": "Left" if self.status == "Left" else "Active",
			}
		)
		doc.flags.ignore_permissions = True
		doc.save()

	def on_trash(self):
		if frappe.db.exists("Fee Ledger Entry", {"student": self.name}):
			frappe.throw(_("Students with fee records cannot be deleted. Set the status to Left."))
		for doctype in ("Student Enrolment", "Student Attendance"):
			frappe.db.delete(doctype, {"student": self.name})
