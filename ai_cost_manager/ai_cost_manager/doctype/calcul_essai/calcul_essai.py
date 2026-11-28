# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt


class CalculEssai(Document):
	# DocType d'essai du jour 3.
	# Il ne fait pas partie du module GPU.
	# resultat est calcule a l'enregistrement : a multiplie par b.
	def validate(self):
		self.resultat = flt(self.a) * flt(self.b)
