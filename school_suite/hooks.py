app_name = "school_suite"
app_title = "School Suite"
app_publisher = "School Suite"
app_description = "School management for ERPNext"
app_email = "support@example.com"
app_license = "gpl-3.0"
required_apps = ["erpnext"]

after_install = "school_suite.install.after_install"
after_migrate = "school_suite.install.after_migrate"

add_to_apps_screen = [
	{
		"name": "school_suite",
		"logo": "/assets/school_suite/logo.svg",
		"title": "School",
		"route": "/desk/school",
		"has_permission": "school_suite.utils.has_app_permission",
	}
]

doc_events = {
	"Sales Invoice": {
		"on_submit": "school_suite.fees.ledger.on_invoice_submit",
		"on_cancel": "school_suite.fees.ledger.on_invoice_cancel",
	},
	"Payment Ledger Entry": {"on_submit": "school_suite.fees.ledger.on_payment_ledger_entry"},
	"Employee": {"validate": "school_suite.attendance.engine.validate_employee_device_id"},
}

permission_query_conditions = {
	"Student": "school_suite.permissions.student_query",
	"Student Attendance": "school_suite.permissions.student_attendance_query",
}
has_permission = {
	"Student": "school_suite.permissions.student_has_permission",
	"Student Attendance": "school_suite.permissions.student_attendance_has_permission",
}

# Attendance machines post to the fixed address /iclock/...
page_renderer = ["school_suite.attendance.device_protocol.DeviceRenderer"]

scheduler_events = {
	"cron": {
		"* * * * *": ["school_suite.communication.messages.dispatch"],
		"*/10 * * * *": [
			"school_suite.attendance.engine.process_pending",
			"school_suite.attendance.engine.mark_absentees",
		],
		"0 9 * * *": [
			"school_suite.communication.reminders.fee_reminders",
			"school_suite.communication.reminders.birthday_wishes",
		],
	},
	"daily_long": ["school_suite.fees.ledger.reconcile"],
}

jinja = {"methods": ["school_suite.fees.voucher.get_voucher"]}
