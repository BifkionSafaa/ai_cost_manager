frappe.ui.form.on("Facturation Mensuelle", {
    refresh(frm) {
        if (frm.is_new() || frm.doc.facture_vente) return;

        frm.add_custom_button(__("Charger les relevés validés"), () => {
            frm.call("charger_releves").then(() => frm.reload_doc());
        });

        if ((frm.doc.lignes || []).length) {
            frm.add_custom_button(__("Générer la facture"), () => {
                frappe.confirm(__("Générer la facture de vente ?"), () => {
                    frm.call("generer_facture").then((r) => {
                        frm.reload_doc();
                        if (r.message) {
                            frappe.show_alert({
                                message: __("Facture créée : {0}", [r.message]),
                                indicator: "green",
                            });
                        }
                    });
                });
            }).addClass("btn-primary");
        }
    },
});