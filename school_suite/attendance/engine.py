"""Turns machine punches into attendance.

Students: Student Attendance (present / late, check in, check out).
Staff: Employee Checkin in Frappe HR, which works out shifts, attendance and payroll.
"""

import hashlib

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, get_time, getdate, now_datetime, today

from school_suite.utils import module_enabled, settings


# ---------- receiving ----------
def record_punch(device, device_user_id, punch_time, direction=None):
	"""Saves one punch. Machines often re-send old punches, so repeats are ignored. Returns name or None."""
	device_user_id = str(device_user_id or "").strip()
	punch_time = get_datetime(punch_time).replace(microsecond=0)
	key = hashlib.sha1(f"{device.name}|{device_user_id}|{punch_time}".encode()).hexdigest()
	if not device_user_id or frappe.db.exists("Attendance Punch", {"punch_key": key}):
		return None
	if device.direction != "Automatic":
		direction = "In" if device.direction == "Only In" else "Out"
	frappe.db.savepoint("punch")
	try:
		punch = frappe.get_doc(
			{
				"doctype": "Attendance Punch",
				"device": device.name,
				"device_user_id": device_user_id,
				"punch_time": punch_time,
				"direction": direction,
				"punch_key": key,
				"status": "Pending",
			}
		).insert(ignore_permissions=True)
	except frappe.UniqueValidationError:
		frappe.db.rollback(save_point="punch")
		return None
	process_punch(punch)
	return punch.name


def process_punch(punch):
	frappe.db.savepoint("process_punch")
	try:
		values = _process(punch)
	except Exception as e:
		frappe.db.rollback(save_point="process_punch")
		frappe.clear_messages()
		values = {"status": "Error", "error": frappe.utils.strip_html(str(e))[:500]}
	punch.db_set(values, update_modified=False)


def _process(punch):
	student = frappe.db.get_value(
		"Student", {"device_user_id": punch.device_user_id, "status": "Active"}, ["name"], as_dict=True
	)
	if student:
		attendance = mark_from_punch(student.name, get_datetime(punch.punch_time), punch.direction)
		return {"status": "Processed", "student": student.name, "reference": attendance, "error": None}

	employee = frappe.db.get_value(
		"Employee", {"attendance_device_id": punch.device_user_id, "status": "Active"}
	)
	if employee:
		if "hrms" not in frappe.get_installed_apps():
			return {"status": "Waiting For HR App", "employee": employee}
		checkin = frappe.get_doc(
			{
				"doctype": "Employee Checkin",
				"employee": employee,
				"time": punch.punch_time,
				"device_id": punch.device,
				"log_type": {"In": "IN", "Out": "OUT"}.get(punch.direction),
			}
		)
		checkin.flags.ignore_permissions = True
		checkin.insert()
		return {"status": "Processed", "employee": employee, "reference": checkin.name, "error": None}
	return {"status": "Unknown Person"}


def process_pending():
	"""Retries punches that could not be matched yet, for example before the ID was entered."""
	statuses = ["Pending", "Unknown Person", "Error"]
	if "hrms" in frappe.get_installed_apps():
		statuses.append("Waiting For HR App")
	known = set(frappe.get_all("Student", {"device_user_id": ("is", "set"), "status": "Active"}, pluck="device_user_id"))
	known |= set(
		frappe.get_all("Employee", {"attendance_device_id": ("is", "set"), "status": "Active"}, pluck="attendance_device_id")
	)
	if not known:
		return
	for name in frappe.get_all(
		"Attendance Punch",
		{
			"status": ("in", statuses),
			"device_user_id": ("in", list(known)),
			"punch_time": (">", frappe.utils.add_days(now_datetime(), -45)),
		},
		pluck="name",
		order_by="punch_time",
		limit=2000,
	):
		process_punch(frappe.get_doc("Attendance Punch", name))


# ---------- students ----------
def late_after(school_class):
	value = frappe.get_cached_value("School Class", school_class, "late_after") or settings().late_after
	return get_time(value) if value else None


def seconds(value):
	value = get_time(value)
	return value.hour * 3600 + value.minute * 60 + value.second


