import frappe
from frappe import _
from frappe.model.document import Document

from school_suite.utils import normalize_phone


class SchoolFamily(Document):
	def validate(self):
		for field in ("mobile", "whatsapp", "mother_mobile"):
			if self.get(field) and not normalize_phone(self.get(field)):
				frappe.throw(_("{0} is not a valid phone number").format(_(self.meta.get_label(field))))
		if self.is_new() and self.nic:
			other = frappe.db.get_value("School Family", {"nic": self.nic, "name": ("!=", self.name)})
			if other:
				frappe.msgprint(_("Family {0} has the same National ID").format(other), indicator="orange")

	def after_insert(self):
		self.ensure_customer()

	def on_update(self):
		if self.customer and self.has_value_changed("guardian_name") and not self.flags.in_insert:
			frappe.db.set_value("Customer", self.customer, "customer_name", self.guardian_name)

	def ensure_customer(self):
		"""Families are billed as ERPNext customers."""
		if self.customer:
			return self.customer
		group = "School Families"
		if not frappe.db.exists("Customer Group", group):
			root = frappe.db.get_value("Customer Group", {"is_group": 1, "parent_customer_group": ("in", ("", None))})
			frappe.get_doc(
				{"doctype": "Customer Group", "customer_group_name": group, "parent_customer_group": root}
			).insert(ignore_permissions=True)
		customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": self.guardian_name,
				"customer_type": "Individual",
				"customer_group": group,
				"territory": frappe.db.get_value("Territory", {"parent_territory": ("in", ("", None))}),
			}
		)
		customer.flags.ignore_permissions = True
		customer.flags.ignore_mandatory = True
		customer.insert()
		self.db_set("customer", customer.name)
		return customer.name
