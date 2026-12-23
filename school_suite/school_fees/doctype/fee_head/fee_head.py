from frappe.model.document import Document

from school_suite.fees.heads import ensure_item


class FeeHead(Document):
	def before_save(self):
		self.item = ensure_item(self)
