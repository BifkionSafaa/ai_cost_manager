import frappe
from frappe import _


def verifier_rejet(doc, methode=None):
    """Controle les transitions du workflow du Releve de Consommation."""
    avant = doc.get_doc_before_save()
    if not avant:
        return

    # Rejet : Valide -> Brouillon, le motif est obligatoire.
    if avant.statut == "Validé" and doc.statut == "Brouillon":
        if not (doc.motif_rejet or "").strip():
            frappe.throw(_("Un motif de rejet est obligatoire pour rejeter un releve."))

    # Nouvelle validation apres correction : on efface l'ancien motif,
    # sinon un futur rejet passerait avec un motif périmé.
    if avant.statut == "Brouillon" and doc.statut == "Validé":
        doc.motif_rejet = ""