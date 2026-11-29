# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

# import frappe
import frappe
from frappe.model.document import Document
from frappe.utils import flt

class AdditionEssai(Document):
    def validate(self):
        self.resultat = flt(self.a) + flt(self.b)