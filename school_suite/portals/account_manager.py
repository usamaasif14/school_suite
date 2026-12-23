"""Account Manager - Create portal accounts for parents and students."""

import frappe
from frappe import _
from frappe.utils import random_string
import secrets

def create_parent_account(family, send_email=True):
	"""Create portal account for parent/guardian."""
	family_doc = frappe.get_doc("School Family", family)
	
	if family_doc.portal_user:
		return {"success": False, "message": "Portal account already exists"}
	
	# Use mobile number or email as username
	email = family_doc.email
	if not email:
		# Generate email from mobile if no email provided
		mobile = family_doc.mobile.replace("+", "").replace("-", "").replace(" ", "")
		email = f"parent_{mobile}@temp.local"
	
	# Check if user already exists
	if frappe.db.exists("User", email):
		user = email
	else:
		# Create new user
		password = secrets.token_urlsafe(12)
		
		user_doc = frappe.get_doc({
			"doctype": "User",
			"email": email,
			"first_name": family_doc.guardian_name,
			"mobile_no": family_doc.mobile,
			"send_welcome_email": 0,
			"user_type": "Website User"
		})
		user_doc.insert(ignore_permissions=True)
		
		# Set password
		user_doc.new_password = password
		user_doc.save(ignore_permissions=True)
		
		# Add role
		user_doc.add_roles("Parent")
		
		user = email
	
	# Link user to family
	family_doc.portal_user = user
	family_doc.save(ignore_permissions=True)
	
	if send_email and family_doc.email:
		send_credentials_email(family_doc, user, password)
	
	return {
		"success": True,
		"user": user,
		"password": password if not send_email else "***",
		"message": "Portal account created successfully"
	}

def create_student_account(student, send_email=True):
	"""Create portal account for student."""
	student_doc = frappe.get_doc("Student", student)
	
	if student_doc.portal_user:
		return {"success": False, "message": "Portal account already exists"}
	
	# Use student email or generate from GR number
	email = student_doc.student_email
	if not email:
		email = f"{student_doc.gr_number.lower().replace(' ', '_')}@student.temp.local"
	
	# Check if user already exists
	if frappe.db.exists("User", email):
		user = email
	else:
		# Create new user
		password = secrets.token_urlsafe(12)
		
		user_doc = frappe.get_doc({
			"doctype": "User",
			"email": email,
			"first_name": student_doc.student_name,
			"mobile_no": student_doc.mobile,
			"send_welcome_email": 0,
			"user_type": "Website User"
		})
		user_doc.insert(ignore_permissions=True)
		
		# Set password
		user_doc.new_password = password
		user_doc.save(ignore_permissions=True)
		
		# Add role
		user_doc.add_roles("Student")
		
		user = email
	
	# Link user to student
	student_doc.portal_user = user
	student_doc.save(ignore_permissions=True)
	
	if send_email and student_doc.student_email:
		send_student_credentials_email(student_doc, user, password)
	
	return {
		"success": True,
		"user": user,
		"password": password if not send_email else "***",
		"message": "Portal account created successfully"
	}

@frappe.whitelist()
def bulk_create_parent_accounts(send_emails=True):
	"""Create portal accounts for all families without accounts."""
	families = frappe.get_all(
		"School Family",
		filters={"portal_user": ["is", "not set"]},
		pluck="name"
	)
	
	created = []
	failed = []
	
	for family in families:
		try:
			result = create_parent_account(family, send_email=send_emails)
			if result["success"]:
				created.append(family)
			else:
				failed.append({"family": family, "reason": result["message"]})
		except Exception as e:
			failed.append({"family": family, "reason": str(e)})
	
	return {
		"created": len(created),
		"failed": len(failed),
		"details": {"created": created, "failed": failed}
	}

