frappe.ui.form.on("Admission Enquiry", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.student) return;
		frm.add_custom_button(__("Admit Student"), async () => {
			if (frm.is_dirty()) await frm.save();
			frappe.prompt(
				{
					fieldname: "family",
					fieldtype: "Link",
					options: "School Family",
					label: __("Existing Family"),
					description: __("Choose this if a brother or sister already studies here. Leave empty for a new family."),
				},
				({ family }) =>
					frm
						.call({ method: "admit", doc: frm.doc, args: { family }, freeze: true })
						.then((r) => r.message && frappe.set_route("Form", "Student", r.message)),
				__("Admit {0}", [frm.doc.student_name]),
				__("Admit")
			);
		}).addClass("btn-primary");
	},
});
