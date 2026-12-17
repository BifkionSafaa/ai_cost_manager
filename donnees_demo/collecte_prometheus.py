#!/usr/bin/env python3
"""Collecte les consommations dans Prometheus et les envoie a l'API du module (EF-18).

Pour chaque fenetre terminee (1 h par defaut), le script :
  1. interroge Prometheus : sum by (projet) (gpu_heures)  [gauge, lecture directe]
  2. convertit les heures directement (pas de division par 3600)
  3. appelle ai_cost_manager.api.receive_usage avec une reference_source
     deterministe (prom-<projet>-<ressource>-<fenetre>) : relance ou rejouer les memes
     fenetres ne cree donc aucun doublon (EF-17).

Variables d'environnement (valeurs par defaut entre parentheses) :
  PROM_URL (http://prometheus:9090)   ERP_URL (http://localhost:8000)
  ERP_SITE (development.localhost)    ERP_API_KEY / ERP_API_SECRET (obligatoires hors simulation)
  METRIQUE (gpu_heures)               RESSOURCE_PAR_DEFAUT (CPU)

Exemples :
  python3 collecte_prometheus.py --simulation            # affiche sans envoyer
  python3 collecte_prometheus.py                         # 3 dernieres heures terminees
  python3 collecte_prometheus.py --pas-minutes 5         # fenetres de 5 min (tests)
  python3 collecte_prometheus.py --boucle                # toutes les 5 minutes
"""
import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

PROM_URL = os.environ.get("PROM_URL", "http://prometheus:9090")
ERP_URL = os.environ.get("ERP_URL", "http://localhost:8000")
ERP_SITE = os.environ.get("ERP_SITE", "development.localhost")
API_KEY = os.environ.get("ERP_API_KEY", "")
API_SECRET = os.environ.get("ERP_API_SECRET", "")
METRIQUE = os.environ.get("METRIQUE", "gpu_heures")
RESSOURCE_PAR_DEFAUT = os.environ.get("RESSOURCE_PAR_DEFAUT", "CPU")
METHODE = "/api/method/ai_cost_manager.api.receive_usage"
PAUSE_BOUCLE = 300  # secondes


def fenetres_terminees(nombre, pas_minutes, maintenant=None):
    """Les `nombre` dernieres fenetres entierement ecoulees, de la plus ancienne a la plus recente."""
    maintenant = maintenant or datetime.now(timezone.utc)
    pas = timedelta(minutes=pas_minutes)
    minutes = maintenant.hour * 60 + maintenant.minute
    arrondi = (minutes // pas_minutes) * pas_minutes
    fin = maintenant.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=arrondi)
    return [(fin - (i + 1) * pas, fin - i * pas) for i in range(nombre - 1, -1, -1)]


def reference(projet, ressource, debut, pas_minutes):
    """Reference deterministe : meme fenetre, meme projet, meme ressource = meme reference."""
    fmt = "%Y%m%d%H" if pas_minutes >= 60 else "%Y%m%d%H%M"
    return f"prom-{projet}-{ressource}-{debut.strftime(fmt)}"


def interroger(fin, pas_minutes):
    """Consommation (en heures) par projet sur la fenetre qui se termine a `fin`."""
    # gpu_heures est une GAUGE : on lit la valeur directement, sans increase()
    requete = f"sum by (projet) ({METRIQUE})"
    r = requests.get(
        f"{PROM_URL}/api/v1/query",
        params={"query": requete, "time": fin.timestamp()},
        timeout=15,
    )
    r.raise_for_status()
    donnees = r.json()
    if donnees.get("status") != "success":
        raise RuntimeError(f"Prometheus a repondu : {donnees}")

    lignes = []
    for serie in donnees["data"]["result"]:
        etiquettes = serie["metric"]
        projet = etiquettes.get("projet")
        ressource = etiquettes.get("ressource") or RESSOURCE_PAR_DEFAUT
        if not projet or not ressource:
            print(f"  ignore (etiquette projet ou ressource absente) : {etiquettes}")
            continue
        # gpu_heures est deja en heures (gauge), pas en secondes
        heures = round(float(serie["value"][1]), 4)
        if heures <= 0:
            continue
        lignes.append({"projet": projet, "ressource": ressource, "heures": heures})
    return lignes


def envoyer(ligne, simulation=False):
    """Envoie un releve a l'API. Retourne 'cree', 'doublon', 'erreur' ou 'simule'."""
    if simulation:
        print(f"  [simulation] {ligne}")
        return "simule"

    entetes = {"Authorization": f"token {API_KEY}:{API_SECRET}", "Host": ERP_SITE}
    try:
        r = requests.post(ERP_URL + METHODE, json=ligne, headers=entetes, timeout=20)
    except requests.RequestException as e:
        print(f"  erreur reseau : {e}")
        return "erreur"

    if r.status_code != 200:
        print(f"  erreur {r.status_code} pour {ligne['reference_source']} : {r.text[:300]}")
        return "erreur"
    message = r.json().get("message") or {}
    return "doublon" if message.get("doublon") else "cree"


def collecter(nombre, pas_minutes, simulation=False):
    resume = {"cree": 0, "doublon": 0, "erreur": 0, "simule": 0}
    for debut, fin in fenetres_terminees(nombre, pas_minutes):
        print(f"Fenetre {debut:%Y-%m-%d %H:%M} -> {fin:%H:%M} (UTC)")
        for ligne in interroger(fin, pas_minutes):
            ligne["date"] = debut.date().isoformat()
            ligne["reference_source"] = reference(ligne["projet"], ligne["ressource"], debut, pas_minutes)
            resume[envoyer(ligne, simulation)] += 1
    print(f"Resume : {resume}")
    return resume


def main():
    parseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parseur.add_argument("--fenetres", type=int, default=3, help="nombre de fenetres terminees a traiter (defaut 3)")
    parseur.add_argument("--pas-minutes", type=int, default=60, help="duree d'une fenetre en minutes (defaut 60)")
    parseur.add_argument("--boucle", action="store_true", help="relancer toutes les 5 minutes")
    parseur.add_argument("--simulation", action="store_true", help="afficher sans appeler l'API")
    args = parseur.parse_args()

    if not args.simulation and not (API_KEY and API_SECRET):
        sys.exit("ERP_API_KEY et ERP_API_SECRET sont obligatoires (ou utilise --simulation).")

    while True:
        try:
            collecter(args.fenetres, args.pas_minutes, args.simulation)
        except Exception as e:  # le script doit survivre a une panne passagere
            print(f"Echec de la collecte : {e}")
            if not args.boucle:
                raise
        if not args.boucle:
            break
        time.sleep(PAUSE_BOUCLE)


if __name__ == "__main__":
    main()