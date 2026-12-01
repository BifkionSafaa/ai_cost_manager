"""
Simulation des consommations GPU/CPU pour le projet ai_cost_manager.

Produit deux fichiers :
  - consommations.csv : colonnes projet,ressource,date,heures (format du contrat commun)
  - recapitulatif_attendu.csv : cout, montant facturable, marge et statut du budget attendus par projet
    (sert a verifier plus tard que le calcul d'ERPNext donne les memes chiffres)

Utilisation : python simulation_consommations.py
"""
import csv
import random
from collections import defaultdict
from datetime import date, timedelta

random.seed(42)  # meme fichier a chaque execution

# ---------------------------------------------------------------------------
# 1. A ADAPTER : mois simule et noms reels crees dans ERPNext
# ---------------------------------------------------------------------------
ANNEE, MOIS = 2026, 11

# Cle = champ "nom" de la Ressource GPU (a creer a l'identique dans ERPNext).
RESSOURCES = {
    "GPU T4":   {"cout_horaire": 0.35, "tarif_base": 0.60},
    "GPU A100": {"cout_horaire": 2.50, "tarif_base": 4.00},
    "CPU":      {"cout_horaire": 0.05, "tarif_base": 0.10},
}

# Exceptions de prix par client : (client, ressource) -> prix_horaire.
# Client C paie l'A100 2,20 EUR/h alors qu'elle lui coute 2,50 EUR/h : marge negative.
GRILLE = {
    ("Client C", "GPU A100"): 2.20,
}

# "nom" = nom du document Project cree dans ERPNext (PROJ-0001, ...). A remplacer par les vrais noms.
# "budget" = custom_budget_mensuel, exprime en cout reel (EUR).
PROJETS = [
    {"nom": "PROJ-0001", "titre": "Client A - Chatbot",    "client": "Client A", "ressource": "GPU T4",   "budget": 60,  "proba": 0.75, "h": (1.0, 5.0)},
    {"nom": "PROJ-0002", "titre": "Client A - Vision",     "client": "Client A", "ressource": "GPU A100", "budget": 100, "proba": 0.70, "h": (3.0, 6.0)},  # depasse son budget
    {"nom": "PROJ-0003", "titre": "Client B - NLP",        "client": "Client B", "ressource": "GPU T4",   "budget": 50,  "proba": 0.60, "h": (1.0, 5.0)},  # dans le budget
    {"nom": "PROJ-0004", "titre": "Client B - Traitement", "client": "Client B", "ressource": "CPU",      "budget": 20,  "proba": 0.80, "h": (2.0, 8.0)},
    {"nom": "PROJ-0005", "titre": "Client C - Recsys",     "client": "Client C", "ressource": "GPU A100", "budget": 120, "proba": 0.60, "h": (2.0, 5.0)},  # marge negative
    {"nom": "PROJ-0006", "titre": "Client C - Batch",      "client": "Client C", "ressource": "CPU",      "budget": 20,  "proba": 0.50, "h": (1.0, 4.0)},
]

# ---------------------------------------------------------------------------
# 2. Generation du fichier de consommations
# ---------------------------------------------------------------------------
def jours_du_mois(annee, mois):
    jour = date(annee, mois, 1)
    while jour.month == mois:
        yield jour
        jour += timedelta(days=1)

lignes = []
for p in PROJETS:
    for jour in jours_du_mois(ANNEE, MOIS):
        if jour.weekday() >= 5:      # pas de consommation le week-end
            continue
        if random.random() < p["proba"]:
            heures = round(random.uniform(*p["h"]), 2)
            lignes.append((p["nom"], p["ressource"], jour.isoformat(), heures))

lignes.sort(key=lambda l: (l[2], l[0]))   # tri par date puis projet

with open("consommations.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["projet", "ressource", "date", "heures"])   # en-tete exact du contrat
    w.writerows(lignes)

# ---------------------------------------------------------------------------
# 3. Recapitulatif attendu (memes formules que le contrat)
# ---------------------------------------------------------------------------
par_projet = {p["nom"]: p for p in PROJETS}
tot = defaultdict(lambda: {"heures": 0.0, "cout": 0.0, "facturable": 0.0})
for nom, ressource, _, heures in lignes:
    p = par_projet[nom]
    cout = heures * RESSOURCES[ressource]["cout_horaire"]
    prix = GRILLE.get((p["client"], ressource), RESSOURCES[ressource]["tarif_base"])
    tot[nom]["heures"] += heures
    tot[nom]["cout"] += cout
    tot[nom]["facturable"] += heures * prix

def statut(cout, budget):
    if cout >= budget:
        return "Depasse"
    if cout >= 0.8 * budget:
        return "A surveiller"
    return "Dans le budget"

recap = []
for p in PROJETS:
    t = tot[p["nom"]]
    marge = t["facturable"] - t["cout"]
    taux = marge / t["facturable"] * 100 if t["facturable"] else 0
    recap.append([p["nom"], p["titre"], p["client"], p["ressource"], round(t["heures"], 2),
                  round(t["cout"], 2), round(t["facturable"], 2), round(marge, 2), round(taux, 1),
                  p["budget"], statut(t["cout"], p["budget"])])

with open("recapitulatif_attendu.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["projet", "titre", "client", "ressource", "heures", "cout_reel",
                "montant_facturable", "marge", "taux_marge", "budget", "statut_attendu"])
    w.writerows(recap)

# ---------------------------------------------------------------------------
# 4. Affichage et controle du scenario de demonstration
# ---------------------------------------------------------------------------
print(f"{len(lignes)} lignes ecrites dans consommations.csv\n")
print(f"{'Projet':<10}{'Client':<10}{'Ressource':<10}{'Heures':>8}{'Cout':>9}{'Factur.':>9}{'Marge':>9}{'Budget':>8}  Statut")
for r in recap:
    print(f"{r[0]:<10}{r[2]:<10}{r[3]:<10}{r[4]:>8}{r[5]:>9}{r[6]:>9}{r[7]:>9}{r[9]:>8}  {r[10]}")

marge_client = defaultdict(float)
for r in recap:
    marge_client[r[2]] += r[7]
print("\nMarge par client :", {c: round(m, 2) for c, m in marge_client.items()})

assert any(r[10] == "Depasse" for r in recap), "Aucun projet ne depasse son budget : ajustez 'budget' ou 'h'."
assert any(r[10] == "A surveiller" for r in recap), "Aucun projet a surveiller : ajustez un budget."
assert any(m < 0 for m in marge_client.values()), "Aucun client a marge negative : baissez le prix dans GRILLE."
print("\nScenario OK : un projet depasse son budget, un est a surveiller, un client est a marge negative.")
