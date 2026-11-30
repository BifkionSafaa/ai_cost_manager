# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt


class RelevedeConsommation(Document):
	def validate(self):
		heures = flt(self.heures)
		if heures <= 0:
			frappe.throw("Les heures doivent etre superieures a 0.")

		ressource = frappe.db.get_value(
			"Ressource GPU",
			self.ressource,
			["cout_horaire", "tarif_base"],
			as_dict=True,
		)
		if not ressource:
			frappe.throw("La ressource est introuvable.")

		self.cout_reel = heures * flt(ressource.cout_horaire)
		self.prix_applique = self._prix_applique(ressource)

		if flt(self.prix_applique) <= 0:
			frappe.throw(
				"Aucun tarif pour cette ressource. Renseignez tarif_base ou une grille."
			)

		self.montant_facturable = heures * flt(self.prix_applique)
		self.marge = flt(self.montant_facturable) - flt(self.cout_reel)
		if flt(self.montant_facturable):
			self.taux_marge = (flt(self.marge) / flt(self.montant_facturable)) * 100
		else:
			self.taux_marge = 0

	def _prix_applique(self, ressource):
		# Une fois Validé ou Facturé, le prix de vente ne change plus.
		if self.statut in ("Validé", "Facturé") and not self.is_new():
			return flt(frappe.db.get_value(self.doctype, self.name, "prix_applique"))

		client = frappe.db.get_value("Project", self.projet, "customer")
		if client and frappe.db.exists("DocType", "Grille Tarifaire"):
			prix_grille = frappe.db.get_value(
				"Grille Tarifaire",
				{"client": client, "ressource": self.ressource},
				"prix_horaire",
			)
			if prix_grille is not None:
				return flt(prix_grille)

		return flt(ressource.tarif_base)
