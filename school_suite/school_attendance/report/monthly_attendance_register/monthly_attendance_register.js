frappe.query_reports["Monthly Attendance Register"] = {
	filters: [
		{ fieldname: "month", label: __("Any Date In Month"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class", reqd: 1 },
		{ fieldname: "section", label: __("Section"), fieldtype: "Link", options: "School Section" },
	],
};
