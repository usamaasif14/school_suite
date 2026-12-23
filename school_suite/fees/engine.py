"""Works out what each student owes and turns it into Sales Invoices.

Every charge has a unique key (student + month + head, and so on). A key can exist only once in
the Fee Ledger, so running the same month twice can never bill a student twice.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, fmt_money, formatdate, get_last_day, getdate

from school_suite.utils import month_start, settings


def charge_key(kind, student, fee_head, fee_month, session):
	month = month_start(fee_month).strftime("%Y-%m")
	return {
		"Monthly": f"{student}|{month}|{fee_head}",
		"Annual": f"{student}|{session}|{fee_head}",
		"One Time": f"{student}|ONCE|{fee_head}",
		"Custom": f"{student}|{month}|{fee_head}|CUSTOM",
		"Late Fee": f"{student}|{month}|LATE",
		"Absent Fine": f"{student}|{month}|ABSENT",
	}[kind]


def get_students(run):
	conditions = {"status": "Active", "session": run.session}
	if not run.all_classes:
		conditions["school_class"] = ("in", [d.school_class for d in run.classes])
	return frappe.get_all(
		"Student",
		filters=conditions,
		fields=["name", "student_name", "family", "school_class", "section", "session", "admission_date"],
		order_by="school_class, name",
	)


def get_discount(student, fee_head, gross, on_date):
	total = 0
	for d in frappe.get_all(
		"Student Discount",
		filters={"student": student, "fee_head": fee_head, "disabled": 0, "from_date": ("<=", on_date)},
		fields=["discount_type", "value", "to_date"],
	):
		if d.to_date and getdate(d.to_date) < getdate(on_date):
			continue
		total += gross * flt(d.value) / 100 if d.discount_type == "Percentage" else flt(d.value)
	return flt(min(total, gross), 2)


def get_plan(session, school_class):
	name = frappe.db.get_value("Fee Plan", {"session": session, "school_class": school_class})
	if not name:
		return None
	return frappe.db.sql(
		"""select i.fee_head, i.amount, i.charge_month, h.frequency
		from `tabFee Plan Item` i join `tabFee Head` h on h.name = i.fee_head
		where i.parent = %s and h.disabled = 0 order by h.display_order, i.idx""",
		name,
		as_dict=True,
	)


def is_due(row, student, run):
	month = month_start(run.fee_month)
	joined = month_start(student.admission_date)
	if joined > month:
		return False
	if row.frequency == "Monthly":
		return True
	if row.frequency == "Annual":
		return row.charge_month == month.strftime("%B") or joined == month
	if row.frequency == "One Time":
		start, end = frappe.get_cached_value("Academic Session", run.session, ["start_date", "end_date"])
		return getdate(start) <= getdate(student.admission_date) <= getdate(end)
	return False


def get_charges(run, student, plan=None):
	"""List of dicts: fee_head, gross, discount, key, description."""
	month_label = formatdate(run.fee_month, "MMMM yyyy")
	charges = []

	def add(kind, fee_head, gross, note=None, discountable=True):
		discount = get_discount(student.name, fee_head, gross, month_start(run.fee_month)) if discountable else 0
		charges.append(
			frappe._dict(
				fee_head=fee_head,
				gross=flt(gross, 2),
				discount=discount,
				key=charge_key(kind, student.name, fee_head, run.fee_month, run.session),
				description=f"{fee_head} - {note or month_label}",
			)
		)

	conf = settings()
	if run.run_type == "Regular":
		for row in plan or []:
			if is_due(row, student, run):
				add(row.frequency, row.fee_head, row.amount)
	elif run.run_type == "Custom":
		add("Custom", run.fee_head, run.amount)
	elif run.run_type == "Late Fee":
		if has_overdue(student.name, run, cint(conf.late_fee_grace_days)):
			add("Late Fee", conf.late_fee_head, conf.late_fee_amount, discountable=False)
	elif run.run_type == "Absent Fine":
		days = frappe.db.count(
			"Student Attendance",
			{
				"student": student.name,
				"status": "Absent",
				"attendance_date": ("between", [month_start(run.fee_month), get_last_day(run.fee_month)]),
			},
		)
		if days:
			add(
				"Absent Fine",
				conf.absent_fine_head,
				days * flt(conf.absent_fine_amount),
				note=_("{0}: {1} absent day(s)").format(month_label, days),
				discountable=False,
			)

	charges = [c for c in charges if c.gross > 0]
	if not charges:
		return []
	billed = set(
		frappe.get_all("Fee Ledger Entry", {"charge_key": ("in", [c.key for c in charges])}, pluck="charge_key")
	)
	return [c for c in charges if c.key not in billed]


def has_overdue(student, run, grace_days):
	return bool(
		frappe.db.exists(
			"Fee Ledger Entry",
			{
				"student": student,
				"fee_month": month_start(run.fee_month),
				"outstanding_amount": (">", 0),
				"due_date": ("<", add_days(run.posting_date, -grace_days)),
			},
		)
	)


def make_invoice(run, student, charges):
	conf = settings()
	customer = frappe.db.get_value("School Family", student.family, "customer")
	if not customer:
		customer = frappe.get_doc("School Family", student.family).ensure_customer()
	company = conf.company
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	invoice = frappe.new_doc("Sales Invoice")
	invoice.update(
		{
			"customer": customer,
			"company": company,
			"set_posting_time": 1,
			"posting_date": run.posting_date,
			"due_date": run.due_date,
			"currency": frappe.get_cached_value("Company", company, "default_currency"),
			"ignore_pricing_rule": 1,
			"disable_rounded_total": 1,
			"allocate_advances_automatically": 1,
			"school_student": student.name,
			"school_student_name": student.student_name,
			"school_class": student.school_class,
			"school_section": student.section,
			"school_session": run.session,
			"fee_month": month_start(run.fee_month),
			"fee_run": run.name,
			"remarks": f"{student.student_name} - {formatdate(run.fee_month, 'MMMM yyyy')}",
		}
	)
	for charge in charges:
		head = frappe.get_cached_doc("Fee Head", charge.fee_head)
		row = {
			"item_code": head.item,
			"item_name": head.name,
			"description": charge.description,
			"qty": 1,
			"rate": flt(charge.gross - charge.discount, 2),
			"cost_center": cost_center,
			"fee_head": head.name,
			"fee_gross": charge.gross,
			"fee_discount": charge.discount,
			"fee_charge_key": charge.key,
		}
		if account := head.income_account or conf.fee_income_account:
			row["income_account"] = account
		invoice.append("items", row)
	invoice.flags.ignore_permissions = True
	invoice.insert()
	invoice.submit()
	return invoice


def generate(run_name):
	"""Bills every student in the run. Safe to run again after an error."""
	run = frappe.get_doc("Fee Run", run_name)
	run.db_set("status", "Running", commit=not frappe.in_test)
	plans, errors, created, skipped = {}, [], 0, 0

	for index, student in enumerate(get_students(run)):
		frappe.db.savepoint("student_fee")
		try:
			if run.run_type == "Regular" and student.school_class not in plans:
				plans[student.school_class] = get_plan(run.session, student.school_class)
				if plans[student.school_class] is None:
					errors.append(_("No Fee Plan for class {0}").format(student.school_class))
			charges = get_charges(run, student, plans.get(student.school_class))
			if charges:
				make_invoice(run, student, charges)
				created += 1
			else:
				skipped += 1
		except Exception as e:
			frappe.db.rollback(save_point="student_fee")
			frappe.clear_messages()
			errors.append(f"{student.name} {student.student_name}: {frappe.utils.strip_html(str(e))}")
			frappe.log_error(title=f"Fee Run {run_name}: {student.name}")
		if index % 20 == 19 and not frappe.in_test:
			frappe.db.commit()

	update_totals(run)
	run.db_set(
		{
			"students_skipped": skipped,
			"error_details": "\n".join(errors),
			"status": "Completed With Errors" if errors else "Completed",
		}
	)
	return {"created": created, "skipped": skipped, "errors": errors}


def update_totals(run):
	count, total = frappe.db.sql(
		"select count(*), sum(grand_total) from `tabSales Invoice` where fee_run = %s and docstatus = 1", run.name
	)[0]
	run.db_set({"invoices_created": count, "total_billed": flt(total)})


def outstanding_invoices(family, student=None):
	customer = frappe.db.get_value("School Family", family, "customer")
	if not customer:
		return []
	filters = {"customer": customer, "docstatus": 1, "outstanding_amount": (">", 0), "is_return": 0}
	if student:
		filters["school_student"] = student
	return frappe.get_all(
		"Sales Invoice",
		filters=filters,
		fields=[
			"name as sales_invoice",
			"school_student as student",
			"school_student_name as student_name",
			"fee_month",
			"due_date",
			"outstanding_amount as outstanding",
		],
		order_by="due_date, posting_date, name",
	)


def money(amount):
	return fmt_money(amount, precision=0, currency=frappe.get_cached_value("Company", settings().company, "default_currency"))
