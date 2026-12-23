frappe.ui.form.on("Student", {
	setup(frm) {
		frm.set_query("section", () => ({ filters: { school_class: frm.doc.school_class } }));
	},
	school_class(frm) {
		if (frm.doc.section) frm.set_value("section", null);
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const list = (label, doctype, filters) =>
			frm.add_custom_button(label, () => frappe.set_route("List", doctype, filters), __("View"));
		list(__("Attendance"), "Student Attendance", { student: frm.doc.name });
		if (frappe.model.can_read("Sales Invoice")) list(__("Fee Invoices"), "Sales Invoice", { school_student: frm.doc.name });
		if (frappe.model.can_create("Fee Collection")) {
			frm.add_custom_button(__("Collect Fee"), () =>
				frappe.new_doc("Fee Collection", { family: frm.doc.family })
			);
		}
	},
});
