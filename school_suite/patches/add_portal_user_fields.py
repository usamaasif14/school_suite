"""Add portal_user field to Student and School Family."""

import frappe

def execute():
	# Add portal_user field to Student
	if not frappe.db.exists("Custom Field", {"dt": "Student", "fieldname": "portal_user"}):
		frappe.get_doc({
			"doctype": "Custom Field",
			"dt": "Student",
			"fieldname": "portal_user",
			"fieldtype": "Link",
			"label": "Portal User",
			"options": "User",
			"insert_after": "student_email",
			"read_only": 1
		}).insert(ignore_permissions=True)
	
	# Add portal_user field to School Family
	if not frappe.db.exists("Custom Field", {"dt": "School Family", "fieldname": "portal_user"}):
		frappe.get_doc({
			"doctype": "Custom Field",
			"dt": "School Family",
			"fieldname": "portal_user",
			"fieldtype": "Link",
			"label": "Portal User",
			"options": "User",
			"insert_after": "email",
			"read_only": 1
		}).insert(ignore_permissions=True)
	
	frappe.db.commit()
