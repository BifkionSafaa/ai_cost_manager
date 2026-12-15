import frappe
from frappe.utils import flt, getdate


@frappe.whitelist()
def receive_usage(projet=None, ressource=None, date=None, heures=None, reference_source=None):
	"""Cree un Releve de Consommation (source API). Doublon si reference_source existe deja."""
	projet = (projet or "").strip()
	ressource = (ressource or "").strip()
	reference = (reference_source or "").strip()
	heures = flt(heures)

	if not projet or not frappe.db.exists("Project", projet):
		frappe.throw("projet inconnu")
	if not ressource or not frappe.db.exists("Ressource GPU", ressource):
		frappe.throw("ressource inconnue")
	if heures <= 0:
		frappe.throw("heures doit etre superieur a 0")
	if not date:
		frappe.throw("date obligatoire")
	jour = getdate(date)

	if reference:
		existant = frappe.db.exists(
			"Releve de Consommation", {"reference_source": reference}
		)
		if existant:
			return _reponse(frappe.get_doc("Releve de Consommation", existant), doublon=True)

	doc = frappe.get_doc(
		{
			"doctype": "Releve de Consommation",
			"projet": projet,
			"ressource": ressource,
			"date": jour,
			"heures": heures,
			"source": "API",
			"reference_source": reference or None,
			"statut": "Brouillon",
		}
	)
	doc.insert(ignore_permissions=True)
	return _reponse(doc)


def _reponse(doc, doublon=False):
	data = {
		"name": doc.name,
		"statut": doc.statut,
		"cout_reel": flt(doc.cout_reel, 2),
		"prix_applique": flt(doc.prix_applique, 2),
		"montant_facturable": flt(doc.montant_facturable, 2),
		"marge": flt(doc.marge, 2),
		"taux_marge": flt(doc.taux_marge, 2),
	}
	if doublon:
		data["doublon"] = True
	return data
