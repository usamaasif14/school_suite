import frappe
from frappe import _

ITEM_GROUP = "School Fees"


def ensure_item(fee_head):
	"""Each fee head is billed through its own non-stock Item."""
	if fee_head.item and frappe.db.exists("Item", fee_head.item):
		return fee_head.item
	if not frappe.db.exists("Item Group", ITEM_GROUP):
		root = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ("in", ("", None))})
		frappe.get_doc(
			{"doctype": "Item Group", "item_group_name": ITEM_GROUP, "parent_item_group": root}
		).insert(ignore_permissions=True)
	code = f"FEE-{fee_head.name}"
	if not frappe.db.exists("Item", code):
		uom = "Nos" if frappe.db.exists("UOM", "Nos") else frappe.db.get_value("UOM", {})
		if not uom:
			frappe.throw(_("Please complete the ERPNext setup wizard first"))
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": fee_head.name,
				"item_group": ITEM_GROUP,
				"stock_uom": uom,
				"is_stock_item": 0,
				"is_purchase_item": 0,
				"is_sales_item": 1,
			}
		).insert(ignore_permissions=True)
	return code
