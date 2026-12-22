frappe.listview_settings["Releve de Consommation"] = {
    onload(listview) {
        if (!frappe.model.can_create("Releve de Consommation")) return;

        listview.page.add_inner_button(__("Collecter depuis Prometheus"), () => {
            frappe.call({
                method: "ai_cost_manager.releve_depuis_prometheus.collecter_depuis_desk",
                freeze: true,
                freeze_message: __("Collecte Prometheus..."),
                callback(r) {
                    const resume = r.message || {};
                    const erreurs = (resume.erreurs || []).slice(0, 20);
                    let html =
                        `<p><b>${resume.crees || 0}</b> créés, <b>${resume.mis_a_jour || 0}</b> mis à jour, ` +
                        `<b>${resume.doublons || 0}</b> déjà présents, ` +
                        `<b>${resume.ignores || 0}</b> ignorés (projet inconnu).</p>`;
                    if (erreurs.length) {
                        html += "<ul>" + erreurs.map((e) => `<li>${frappe.utils.escape_html(e)}</li>`).join("") + "</ul>";
                    }
                    frappe.msgprint({
                        title: __("Collecte Prometheus"),
                        message: html,
                        indicator: (resume.crees || 0) ? "green" : erreurs.length ? "orange" : "blue",
                    });
                    listview.refresh();
                },
            });
        });

        listview.page.add_inner_button(__("Importer un CSV"), () => {
            const dialogue = new frappe.ui.Dialog({
                title: __("Importer des consommations (CSV)"),
                fields: [
                    {
                        fieldname: "aide",
                        fieldtype: "HTML",
                        options:
                            "<p class='text-muted'>Colonnes obligatoires : projet, ressource, date (AAAA-MM-JJ), heures. " +
                            "Colonne facultative : reference_source. Une ligne déjà importée est ignorée.</p>",
                    },
                    { fieldname: "fichier", fieldtype: "Attach", label: __("Fichier CSV"), reqd: 1 },
                ],
                primary_action_label: __("Importer"),
                primary_action(valeurs) {
                    dialogue.hide();
                    frappe.call({
                        method: "ai_cost_manager.import_csv.importer_fichier",
                        args: { file_url: valeurs.fichier },
                        freeze: true,
                        freeze_message: __("Import en cours..."),
                        callback(r) {
                            const resume = r.message || {};
                            const erreurs = (resume.erreurs || []).slice(0, 20);
                            let html = `<p><b>${resume.crees || 0}</b> créés, <b>${resume.ignores || 0}</b> ignorés, <b>${(resume.erreurs || []).length}</b> en erreur.</p>`;
                            if (erreurs.length) {
                                html += "<ul>" + erreurs.map((e) => `<li>${frappe.utils.escape_html(e)}</li>`).join("") + "</ul>";
                                if (resume.erreurs.length > erreurs.length) {
                                    html += `<p class='text-muted'>... et ${resume.erreurs.length - erreurs.length} autres.</p>`;
                                }
                            }
                            frappe.msgprint({
                                title: __("Résultat de l'import"),
                                message: html,
                                indicator: erreurs.length ? "orange" : "green",
                            });
                            listview.refresh();
                        },
                    });
                },
            });
            dialogue.show();
        });
    },
};