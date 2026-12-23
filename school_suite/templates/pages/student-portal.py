import frappe

def get_context(context):
	"""Student Portal page context."""
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/student-portal"
		raise frappe.Redirect
	
	# Check if user is a student
	student = frappe.db.get_value("Student", {"portal_user": frappe.session.user, "status": "Active"})
	if not student:
		frappe.throw("Access Denied: You don't have a student account", frappe.PermissionError)
	
	context.no_cache = 1
	context.show_sidebar = False
	context.title = "Student Portal"
