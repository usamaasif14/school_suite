"""Sample school for testing. Never run this on a real school's site.

bench --site <site> execute school_suite.demo.create
"""

import frappe
from frappe.utils import add_days, add_months, getdate, today

from school_suite.utils import month_start


def create():
	if frappe.db.count("Student"):
		print("This site already has students. Nothing was created.")
		return
	company = make_company()
	frappe.set_user("Administrator")
	date = getdate(today())
	year = date.year if date.month >= 4 else date.year - 1
	session = add("Academic Session", session_name=f"{year}-{year + 1}", start_date=f"{year}-04-01", end_date=f"{year + 1}-03-31")
	classes = {}
	for order, name in enumerate(("Class 1", "Class 2", "Class 3"), 1):
		classes[name] = add("School Class", class_name=name, display_order=order, is_active=1)
	names = list(classes.values())
	for this, following in zip(names, names[1:], strict=False):
		frappe.db.set_value("School Class", this, "next_class", following)
	sections = {c: add("School Section", section_name="A", school_class=c) for c in names}
	heads = {
		name: add("Fee Head", head_name=name, frequency=frequency, display_order=order)
		for order, (name, frequency) in enumerate(
			{
				"Tuition Fee": "Monthly",
				"Computer Fee": "Monthly",
				"Annual Fund": "Annual",
				"Admission Fee": "One Time",
				"Late Fee": "Occasional",
				"Absent Fine": "Occasional",
			}.items(),
			1,
		)
	}
	conf = frappe.get_doc("School Settings")
	conf.update(
		{
			"company": company,
			"current_session": session,
			"country_code": "92",
			"late_fee_head": heads["Late Fee"],
			"late_fee_amount": 200,
			"absent_fine_head": heads["Absent Fine"],
			"absent_fine_amount": 50,
			"voucher_note": "Please pay before the due date.",
		}
	)
	conf.save()
	for order, school_class in enumerate(names):
		add(
			"Fee Plan",
			session=session,
			school_class=school_class,
			items=[
				{"fee_head": heads["Tuition Fee"], "amount": 3000 + order * 500},
				{"fee_head": heads["Computer Fee"], "amount": 300},
				{"fee_head": heads["Annual Fund"], "amount": 2000, "charge_month": "April"},
				{"fee_head": heads["Admission Fee"], "amount": 5000},
			],
		)

	last_month = max(getdate(add_months(month_start(date), -1)), getdate(f"{year}-04-01"))
	first, guardians = [], ("Demo Father One", "Demo Father Two", "Demo Father Three", "Demo Father Four")
	for number, guardian in enumerate(guardians, 1):
		family = add(
			"School Family",
			guardian_name=guardian,
			mobile=f"0300000000{number}",
			preferred_language=("English", "Urdu", "Roman Urdu", "English")[number - 1],
			receive_messages=1,
		)
		for child in range(2):
			school_class = names[(number + child) % 3]
			student = add(
				"Student",
				student_name=f"Demo Student {number}{'AB'[child]}",
				gender=("Male", "Female")[child],
				family=family,
				session=session,
				school_class=school_class,
				section=sections[school_class],
				roll_no=str(number * 2 + child - 1),
				admission_date=last_month,
				device_user_id=str(100 + number * 2 + child),
			)
			first.append((family, student))
	add(
		"Student Discount", student=first[0][1], fee_head=heads["Tuition Fee"], reason="Demo discount",
		discount_type="Percentage", value=25, from_date=last_month,
	)  # fmt: skip
	add("Attendance Device", device_name="Main Gate", serial_number="DEMO0001", direction="Automatic", enabled=1)

	run = frappe.get_doc(
		{
			"doctype": "Fee Run", "run_type": "Regular", "session": session, "fee_month": last_month,
			"posting_date": last_month, "due_date": min(getdate(add_days(last_month, 9)), date), "all_classes": 1,
		}
	).insert()  # fmt: skip
	run.submit()
	frappe.db.commit()
	print(f"Company: {company}\nStudents: {len(first)}\nFee Run {run.name} is being billed in the background.")


def add(doctype, **values):
	return frappe.get_doc({"doctype": doctype, **values}).insert().name


def make_company():
	"""Completes the ERPNext setup wizard on a new site."""
	if company := frappe.db.get_value("Company", {}, "name"):
		return company
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	date = getdate(today())
	year = date.year if date.month >= 7 else date.year - 1
	setup_complete(
		{
			"language": "English",
			"country": "Pakistan",
			"timezone": "Asia/Karachi",
			"currency": "PKR",
			"company_name": "Demo School",
			"company_abbr": "DS",
			"chart_of_accounts": "Standard",
			"fy_start_date": f"{year}-07-01",
			"fy_end_date": f"{year + 1}-06-30",
			"enable_telemetry": 0,
		}
	)
	frappe.db.commit()
	return frappe.db.get_value("Company", {}, "name")
