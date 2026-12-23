import re

import frappe
from frappe import _
from frappe.model.document import Document


class MessageSettings(Document):
	def validate(self):
		self.webhook_url = frappe.utils.get_url("/api/method/school_suite.communication.whatsapp.webhook")
		if self.api_version and not re.fullmatch(r"v\d+\.\d+", self.api_version):
			frappe.throw(_("API Version must look like v23.0"))
		if not self.test_mode and self.channel == "WhatsApp":
			if not (self.phone_number_id and self.access_token):
				frappe.throw(_("Enter the Phone Number ID and Access Token before turning off Test Mode"))
