import frappe
from frappe import _
from frappe.model.document import Document

from school_suite.communication.messages import queue


class SchoolNotice(Document):
	def validate(self):
		if not self.all_classes and not self.classes:
			frappe.throw(_("Choose at least one class"))

	def on_submit(self):
		if self.send_message:
			frappe.enqueue(send_notice, queue="long", enqueue_after_commit=True, notice=self.name)


def send_notice(notice):
	doc = frappe.get_doc("School Notice", notice)
	filters = {"status": "Active"}
	if not doc.all_classes:
		filters["school_class"] = ("in", [c.school_class for c in doc.classes])
	families = set(frappe.get_all("Student", filters, pluck="family"))
	for family in sorted(families):
		queue("School Notice", family, {"title": doc.title, "notice": doc.body}, dedupe_key=f"notice|{notice}|{family}")
