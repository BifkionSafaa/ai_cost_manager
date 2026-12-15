// Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
// For license information, please see license.txt

frappe.ui.form.on("Releve de Consommation", {
	onload(frm) {
		["prix_applique", "cout_reel", "montant_facturable", "marge", "taux_marge"].forEach(
			(field) => {
				if (frm.doc[field] == null || frm.doc[field] === "") {
					frm.doc[field] = 0;
				}
			}
		);
	},
	refresh(frm) {
		const gele = ["Validé", "Facturé"].includes(frm.doc.statut);
		["projet", "ressource", "date", "heures"].forEach((field) => {
			frm.set_df_property(field, "read_only", gele);
		});
	},
});
