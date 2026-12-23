"""Starting message templates. Schools can edit the wording; existing ones are never overwritten."""

# event: (placeholders, English, Urdu, Roman Urdu, enabled)
TEMPLATES = {
	"Student Absent": (
		"student_name, class_name, date",
		"Dear parent, {student_name} ({class_name}) is absent from school today, {date}.",
		"محترم والدین، {student_name} ({class_name}) آج {date} کو سکول سے غیر حاضر ہے۔",
		"Mohtaram walidain, {student_name} ({class_name}) aaj {date} ko school se ghair hazir hai.",
		1,
	),
	"Student Late": (
		"student_name, class_name, date, time, minutes",
		"Dear parent, {student_name} ({class_name}) arrived late today at {time} ({minutes} minutes late).",
		"محترم والدین، {student_name} ({class_name}) آج {time} پر سکول پہنچا/پہنچی، {minutes} منٹ تاخیر سے۔",
		"Mohtaram walidain, {student_name} ({class_name}) aaj {time} par school pohanche, {minutes} minute late.",
		1,
	),
	"Student Arrived": (
		"student_name, class_name, date, time",
		"Dear parent, {student_name} ({class_name}) arrived at school at {time}.",
		"محترم والدین، {student_name} ({class_name}) {time} پر سکول پہنچ گیا/گئی۔",
		"Mohtaram walidain, {student_name} ({class_name}) {time} par school pohanch gaye.",
		0,
	),
	"Student Left School": (
		"student_name, class_name, date, time",
		"Dear parent, {student_name} ({class_name}) left school at {time}.",
		"محترم والدین، {student_name} ({class_name}) {time} پر سکول سے روانہ ہو گیا/گئی۔",
		"Mohtaram walidain, {student_name} ({class_name}) {time} par school se rawana ho gaye.",
		0,
	),
	"Fee Invoice": (
		"student_name, month, amount, due_date",
		"Dear parent, the fee of {student_name} for {month} is {amount}. Due date: {due_date}.",
		"محترم والدین، {student_name} کی {month} کی فیس {amount} ہے۔ آخری تاریخ: {due_date}",
		"Mohtaram walidain, {student_name} ki {month} ki fees {amount} hai. Aakhri tareekh: {due_date}.",
		1,
	),
	"Fee Receipt": (
		"guardian_name, amount, receipt, balance",
		"Dear {guardian_name}, we received {amount}. Receipt: {receipt}. Remaining balance: {balance}. Thank you.",
		"محترم {guardian_name}، {amount} موصول ہوئے۔ رسید: {receipt}۔ بقایا: {balance}۔ شکریہ۔",
		"Mohtaram {guardian_name}, {amount} wasool ho gaye. Raseed: {receipt}. Baqaya: {balance}. Shukriya.",
		1,
	),
	"Fee Reminder": (
		"guardian_name, amount, due_date",
		"Dear {guardian_name}, fees of {amount} are payable by {due_date}. Please ignore if already paid.",
		"محترم {guardian_name}، {amount} فیس {due_date} تک واجب الادا ہے۔ ادا کر چکے ہیں تو نظر انداز کریں۔",
		"Mohtaram {guardian_name}, {amount} fees {due_date} tak wajib-ul-ada hai. Ada kar chuke hain to nazar andaz karein.",
		1,
	),
	"Student Welcome": (
		"student_name, class_name, gr_number",
		"Welcome! {student_name} has been admitted to class {class_name}. GR number: {gr_number}.",
		"خوش آمدید! {student_name} کا داخلہ کلاس {class_name} میں ہو گیا ہے۔ جی آر نمبر: {gr_number}",
		"Khush aamdeed! {student_name} ka dakhla class {class_name} mein ho gaya hai. GR number: {gr_number}.",
		1,
	),
	"Student Birthday": (
		"student_name",
		"Happy birthday to {student_name}! Best wishes from all of us at school.",
		"{student_name} کو سالگرہ مبارک! سکول کی طرف سے نیک تمنائیں۔",
		"{student_name} ko saalgirah mubarak! School ki taraf se naik tamannayen.",
		1,
	),
	"School Notice": (
		"title, notice",
		"{title}\n{notice}",
		"{title}\n{notice}",
		"{title}\n{notice}",
		1,
	),
}
