import frappe
from frappe import _
from frappe.model.document import Document


class StudentPromotion(Document):
	def validate(self):
		if self.from_session == self.to_session:
			frappe.throw(_("Choose a different session to promote to"))
		if self.to_class and self.to_class == self.from_class:
			frappe.throw(_("To Class must be different. Use the decision Repeat for students who stay."))
		if not self.students:
			frappe.throw(_("Add at least one student"))

	@frappe.whitelist()
	def get_students(self):
		self.check_permission("write")
		self.set("students", [])
		for s in frappe.get_all(
			"Student",
			{"status": "Active", "session": self.from_session, "school_class": self.from_class},
			["name as student", "student_name"],
			order_by="roll_no, name",
		):
			self.append("students", {**s, "decision": "Promote"})

	def on_submit(self):
		closing_date = frappe.db.get_value("Academic Session", self.from_session, "end_date")
		for row in self.students:
			student = frappe.get_doc("Student", row.student)
			if student.session != self.from_session or student.school_class != self.from_class:
				frappe.throw(_("{0} is no longer in class {1}").format(row.student, self.from_class))
			leaving = row.decision == "Leave" or (row.decision == "Promote" and not self.to_class)
			if leaving:
				student.update(
					{
						"status": "Left",
						"left_date": closing_date,
						"leaving_reason": "Other" if row.decision == "Leave" else "Completed School",
					}
				)
			else:
				new_class = self.to_class if row.decision == "Promote" else self.from_class
				if row.new_section:
					section = row.new_section
				else:
					section = student.section if new_class == student.school_class else None
				student.update({"session": self.to_session, "school_class": new_class, "section": section})
			student.save()
			if not leaving:
				frappe.db.set_value(
					"Student Enrolment",
					{"student": row.student, "session": self.from_session},
					"status",
					"Promoted" if row.decision == "Promote" else "Repeated",
				)

	def before_cancel(self):
		frappe.throw(_("A promotion cannot be undone in one step. Make a new promotion or edit the students."))
