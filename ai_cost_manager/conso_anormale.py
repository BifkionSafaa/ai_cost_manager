import frappe
from frappe.utils import add_days, flt, getdate
from frappe.utils.user import get_users_with_role

SEUIL = 3


def verifier(doc, methode=None):
	"""Alerte si les heures du releve depassent 3 fois la moyenne des 7 jours precedents."""
	if not doc.projet or not doc.date:
		return
	if doc.statut == "Brouillon" and (doc.motif_rejet or "").strip():
		return
	heures = flt(doc.heures)
	if heures <= 0:
		return
	moyenne = _moyenne_7j(doc.projet, doc.date, exclure=doc.name)
	if moyenne <= 0:
		return
	if heures > moyenne * SEUIL:
		_envoyer_alerte(doc, heures, moyenne)


def _moyenne_7j(projet, date, exclure=None):
	jour = getdate(date)
	debut = add_days(jour, -7)
	fin = add_days(jour, -1)
	releves = frappe.get_all(
		"Releve de Consommation",
		filters={"projet": projet, "date": ["between", [debut, fin]]},
		fields=["name", "heures", "statut", "motif_rejet"],
		limit_page_length=0,
	)
	total = 0.0
	for r in releves:
		if exclure and r.name == exclure:
			continue
		if r.statut == "Brouillon" and (r.motif_rejet or "").strip():
			continue
		total += flt(r.heures)
	return flt(total / 7, 2)


def _envoyer_alerte(doc, heures, moyenne):
	titre = (
		frappe.db.get_value("Project", doc.projet, "project_name") or doc.projet
	)
	sujet = f"Conso anormale : {titre} — {flt(heures, 2)} h"
	texte = (
		f"Le relevé {doc.name} du projet {titre} ({doc.projet}) a {flt(heures, 2)} h. "
		f"La moyenne des 7 jours précédents est {flt(moyenne, 2)} h "
		f"(seuil : {SEUIL} fois = {flt(moyenne * SEUIL, 2)} h)."
	)
	frappe.msgprint(
		sujet,
		title="Consommation anormale",
		indicator="red",
		alert=True,
	)
	for user in _destinataires():
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"type": "Alert",
				"subject": sujet,
				"email_content": texte,
				"document_type": "Releve de Consommation",
				"document_name": doc.name,
				"from_user": frappe.session.user,
				"for_user": user,
			}
		).insert(ignore_permissions=True)


def _destinataires():
	users = set(get_users_with_role("Responsable IA") or [])
	if frappe.session.user and frappe.session.user != "Guest":
		users.add(frappe.session.user)
	return users
