frappe.ui.form.on("Student Promotion", {
	setup(frm) {
		frm.set_query("new_section", "students", (doc, cdt, cdn) => ({
			filters: {
				school_class: locals[cdt][cdn].decision === "Repeat" ? doc.from_class : doc.to_class,
			},
		}));
	},
	from_class(frm) {
		if (!frm.doc.from_class) return;
		frappe.db
			.get_value("School Class", frm.doc.from_class, "next_class")
			.then((r) => frm.set_value("to_class", r.message?.next_class || null));
	},
	get_students(frm) {
		if (!frm.doc.from_session || !frm.doc.from_class) {
			return frappe.msgprint(__("Choose the From Session and From Class first"));
		}
		return frm.call({ method: "get_students", doc: frm.doc, freeze: true }).then(() => {
			frm.refresh_field("students");
			frm.dirty();
		});
	},
});
