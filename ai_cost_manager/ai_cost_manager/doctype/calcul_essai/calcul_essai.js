// Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
// For license information, please see license.txt

frappe.ui.form.on("Calcul Essai", {
	a(frm) {
		frm.set_value("resultat", (frm.doc.a || 0) * (frm.doc.b || 0));
	},
	b(frm) {
		frm.set_value("resultat", (frm.doc.a || 0) * (frm.doc.b || 0));
	},
});