def mark_from_punch(student, punched_at, direction=None):
	date, time = getdate(punched_at), punched_at.time()
	name = frappe.db.get_value("Student Attendance", {"student": student, "attendance_date": date}, for_update=True)
	doc = frappe.get_doc("Student Attendance", name) if name else frappe.new_doc("Student Attendance")
	if not name:
		doc.update({"student": student, "attendance_date": date, "source": "Device"})

	was_auto_absent = doc.status == "Absent" and doc.source == "Automatic"
	arrived = False
	if doc.check_in is None or was_auto_absent:
		if direction == "Out" and not was_auto_absent:
			doc.check_out = time
		else:
			doc.check_in, arrived = time, True
	elif seconds(time) < seconds(doc.check_in):
		# Punches can arrive out of order: the earliest one is the arrival.
		if doc.check_out is None and seconds(doc.check_in) - seconds(time) >= cint(settings().min_checkout_gap) * 60:
			doc.check_out = doc.check_in
		doc.check_in, arrived = time, True
	elif direction != "In":
		gap = (seconds(time) - seconds(doc.check_in)) / 60
		if (direction == "Out" or gap >= cint(settings().min_checkout_gap)) and (
			doc.check_out is None or seconds(time) > seconds(doc.check_out)
		):
			doc.check_out = time

	# A status chosen by a person is never overwritten by a machine.
	if doc.source != "Manual":
		doc.source = "Device"
		if arrived or not doc.status:
			limit = late_after(frappe.db.get_value("Student", student, "school_class"))
			late = max(0, (seconds(doc.check_in) - seconds(limit)) // 60) if limit and doc.check_in else 0
			doc.status, doc.late_minutes = ("Late", late) if late else ("Present", 0)
	doc.flags.ignore_permissions = True
	doc.save()
	return doc.name


def is_school_day(date):
	from erpnext.setup.doctype.holiday_list.holiday_list import is_holiday

	session = settings().current_session
	if not session:
		return False
	start, end = frappe.db.get_value("Academic Session", session, ["start_date", "end_date"])
	return getdate(start) <= getdate(date) <= getdate(end) and not is_holiday(settings().holiday_list, date)


def mark_absentees(date=None, force=False):
	"""Marks students without attendance as absent, once the machines have proved they are working."""
	conf = settings()
	date = getdate(date or today())
	if not module_enabled("attendance") or not is_school_day(date):
		return 0
	if not force:
		if not conf.auto_mark_absent or not conf.absent_after:
			return 0
		if now_datetime().time() < get_time(conf.absent_after):
			return 0
		if not frappe.db.exists(
			"Student Attendance", {"attendance_date": date, "source": "Device"}
		):
			return 0
	missing = frappe.db.sql(
		"""select s.name from `tabStudent` s
		where s.status = 'Active' and s.session = %(session)s and s.admission_date <= %(date)s
			and ifnull(s.device_user_id, '') != ''
			and not exists (select 1 from `tabStudent Attendance` a where a.student = s.name and a.attendance_date = %(date)s)""",
		{"session": conf.current_session, "date": date},
		pluck=True,
	)
	for student in missing:
		frappe.get_doc(
			{
				"doctype": "Student Attendance",
				"student": student,
				"attendance_date": date,
				"status": "Absent",
				"source": "Automatic",
			}
		).insert(ignore_permissions=True)
	return len(missing)


def summary(student, from_date, to_date):
	rows = frappe.db.sql(
		"""select status, count(*) from `tabStudent Attendance`
		where student = %s and attendance_date between %s and %s group by status""",
		(student, from_date, to_date),
	)
	return frappe._dict(rows)


# ---------- device IDs ----------
def check_device_id(value, student=None, employee=None):
	if not value:
		return
	other = frappe.db.get_value("Student", {"device_user_id": value, "status": "Active", "name": ("!=", student or "")})
	if other:
		frappe.throw(_("Attendance Device ID {0} is already used by student {1}").format(value, other))
	other = frappe.db.get_value(
		"Employee", {"attendance_device_id": value, "status": "Active", "name": ("!=", employee or "")}
	)
	if other:
		frappe.throw(_("Attendance Device ID {0} is already used by employee {1}").format(value, other))


def validate_employee_device_id(doc, method=None):
	if doc.status == "Active":
		check_device_id(doc.attendance_device_id, employee=doc.name)
