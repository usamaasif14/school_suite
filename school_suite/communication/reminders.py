import frappe
from frappe.utils import add_days, cint, flt, formatdate, getdate, today

from school_suite.communication.messages import conf, queue
from school_suite.fees.engine import money
from school_suite.utils import module_enabled


def fee_reminders():
	days = cint(conf().fee_reminder_days)
	if not days or not module_enabled("fees"):
		return
	due = getdate(add_days(today(), days))
	for row in frappe.db.sql(
		"""select f.name, f.guardian_name, sum(i.outstanding_amount) as amount
		from `tabSales Invoice` i join `tabSchool Family` f on f.customer = i.customer
		where i.docstatus = 1 and i.outstanding_amount > 0 and i.due_date = %s and ifnull(i.school_student, '') != ''
		group by f.name, f.guardian_name""",
		due,
		as_dict=True,
	):
		queue(
			"Fee Reminder",
			row.name,
			{"guardian_name": row.guardian_name, "amount": money(flt(row.amount)), "due_date": formatdate(due)},
			dedupe_key=f"reminder|{row.name}|{due}",
		)


def birthday_wishes():
	if not conf().send_birthday_wishes:
		return
	date = getdate()
	for s in frappe.db.sql(
		"""select name, student_name, family from `tabStudent`
		where status = 'Active' and month(date_of_birth) = %s and day(date_of_birth) = %s""",
		(date.month, date.day),
		as_dict=True,
	):
		queue(
			"Student Birthday",
			s.family,
			{"student_name": s.student_name},
			student=s.name,
			dedupe_key=f"birthday|{s.name}|{date.year}",
		)
