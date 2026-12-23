frappe.ui.form.on("Fee Collection", {
	setup(frm) {
		frm.set_query("student", () => ({ filters: { family: frm.doc.family } }));
	},
	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Print Receipt"), () => frm.print_doc());
		}
	},
	family(frm) {
		if (frm.doc.student) frm.set_value("student", null);
		frm.trigger("load_dues");
	},
	student: (frm) => frm.trigger("load_dues"),
	amount: (frm) => frm.trigger("load_dues"),
	load_dues(frm) {
		if (!frm.doc.family || frm.doc.docstatus !== 0) return;
		return frm.call({ method: "get_dues", doc: frm.doc }).then(() => frm.refresh_fields());
	},
});
