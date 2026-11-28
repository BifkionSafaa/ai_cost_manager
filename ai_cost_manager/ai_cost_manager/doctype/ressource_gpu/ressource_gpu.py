# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class RessourceGPU(Document):
	# Catalogue d'une machine de calcul.
	# nom : identifiant de la fiche, par exemple "GPU T4".
	# type : CPU, T4 ou A100.
	# fournisseur : loueur de la machine.
	# cout_horaire : prix paye par AI Lab pour une heure.
	# tarif_base : prix facture au client pour une heure,
	# avant une grille tarifaire particuliere.
	pass