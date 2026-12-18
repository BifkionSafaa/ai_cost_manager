import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, flt, getdate, nowdate

ROLES_FACTURATION = {"Comptable", "Administrateur", "System Manager"}


class FacturationMensuelle(Document):
    def validate(self):
        if self.periode_debut and self.periode_fin:
            if getdate(self.periode_fin) < getdate(self.periode_debut):
                frappe.throw(_("La fin de periode doit etre apres le debut."))
        self._calculer_totaux()

    def _calculer_totaux(self):
        vus = set()
        heures = cout = facturable = 0.0
        for ligne in self.get("lignes") or []:
            if ligne.releve in vus:
                frappe.throw(_("Le releve {0} figure deux fois.").format(ligne.releve))
            vus.add(ligne.releve)

            r = frappe.db.get_value(
                "Releve de Consommation",
                ligne.releve,
                ["projet", "date", "heures", "cout_reel", "montant_facturable", "statut"],
                as_dict=True,
            )
            if not r:
                frappe.throw(_("Releve {0} introuvable.").format(ligne.releve))

            if not self.facture_vente:  # apres facturation, on ne recontrole plus
                if r.statut != "Validé":
                    frappe.throw(_("Le releve {0} n'est pas valide.").format(ligne.releve))
                if frappe.db.get_value("Project", r.projet, "customer") != self.client:
                    frappe.throw(_("Le releve {0} n'appartient pas a ce client.").format(ligne.releve))
                if self.periode_debut and self.periode_fin and not (
                    getdate(self.periode_debut) <= getdate(r.date) <= getdate(self.periode_fin)
                ):
                    frappe.throw(_("Le releve {0} est hors de la periode.").format(ligne.releve))

            heures += flt(r.heures)
            cout += flt(r.cout_reel)
            facturable += flt(r.montant_facturable)

        self.total_heures = flt(heures, 2)
        self.total_cout = flt(cout, 2)
        self.total_facturable = flt(facturable, 2)

    @frappe.whitelist()
    def charger_releves(self):
        """Remplit les lignes avec les releves valides du client sur la periode."""
        if self.facture_vente:
            frappe.throw(_("La facture est deja generee."))
        projets = frappe.get_all("Project", filters={"customer": self.client}, pluck="name")
        if not projets:
            frappe.throw(_("Ce client n'a aucun projet."))

        releves = frappe.get_all(
            "Releve de Consommation",
            filters={
                "projet": ["in", projets],
                "statut": "Validé",
                "date": ["between", [self.periode_debut, self.periode_fin]],
            },
            pluck="name",
            order_by="date asc, name asc",
            limit_page_length=0,
        )
        if not releves:
            frappe.throw(_("Aucun releve valide pour ce client sur cette periode."))

        self.set("lignes", [])
        for nom in releves:
            self.append("lignes", {"releve": nom})
        self.save()
        return len(releves)

    @frappe.whitelist()
    def generer_facture(self):
        """Cree la facture de vente et passe les releves a Facture."""
        if not (set(frappe.get_roles()) & ROLES_FACTURATION):
            frappe.throw(_("Seul le Comptable peut generer la facture."), frappe.PermissionError)
        if self.facture_vente:
            frappe.throw(_("La facture est deja generee : {0}").format(self.facture_vente))
        if not self.get("lignes"):
            frappe.throw(_("Aucun releve a facturer."))

        groupes = {}
        for ligne in self.lignes:
            r = frappe.db.get_value(
                "Releve de Consommation",
                ligne.releve,
                ["projet", "ressource", "heures", "montant_facturable", "statut"],
                as_dict=True,
            )
            if r.statut != "Validé":
                frappe.throw(_("Le releve {0} n'est plus valide.").format(ligne.releve))
            g = groupes.setdefault((r.projet, r.ressource), {"heures": 0.0, "montant": 0.0})
            g["heures"] += flt(r.heures)
            g["montant"] += flt(r.montant_facturable)

        si = frappe.new_doc("Sales Invoice")
        si.customer = self.client
        si.company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
            "Global Defaults", "default_company"
        )
        si.posting_date = nowdate()
        si.due_date = add_days(si.posting_date, 30)
        periode = f"{self.periode_debut} au {self.periode_fin}"

        for (projet, ressource), g in sorted(groupes.items()):
            si.append(
                "items",
                {
                    "item_code": "Heure GPU",
                    "project": projet,
                    "description": f"{ressource} - {projet} ({periode})",
                    "qty": flt(g["heures"], 3),
                    "rate": flt(g["montant"] / g["heures"], 6) if g["heures"] else 0,
                },
            )

        si.set_missing_values()
        si.insert(ignore_permissions=True)  # controle du role fait plus haut

        self.db_set("facture_vente", si.name)
        for ligne in self.lignes:
            frappe.db.set_value("Releve de Consommation", ligne.releve, "statut", "Facturé")

        ecart = flt(si.net_total - flt(self.total_facturable), 2)
        if abs(ecart) > 0.05:
            frappe.msgprint(
                _("Ecart d'arrondi de {0} entre la facture et les releves.").format(ecart),
                indicator="orange",
            )
        frappe.msgprint(
            _("Facture de vente créée : {0}").format(si.name),
            title=_("Facture générée"),
            indicator="green",
            alert=True,
        )
        return si.name