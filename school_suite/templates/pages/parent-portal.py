import frappe

def get_context(context):
	"""Parent Portal page context."""
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/parent-portal"
		raise frappe.Redirect
	
	# Check if user is a parent
	family = frappe.db.get_value("School Family", {"portal_user": frappe.session.user})
	if not family:
		frappe.throw("Access Denied: You don't have a parent account", frappe.PermissionError)
	
	context.no_cache = 1
	context.show_sidebar = False
	context.title = "Parent Portal"
