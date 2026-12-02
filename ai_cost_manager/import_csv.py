import csv

import frappe
from frappe import _
from frappe.utils import flt, getdate

COLONNES_OBLIGATOIRES = ["projet", "ressource", "date", "heures"]

CHAMPS_REQUIS = ["projet", "ressource", "date", "heures", "source", "reference_source", "statut"]


def verifier_doctype():
    meta = frappe.get_meta("Releve de Consommation")
    absents = [c for c in CHAMPS_REQUIS if not meta.has_field(c)]
    if absents:
        frappe.throw(_("Champs absents du Releve de Consommation : {0}").format(", ".join(absents)))


def importer_csv(chemin):
    """Cree un Releve de Consommation par ligne du CSV (format du contrat commun).

    Une ligne dont la reference_source existe deja est ignoree.
    Retourne un resume : lignes creees, ignorees, en erreur.
    """
    verifier_doctype()  # <--- L'APPEL EST ICI

    resume = {"crees": 0, "ignores": 0, "erreurs": []}

    with open(chemin, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        colonnes = lecteur.fieldnames or []
        manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in colonnes]
        if manquantes:
            frappe.throw(_("Colonnes manquantes : {0}").format(", ".join(manquantes)))

        for numero, ligne in enumerate(lecteur, start=2):  # ligne 1 = en-tete
            try:
                projet = (ligne.get("projet") or "").strip()
                ressource = (ligne.get("ressource") or "").strip()
                heures = flt(ligne.get("heures"))
                jour = getdate((ligne.get("date") or "").strip())

                if not frappe.db.exists("Project", projet):
                    raise ValueError(f"projet inconnu : {projet}")
                if not frappe.db.exists("Ressource GPU", ressource):
                    raise ValueError(f"ressource inconnue : {ressource}")
                if heures <= 0:
                    raise ValueError("heures doit etre superieur a 0")

                reference = (ligne.get("reference_source") or "").strip()
                if not reference:
                    reference = f"csv-{projet}-{ressource}-{jour}-{heures}"

                if frappe.db.exists("Releve de Consommation", {"reference_source": reference}):
                    resume["ignores"] += 1
                    continue

                frappe.get_doc({
                    "doctype": "Releve de Consommation",
                    "projet": projet,
                    "ressource": ressource,
                    "date": jour,
                    "heures": heures,
                    "source": "CSV",
                    "reference_source": reference,
                    "statut": "Brouillon",
                }).insert()
                resume["crees"] += 1
            except Exception as e:
                resume["erreurs"].append(f"ligne {numero} : {e}")

    frappe.db.commit()
    print(resume)
    return resume
def resume_par_projet():
    """Affiche heures, cout, facturable et marge par projet, a comparer avec
    donnees_demo/recapitulatif_attendu.csv."""
    releves = frappe.get_all(
        "Releve de Consommation",
        fields=["projet", "heures", "cout_reel", "montant_facturable", "marge"],
        limit_page_length=0,
    )
    totaux = {}
    for r in releves:
        t = totaux.setdefault(r.projet, {"heures": 0.0, "cout": 0.0, "facturable": 0.0, "marge": 0.0})
        t["heures"] += flt(r.heures)
        t["cout"] += flt(r.cout_reel)
        t["facturable"] += flt(r.montant_facturable)
        t["marge"] += flt(r.marge)

    for projet in sorted(totaux):
        t = totaux[projet]
        print(f"{projet}  heures={flt(t['heures'], 2)}  cout={flt(t['cout'], 2)}  "
              f"facturable={flt(t['facturable'], 2)}  marge={flt(t['marge'], 2)}")
    print(f"Total : {len(releves)} releves")
    return totaux