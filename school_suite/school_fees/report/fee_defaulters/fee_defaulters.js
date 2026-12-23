frappe.query_reports["Fee Defaulters"] = {
	filters: [
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "school_class", label: __("Class"), fieldtype: "Link", options: "School Class" },
		{ fieldname: "section", label: __("Section"), fieldtype: "Link", options: "School Section" },
		{ fieldname: "family", label: __("Family"), fieldtype: "Link", options: "School Family" },
	],
};
