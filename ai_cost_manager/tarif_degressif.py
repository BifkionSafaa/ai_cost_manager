"""Tarif degressif (EF-12) : remise sur les heures au-dela d'un seuil mensuel.

Regle validee avec Safaa : la remise ne s'applique qu'aux heures qui depassent
le seuil, pas a tout le releve. Le seuil se compte par mois, pour un meme
client et une meme ressource.
"""
import frappe
from frappe.utils import flt, get_first_day, get_last_day, getdate


def prix_moyen(heures, prix, seuil, remise_pct, deja):
    """Prix horaire moyen d'un releve de `heures`, sachant que `deja` heures
    ont deja ete consommees ce mois-ci (meme client, meme ressource).

    Les heures jusqu'au seuil sont au prix normal, les suivantes au prix remise.
    Le montant reste egal a heures * prix moyen (formule du contrat).
    """
    heures, prix, seuil = flt(heures), flt(prix), flt(seuil)
    remise_pct, deja = flt(remise_pct), flt(deja)

    if heures <= 0 or seuil <= 0 or remise_pct <= 0:
        return prix

    heures_normales = max(0.0, min(heures, seuil - deja))
    heures_remisees = heures - heures_normales
    prix_remise = prix * (1 - remise_pct / 100)
    montant = heures_normales * prix + heures_remisees * prix_remise
    return montant / heures


def heures_precedentes(client, ressource, jour, nom=None):
    """Heures deja enregistrees ce mois-ci pour ce client et cette ressource,
    sur les releves qui precedent celui-ci (date, puis numero)."""
    jour = getdate(jour)
    debut, fin = get_first_day(jour), get_last_day(jour)

    projets = frappe.get_all("Project", filters={"customer": client}, pluck="name")
    if not projets:
        return 0.0

    releves = frappe.get_all(
        "Releve de Consommation",
        filters={
            "projet": ["in", projets],
            "ressource": ressource,
            "date": ["between", [debut, fin]],
        },
        fields=["name", "date", "heures", "statut", "motif_rejet"],
        limit_page_length=0,
    )

    cle_courante = (jour, nom or "\uffff")  # un releve sans numero passe apres les autres du jour
    total = 0.0
    for r in releves:
        if nom and r.name == nom:
            continue
        if (getdate(r.date), r.name) >= cle_courante:
            continue
        if r.statut == "Brouillon" and (r.motif_rejet or "").strip():
            continue  # releve rejete : ne compte pas (comme pour le budget)
        total += flt(r.heures)
    return total


def prix_avec_remise(doc, client, grille):
    """Prix applique d'un releve : prix de la grille, avec remise au-dela du seuil."""
    prix = flt(grille.prix_horaire)
    if flt(grille.seuil_heures) <= 0 or flt(grille.remise_pct) <= 0:
        return prix

    deja = heures_precedentes(client, doc.ressource, doc.date, doc.name)
    return prix_moyen(doc.heures, prix, grille.seuil_heures, grille.remise_pct, deja)