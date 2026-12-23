frappe.ui.form.on("Bot Conversation", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Send Reply"), () =>
			frm.call({ method: "send_office_reply", doc: frm.doc, freeze: true }).then(() => frm.reload_doc())
		).addClass("btn-primary");
	},
});
