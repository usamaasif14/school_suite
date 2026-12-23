import frappe
from frappe import _
from frappe.model.document import Document

from school_suite.communication.defaults import TEMPLATES
from school_suite.communication.messages import PLACEHOLDER


class MessageTemplate(Document):
	def validate(self):
		if self.event not in TEMPLATES:
			frappe.throw(_("{0} is not a message event").format(self.event))
		self.placeholders = TEMPLATES[self.event][0]
		allowed = {p.strip() for p in self.placeholders.split(",")}
		for field in ("body_english", "body_urdu", "body_roman"):
			unknown = set(PLACEHOLDER.findall(self.get(field) or "")) - allowed
			if unknown:
				frappe.throw(
					_("{0}: unknown placeholder {1}. You can use: {2}").format(
						_(self.meta.get_label(field)), ", ".join(sorted(unknown)), self.placeholders
					)
				)
