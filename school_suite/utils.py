import re

import frappe
from frappe import _
from frappe.utils import cint, get_first_day, getdate

ROLES = ("School Admin", "School Accountant", "School Office", "School Teacher")


def settings():
	return frappe.get_cached_doc("School Settings")


def module_enabled(module: str) -> bool:
	return bool(cint(settings().get(f"enable_{module}")))


def require_module(module: str):
	if not module_enabled(module):
		frappe.throw(_("The {0} module is not enabled for this school").format(_(module.title())))


def has_app_permission():
	return bool({"System Manager", *ROLES} & set(frappe.get_roles()))


def month_start(date):
	return getdate(get_first_day(date))


def normalize_phone(number, country_code=None) -> str:
	"""International format without '+', e.g. 0300-1234567 -> 923001234567. Empty if unusable."""
	raw = str(number or "").strip()
	digits = re.sub(r"\D", "", raw)
	if not digits:
		return ""
	cc = re.sub(r"\D", "", str(country_code or settings().country_code or ""))
	if digits.startswith("00"):
		digits = digits[2:]
	elif raw.startswith("+") or (cc and digits.startswith(cc) and len(digits) > 10):
		pass
	else:
		digits = cc + digits.lstrip("0")
	return digits if 10 <= len(digits) <= 15 else ""
