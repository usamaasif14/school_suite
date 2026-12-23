const esc = (v) => frappe.utils.escape_html(String(v ?? ""));

frappe.ui.form.on("Fee Run", {
	refresh(frm) {
		clearTimeout(frm.school_timer);
		if (frm.is_new()) return;
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Preview"), () => frm.trigger("show_preview"));
		}
		if (frm.doc.docstatus !== 1) return;
		if (["Queued", "Running"].includes(frm.doc.status)) {
			frm.dashboard.set_headline(__("Billing is in progress. This page updates by itself."));
			const name = frm.doc.name;
			frm.school_timer = setTimeout(() => {
				if (cur_frm === frm && frm.doc.name === name) frm.reload_doc();
			}, 4000);
			return;
		}
		if (frm.doc.status === "Completed With Errors") {
			frm.add_custom_button(__("Run Again"), () => frm.call("start").then(() => frm.reload_doc()));
		}
		frm.add_custom_button(__("Invoices"), () =>
			frappe.set_route("List", "Sales Invoice", { fee_run: frm.doc.name })
		);
		frm.add_custom_button(__("Print Vouchers"), () => frm.trigger("print_vouchers"));
	},
	async show_preview(frm) {
		if (frm.is_dirty()) await frm.save();
		const { message } = await frm.call({ method: "preview", doc: frm.doc, freeze: true });
		if (!message) return;
		const rows = message.rows
			.map(
				(r) => `<tr><td>${esc(r.student)}</td><td>${esc(r.school_class)}</td><td>${esc(r.heads)}</td>
				<td class="text-right">${format_currency(r.discount)}</td>
				<td class="text-right">${format_currency(r.net)}</td></tr>`
			)
			.join("");
		frappe.msgprint({
			title: __("{0} students, total {1}", [message.count, format_currency(message.total)]),
			wide: true,
			message: message.count
				? `<table class="table table-bordered"><thead><tr><th>${__("Student")}</th><th>${__("Class")}</th>
				<th>${__("Fee Heads")}</th><th class="text-right">${__("Discount")}</th>
				<th class="text-right">${__("To Pay")}</th></tr></thead><tbody>${rows}</tbody></table>
				${message.count > message.rows.length ? __("Only the first {0} are shown.", [message.rows.length]) : ""}`
				: __("Nothing to bill. The students are already billed or have no fee plan."),
		});
	},
	async print_vouchers(frm) {
		const invoices = await frappe.db.get_list("Sales Invoice", {
			filters: { fee_run: frm.doc.name, docstatus: 1 },
			pluck: "name",
			order_by: "school_class asc, school_student asc",
			limit: 0,
		});
		if (!invoices.length) return frappe.msgprint(__("There are no invoices to print"));
		if (invoices.length > 100) {
			return frappe.msgprint(
				__("Please print large runs class by class: open Invoices, filter by class, select them and choose Print.")
			);
		}
		const query = new URLSearchParams({
			doctype: "Sales Invoice",
			name: JSON.stringify(invoices),
			format: "Fee Voucher",
			no_letterhead: "1",
		});
		window.open(`/api/method/frappe.utils.print_format.download_multi_pdf?${query}`);
	},
});
