frappe.ui.form.on("Message Log", {
	refresh(frm) {
		if (["Failed", "Cancelled", "Test"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Send Again"), () =>
				frm.call({ method: "resend", doc: frm.doc }).then(() => frm.reload_doc())
			);
		}
	},
});
