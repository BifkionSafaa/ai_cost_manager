import csv
import io

import frappe
from frappe import _
from frappe.utils import flt, getdate

COLONNES_OBLIGATOIRES = ["projet", "ressource", "date", "heures"]

CHAMPS_REQUIS = ["projet", "ressource", "date", "heures", "source", "reference_source", "statut"]

MAX_LIGNES = 5000


def verifier_doctype():
    meta = frappe.get_meta("Releve de Consommation")
    absents = [c for c in CHAMPS_REQUIS if not meta.has_field(c)]
    if absents:
        frappe.throw(_("Champs absents du Releve de Consommation : {0}").format(", ".join(absents)))


def _importer_lecteur(lecteur):
    """Cree un Releve de Consommation par ligne (format du contrat commun).

    Une ligne dont la reference_source existe deja est ignoree.
    Une ligne en erreur est signalee sans arreter les autres.
    """
    resume = {"crees": 0, "ignores": 0, "erreurs": []}

    colonnes = lecteur.fieldnames or []
    manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in colonnes]
    if manquantes:
        frappe.throw(_("Colonnes manquantes : {0}").format(", ".join(manquantes)))

    for numero, ligne in enumerate(lecteur, start=2):  # ligne 1 = en-tete
        if numero - 1 > MAX_LIGNES:
            frappe.throw(_("Fichier trop long : {0} lignes maximum.").format(MAX_LIGNES))

        frappe.db.savepoint("ligne_csv")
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
            frappe.db.rollback(save_point="ligne_csv")
            resume["erreurs"].append(f"ligne {numero} : {e}")

    return resume


def importer_csv(chemin):
    """Import depuis un fichier du disque (bench execute), pour les tests."""
    verifier_doctype()
    with open(chemin, newline="", encoding="utf-8-sig") as f:
        resume = _importer_lecteur(csv.DictReader(f))
    frappe.db.commit()
    print(resume)
    return resume


@frappe.whitelist()
def importer_fichier(file_url):
    """Import depuis un fichier joint dans le Desk (bouton de la liste des releves)."""
    frappe.has_permission("Releve de Consommation", "create", throw=True)
    verifier_doctype()

    if not (file_url or "").lower().endswith(".csv"):
        frappe.throw(_("Le fichier doit etre un CSV."))

    contenu = frappe.get_doc("File", {"file_url": file_url}).get_content()
    if isinstance(contenu, bytes):
        contenu = contenu.decode("utf-8-sig")
    contenu = contenu.lstrip("\ufeff")

    resume = _importer_lecteur(csv.DictReader(io.StringIO(contenu, newline="")))
    frappe.clear_messages()  # pas de fenetre d'alerte par ligne : le resume suffit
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