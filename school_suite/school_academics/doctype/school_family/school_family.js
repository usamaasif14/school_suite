frappe.ui.form.on("School Family", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Add Child"), () => frappe.new_doc("Student", { family: frm.doc.name }));
		if (frappe.model.can_create("Fee Collection")) {
			frm.add_custom_button(__("Collect Fee"), () =>
				frappe.new_doc("Fee Collection", { family: frm.doc.name })
			);
		}
		if (frm.perm[0]?.write) frm.add_custom_button(__("Try Chat Bot"), () => open_bot(frm.doc.name));
	},
});

function open_bot(family) {
	let state = null;
	const dialog = new frappe.ui.Dialog({
		title: __("Chat Bot Test (nothing is sent)"),
		fields: [
			{ fieldname: "chat", fieldtype: "HTML" },
			{ fieldname: "text", fieldtype: "Data", label: __("Message as the parent"), description: "menu, fee, attendance, فیس, hazri" },
		],
		primary_action_label: __("Send"),
		primary_action: async ({ text }) => {
			if (!(text || "").trim()) return;
			dialog.set_value("text", "");
			bubble(text, true);
			const r = await frappe.call({
				method: "school_suite.communication.bot.try_bot",
				args: { family, message: text, state },
			});
			state = r.message.state;
			bubble(r.message.reply, false);
		},
	});
	const box = $('<div style="height:320px;overflow-y:auto"></div>').appendTo(dialog.fields_dict.chat.$wrapper);
	const bubble = (text, mine) => {
		$('<div dir="auto" style="white-space:pre-wrap;padding:8px 12px;margin:6px;border-radius:8px;max-width:80%;width:fit-content"></div>')
			.css({ background: mine ? "var(--bg-green)" : "var(--control-bg)", marginInlineStart: mine ? "auto" : "" })
			.text(text)
			.appendTo(box);
		box.scrollTop(box[0].scrollHeight);
	};
	dialog.show();
}
