frappe.ui.form.on("Student Attendance Tool", {
	setup(frm) {
		frm.set_query("section", () => ({ filters: { school_class: frm.doc.school_class } }));
	},
	onload(frm) {
		frm.set_value("attendance_date", frappe.datetime.get_today());
		frm.trigger("load_students");
	},
	refresh(frm) {
		frm.disable_save();
		frm.page.set_primary_action(__("Save Attendance"), () => frm.trigger("save_attendance"));
		for (const status of ["Present", "Absent", "Leave"]) {
			frm.add_custom_button(
				__(status),
				() => {
					(frm.doc.students || []).forEach((row) => (row.status = status));
					frm.refresh_field("students");
				},
				__("Mark All")
			);
		}
	},
	school_class(frm) {
		frm.doc.section = null;
		frm.refresh_field("section");
		frm.trigger("load_students");
	},
	section: (frm) => frm.trigger("load_students"),
	attendance_date: (frm) => frm.trigger("load_students"),
	async load_students(frm) {
		const { school_class, section, attendance_date } = frm.doc;
		const request = (frm.load_request = (frm.load_request || 0) + 1);
		frm.clear_table("students");
		if (school_class && attendance_date) {
			const { message } = await frappe.call({
				method: "school_suite.school_attendance.doctype.student_attendance_tool.student_attendance_tool.load",
				args: { school_class, section, attendance_date },
			});
			if (request !== frm.load_request) return; // a newer choice was made meanwhile
			frm.clear_table("students");
			message.students.forEach((row) => frm.add_child("students", row));
			frm.doc.summary = __("{0} students, {1} already marked", [message.students.length, message.marked]);
		} else {
			frm.doc.summary = "";
		}
		frm.refresh_fields(["students", "summary"]);
	},
	async save_attendance(frm) {
		const { school_class, section, attendance_date, students } = frm.doc;
		if (!school_class || !(students || []).length) return frappe.msgprint(__("Choose a class with students"));
		const r = await frappe.call({
			method: "school_suite.school_attendance.doctype.student_attendance_tool.student_attendance_tool.save_attendance",
			args: {
				school_class,
				section,
				attendance_date,
				students: students.map(({ student, status, remarks }) => ({ student, status, remarks })),
			},
			freeze: true,
		});
		frappe.show_alert({ message: __("{0} attendance record(s) saved", [r.message]), indicator: "green" });
		frm.trigger("load_students");
	},
});
