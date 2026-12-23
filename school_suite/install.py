import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from school_suite.communication.defaults import TEMPLATES
from school_suite.utils import ROLES


def ro(fieldname, label, fieldtype="Link", options=None, **kw):
	return {
		"fieldname": fieldname, "label": label, "fieldtype": fieldtype, "options": options,
		"read_only": 1, "no_copy": 1, "print_hide": 1, **kw,
	}  # fmt: skip


CUSTOM_FIELDS = {
	"Sales Invoice": [
		{"fieldname": "school_section_break", "label": "School", "fieldtype": "Section Break", "insert_after": "remarks",
		 "collapsible": 1, "depends_on": "eval:doc.school_student"},
		ro("school_student", "Student", options="Student", insert_after="school_section_break", in_standard_filter=1, search_index=1),
		ro("school_student_name", "Student Name", "Data", insert_after="school_student"),
		ro("fee_month", "Fee Month", "Date", insert_after="school_student_name"),
		{"fieldname": "school_column_break", "fieldtype": "Column Break", "insert_after": "fee_month"},
		ro("school_class", "Class", options="School Class", insert_after="school_column_break"),
		ro("school_section", "Section", options="School Section", insert_after="school_class"),
		ro("school_session", "Session", options="Academic Session", insert_after="school_section"),
		ro("fee_run", "Fee Run", options="Fee Run", insert_after="school_session", search_index=1),
	],
	"Sales Invoice Item": [
		ro("fee_head", "Fee Head", options="Fee Head", insert_after="item_name"),
		ro("fee_gross", "Fee Before Discount", "Currency", insert_after="fee_head"),
		ro("fee_discount", "Fee Discount", "Currency", insert_after="fee_gross"),
		ro("fee_charge_key", "Fee Charge Key", "Data", insert_after="fee_discount", hidden=1, length=200),
	],
	"Payment Entry": [ro("fee_collection", "Fee Collection", options="Fee Collection", insert_after="party_name")],
}  # fmt: skip


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	"""Safe to run many times."""
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	for event, (placeholders, english, urdu, roman, enabled) in TEMPLATES.items():
		if not frappe.db.exists("Message Template", event):
			frappe.get_doc(
				{
					"doctype": "Message Template",
					"event": event,
					"placeholders": placeholders,
					"body_english": english,
					"body_urdu": urdu,
					"body_roman": roman,
					"enabled": enabled,
				}
			).insert(ignore_permissions=True)
