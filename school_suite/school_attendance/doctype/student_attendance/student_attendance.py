import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import format_date, format_time, getdate, today

from school_suite.communication.messages import cancel_queued, queue


class StudentAttendance(Document):
	def autoname(self):
		self.name = f"{self.student}-{getdate(self.attendance_date)}"

	def validate(self):
		if getdate(self.attendance_date) > getdate(today()):
			frappe.throw(_("Attendance cannot be marked for a future date"))
		if self.is_new():
			student = frappe.db.get_value("Student", self.student, ["session", "school_class", "section"], as_dict=True)
			self.update(student)
		elif self.has_value_changed("status") and not self.has_value_changed("source") and self.source != "Manual":
			# A person corrected a machine record: keep their decision.
			if not self.flags.ignore_permissions:
				self.source = "Manual"
		if self.status == "Absent":
			self.check_in = self.check_out = None
		if self.status != "Late":
			self.late_minutes = 0

	def on_update(self):
		if getdate(self.attendance_date) != getdate(today()):
			return
		before = self.get_doc_before_save()
		key = f"absent|{self.name}"
		if before and before.status == "Absent" and self.status != "Absent":
			cancel_queued(key)
		if not before or before.status != self.status:
			if self.status == "Absent":
				self.notify("Student Absent", key)
			elif self.status == "Late":
				self.notify("Student Late", f"late|{self.name}", self.check_in)
		if self.check_in and self.status == "Present" and not (before and before.check_in):
			self.notify("Student Arrived", f"arrived|{self.name}", self.check_in)
		if self.check_out and not (before and before.check_out):
			self.notify("Student Left School", f"left|{self.name}", self.check_out)

	def notify(self, event, key, time=None):
		student = frappe.db.get_value("Student", self.student, ["student_name", "family"], as_dict=True)
		queue(
			event,
			student.family,
			{
				"student_name": student.student_name,
				"class_name": self.school_class,
				"date": format_date(self.attendance_date),
				"time": format_time(time, "h:mm a") if time else "",
				"minutes": self.late_minutes or 0,
			},
			student=self.student,
			dedupe_key=key,
		)
