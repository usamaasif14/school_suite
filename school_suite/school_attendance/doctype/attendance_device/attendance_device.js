frappe.ui.form.on("Attendance Device", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New API Key"), () =>
			frappe.confirm(__("The old key will stop working. Continue?"), () =>
				frm.call({ method: "new_api_key", doc: frm.doc }).then((r) => {
					frappe.msgprint({
						title: __("Copy this key now. It is shown only once."),
						message: `<code>${frappe.utils.escape_html(r.message)}</code>`,
					});
					frm.reload_doc();
				})
			)
		);
		frm.add_custom_button(__("Punches"), () =>
			frappe.set_route("List", "Attendance Punch", { device: frm.doc.name })
		);
	},
});
