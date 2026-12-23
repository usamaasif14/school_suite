import frappe
from frappe.model.document import Document


class AttendanceDevice(Document):
	def validate(self):
		self.serial_number = self.serial_number.strip()

	@frappe.whitelist()
	def new_api_key(self):
		"""Shown once. Used by machines that connect through the JSON API."""
		self.check_permission("write")
		key = frappe.generate_hash(length=40)
		self.api_key = key
		self.save()
		return key