@frappe.whitelist()
def bulk_create_student_accounts(school_class=None, send_emails=True):
	"""Create portal accounts for students."""
	filters = {"status": "Active", "portal_user": ["is", "not set"]}
	if school_class:
		filters["school_class"] = school_class
	
	students = frappe.get_all("Student", filters=filters, pluck="name")
	
	created = []
	failed = []
	
	for student in students:
		try:
			result = create_student_account(student, send_email=send_emails)
			if result["success"]:
				created.append(student)
			else:
				failed.append({"student": student, "reason": result["message"]})
		except Exception as e:
			failed.append({"student": student, "reason": str(e)})
	
	return {
		"created": len(created),
		"failed": len(failed),
		"details": {"created": created, "failed": failed}
	}

def send_credentials_email(family_doc, username, password):
	"""Send email with login credentials to parent."""
	from frappe.utils.email_lib import send
	
	subject = "Your School Portal Login Credentials"
	message = f"""
	<p>Dear {family_doc.guardian_name},</p>
	
	<p>Your parent portal account has been created. You can now login to view your children's information.</p>
	
	<p><strong>Portal URL:</strong> {frappe.utils.get_url()}/parent-portal</p>
	<p><strong>Username:</strong> {username}</p>
	<p><strong>Password:</strong> {password}</p>
	
	<p>Please change your password after first login.</p>
	
	<p><strong>What you can do:</strong></p>
	<ul>
		<li>View fee vouchers and payment history</li>
		<li>Check attendance records</li>
		<li>View exam results</li>
		<li>Read school notices</li>
		<li>File complaints</li>
		<li>Request leave for students</li>
	</ul>
	
	<p>Thank you!</p>
	"""
	
	send(
		recipients=[family_doc.email],
		subject=subject,
		message=message
	)

def send_student_credentials_email(student_doc, username, password):
	"""Send email with login credentials to student."""
	from frappe.utils.email_lib import send
	
	subject = "Your Student Portal Login Credentials"
	message = f"""
	<p>Dear {student_doc.student_name},</p>
	
	<p>Your student portal account has been created.</p>
	
	<p><strong>Portal URL:</strong> {frappe.utils.get_url()}/student-portal</p>
	<p><strong>Username:</strong> {username}</p>
	<p><strong>Password:</strong> {password}</p>
	
	<p>Please change your password after first login.</p>
	
	<p><strong>What you can do:</strong></p>
	<ul>
		<li>View your profile</li>
		<li>Check attendance</li>
		<li>View exam results and marksheets</li>
		<li>Read notices</li>
		<li>View fee information</li>
	</ul>
	
	<p>Good luck with your studies!</p>
	"""
	
	if student_doc.student_email:
		send(
			recipients=[student_doc.student_email],
			subject=subject,
			message=message
		)

@frappe.whitelist()
def reset_portal_password(doctype, name):
	"""Reset password for parent or student account."""
	if doctype == "School Family":
		doc = frappe.get_doc("School Family", name)
		user = doc.portal_user
	elif doctype == "Student":
		doc = frappe.get_doc("Student", name)
		user = doc.portal_user
	else:
		frappe.throw(_("Invalid doctype"))
	
	if not user:
		frappe.throw(_("No portal account exists"))
	
	# Generate reset link
	from frappe.utils.password import update_password
	new_password = secrets.token_urlsafe(12)
	
	update_password(user, new_password)
	
	return {
		"success": True,
		"user": user,
		"password": new_password,
		"message": "Password reset successfully"
	}

@frappe.whitelist()
def send_password_reset_link(email):
	"""Send password reset link to user's email."""
	from frappe.utils.password import get_reset_password_link
	
	if not frappe.db.exists("User", email):
		frappe.throw(_("User not found"))
	
	link = get_reset_password_link(email)
	
	# Send email
	from frappe.utils.email_lib import send
	send(
		recipients=[email],
		subject="Reset Your Portal Password",
		message=f"""
		<p>Click the link below to reset your password:</p>
		<p><a href="{link}">{link}</a></p>
		<p>This link will expire in 24 hours.</p>
		"""
	)
	
	return {"success": True, "message": "Reset link sent to your email"}
