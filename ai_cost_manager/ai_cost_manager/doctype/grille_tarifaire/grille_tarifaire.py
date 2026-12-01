import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class GrilleTarifaire(Document):
    def validate(self):
        if flt(self.prix_horaire) <= 0:
            frappe.throw(_("Le prix horaire doit etre superieur a 0."))

        # une seule ligne par couple client + ressource (client vide = grille generale)
        filtres = {"ressource": self.ressource, "name": ["!=", self.name]}
        filtres["client"] = self.client if self.client else ["is", "not set"]
        if frappe.db.exists("Grille Tarifaire", filtres):
            frappe.throw(_("Une grille existe deja pour ce client et cette ressource."))