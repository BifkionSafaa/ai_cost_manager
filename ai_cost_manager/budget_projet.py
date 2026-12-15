import frappe
from frappe.utils import flt, get_first_day, get_last_day, getdate, today
from frappe.utils.user import get_users_with_role


def apres_releve(doc, methode=None):
	"""Recalcule le budget du projet apres un enregistrement de releve."""
	if not doc.projet or not doc.date:
		return
	actualiser_budget(doc.projet, doc.date)


def apres_suppression(doc, methode=None):
	"""Recalcule le budget apres suppression, sans compter ce releve."""
	if not doc.projet or not doc.date:
		return
	actualiser_budget(doc.projet, doc.date, exclure=doc.name)


def apres_projet(doc, methode=None):
	"""Recalcule si le budget mensuel change (sans attendre un releve)."""
	avant = doc.get_doc_before_save()
	if not avant:
		return
	if flt(avant.custom_budget_mensuel) == flt(doc.custom_budget_mensuel):
		return
	ancien = _statut(
		flt(avant.custom_cout_consomme_du_mois),
		flt(avant.custom_budget_mensuel),
	)
	actualiser_budget(
		doc.name,
		today(),
		ancien=ancien,
		budget=flt(doc.custom_budget_mensuel),
	)


def actualiser_budget(projet, date, exclure=None, ancien=None, budget=None):
	consomme = _somme_mois(projet, date, exclure=exclure)
	projet_doc = frappe.db.get_value(
		"Project",
		projet,
		["custom_budget_mensuel", "custom_statut_du_budget", "project_name"],
		as_dict=True,
	)
	if not projet_doc:
		return
	if budget is None:
		budget = flt(projet_doc.custom_budget_mensuel)
	if ancien is None:
		ancien = projet_doc.custom_statut_du_budget or "Dans le budget"
	nouveau = _statut(consomme, budget)
	frappe.db.set_value(
		"Project",
		projet,
		{
			"custom_cout_consomme_du_mois": consomme,
			"custom_statut_du_budget": nouveau,
		},
		update_modified=False,
	)
	_alerter_si_seuil(
		projet,
		projet_doc.project_name or projet,
		consomme,
		budget,
		ancien,
		nouveau,
	)


def _somme_mois(projet, date, exclure=None):
	debut = get_first_day(getdate(date))
	fin = get_last_day(getdate(date))
	releves = frappe.get_all(
		"Releve de Consommation",
		filters={"projet": projet, "date": ["between", [debut, fin]]},
		fields=["name", "cout_reel", "statut", "motif_rejet"],
		limit_page_length=0,
	)
	total = 0.0
	for r in releves:
		if exclure and r.name == exclure:
			continue
		if r.statut == "Brouillon" and (r.motif_rejet or "").strip():
			continue
		total += flt(r.cout_reel)
	return flt(total, 2)


def _statut(consomme, budget):
	if flt(budget) <= 0:
		return "Dans le budget"
	if flt(consomme) >= flt(budget):
		return "Depasse"
	if flt(consomme) >= flt(budget) * 0.8:
		return "A surveiller"
	return "Dans le budget"


def _alerter_si_seuil(projet, titre, consomme, budget, ancien, nouveau):
	"""Notification Desk seulement au franchissement (pas a chaque enregistrement)."""
	if ancien == nouveau:
		return
	if nouveau == "A surveiller":
		_envoyer_alerte(projet, titre, "80 %", consomme, budget)
	elif nouveau == "Depasse":
		_envoyer_alerte(projet, titre, "100 %", consomme, budget)


def _envoyer_alerte(projet, titre, seuil, consomme, budget):
	sujet = f"Budget GPU : {titre} a franchi {seuil}"
	texte = (
		f"Le projet {titre} ({projet}) a consommé {flt(consomme, 2)} DH "
		f"sur un budget de {flt(budget, 2)} DH ({seuil})."
	)
	frappe.msgprint(
		sujet,
		title="Alerte budget",
		indicator="red" if seuil == "100 %" else "orange",
		alert=True,
	)
	for user in _destinataires():
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"type": "Alert",
				"subject": sujet,
				"email_content": texte,
				"document_type": "Project",
				"document_name": projet,
				"from_user": frappe.session.user,
				"for_user": user,
			}
		).insert(ignore_permissions=True)


def _destinataires():
	users = set(get_users_with_role("Responsable IA") or [])
	if frappe.session.user and frappe.session.user != "Guest":
		users.add(frappe.session.user)
	return users
