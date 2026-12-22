"""EF-20 : Relevé automatique depuis Prometheus (métrique cAdvisor déjà scrapée).

On n'interroge pas cAdvisor. Même PromQL que donnees_demo/collecte_prometheus.py
en mode compteur : increase(container_cpu_usage_seconds_total) / 3600, étiquette
container_label_projet. Ici le script tourne dans ERPNext (bouton Desk + cron),
sans clé API HTTP.
"""

from datetime import datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
import json

import frappe
from frappe import _
from frappe.utils import flt

METRIQUE = "container_cpu_usage_seconds_total"
ETIQUETTE_PROJET = "container_label_projet"
RESSOURCE = "CPU"
PAS_MINUTES = 5


def _prom_url():
	return (
		frappe.conf.get("prometheus_url")
		or frappe.conf.get("prom_url")
		or "http://prometheus:9090"
	).rstrip("/")


def fenetres_terminees(nombre, pas_minutes, maintenant=None):
	"""Les `nombre` dernieres fenetres entierement ecoulees (UTC)."""
	maintenant = maintenant or datetime.now(timezone.utc)
	pas = timedelta(minutes=pas_minutes)
	minutes = maintenant.hour * 60 + maintenant.minute
	arrondi = (minutes // pas_minutes) * pas_minutes
	fin = maintenant.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
		minutes=arrondi
	)
	return [(fin - (i + 1) * pas, fin - i * pas) for i in range(nombre - 1, -1, -1)]


def fenetres_a_collecter(nombre, pas_minutes, inclure_en_cours=False):
	terminees = fenetres_terminees(nombre, pas_minutes)
	if not inclure_en_cours:
		return [(d, f, pas_minutes) for d, f in terminees]

	maintenant = datetime.now(timezone.utc)
	debut_en_cours = terminees[-1][1] if terminees else maintenant
	ecoule = max(1, int((maintenant - debut_en_cours).total_seconds() // 60) or 1)
	return [(d, f, pas_minutes) for d, f in terminees] + [
		(debut_en_cours, maintenant, ecoule)
	]


def reference(projet, ressource, debut, pas_minutes):
	fmt = "%Y%m%d%H" if pas_minutes >= 60 else "%Y%m%d%H%M"
	return f"prom-{projet}-{ressource}-{debut.strftime(fmt)}"


def assurer_ressource_cpu():
	"""Le Relevé V4 pointe vers une Ressource GPU nommée CPU (type CPU)."""
	if frappe.db.exists("Ressource GPU", RESSOURCE):
		return RESSOURCE

	meme_type = frappe.db.get_value("Ressource GPU", {"type": "CPU"}, "name")
	if meme_type:
		return meme_type

	modeles = frappe.get_all(
		"Ressource GPU",
		fields=["cout_horaire", "tarif_base"],
		limit=1,
	)
	modele = modeles[0] if modeles else None
	frappe.get_doc(
		{
			"doctype": "Ressource GPU",
			"nom": RESSOURCE,
			"type": "CPU",
			"fournisseur": "Local",
			"cout_horaire": flt(modele["cout_horaire"]) if modele else 1,
			"tarif_base": flt(modele["tarif_base"]) if modele else 2,
		}
	).insert(ignore_permissions=True)
	return RESSOURCE


def interroger(fin, pas_minutes):
	"""Heures CPU par projet, lues dans Prometheus (pas dans cAdvisor)."""
	requete = (
		f"sum by ({ETIQUETTE_PROJET}) (increase({METRIQUE}[{pas_minutes}m]))"
	)
	url = _prom_url() + "/api/v1/query?" + urlencode(
		{"query": requete, "time": fin.timestamp()}
	)
	try:
		with urlopen(url, timeout=15) as reponse:
			donnees = json.loads(reponse.read().decode())
	except (URLError, TimeoutError, OSError) as e:
		raise RuntimeError(f"Prometheus injoignable ({_prom_url()}) : {e}") from e

	if donnees.get("status") != "success":
		raise RuntimeError(f"Prometheus a repondu : {donnees}")

	lignes = []
	for serie in donnees["data"]["result"]:
		projet = (serie["metric"].get(ETIQUETTE_PROJET) or "").strip()
		if not projet:
			continue
		secondes = float(serie["value"][1])
		heures = round(secondes / 3600, 4)
		if heures <= 0:
			continue
		lignes.append({"projet": projet, "heures": heures})
	return lignes


def collecter(nombre=12, pas_minutes=PAS_MINUTES, inclure_en_cours=False):
	"""Cree un Relevé par fenêtre et par Project dont l'étiquette Docker correspond."""
	ressource = assurer_ressource_cpu()
	resume = {
		"crees": 0,
		"doublons": 0,
		"mis_a_jour": 0,
		"ignores": 0,
		"erreurs": [],
		"lignes": [],
	}

	from ai_cost_manager.api import receive_usage

	for debut, fin, largeur in fenetres_a_collecter(nombre, pas_minutes, inclure_en_cours):
		try:
			mesures = interroger(fin, largeur)
		except Exception as e:
			frappe.log_error(title="Collecte Prometheus V4", message=str(e))
			resume["erreurs"].append(str(e))
			break

		for mesure in mesures:
			projet = mesure["projet"]
			if not frappe.db.exists("Project", projet):
				resume["ignores"] += 1
				resume["erreurs"].append(f"projet inconnu : {projet}")
				continue

			ref = reference(projet, ressource, debut, pas_minutes)
			existant = frappe.db.exists(
				"Releve de Consommation", {"reference_source": ref}
			)
			if existant:
				doc = frappe.get_doc("Releve de Consommation", existant)
				if doc.statut == "Brouillon" and flt(mesure["heures"]) > flt(doc.heures):
					doc.heures = mesure["heures"]
					doc.save(ignore_permissions=True)
					resume["mis_a_jour"] += 1
					etat = "mis_a_jour"
				else:
					resume["doublons"] += 1
					etat = "doublon"
				resume["lignes"].append(
					{
						"name": doc.name,
						"etat": etat,
						"projet": projet,
						"heures": mesure["heures"],
						"reference_source": ref,
					}
				)
				continue

			ligne = {
				"projet": projet,
				"ressource": ressource,
				"date": debut.date().isoformat(),
				"heures": mesure["heures"],
				"reference_source": ref,
			}
			try:
				reponse = receive_usage(**ligne)
			except Exception as e:
				resume["erreurs"].append(f"{projet} : {e}")
				continue

			resume["crees"] += 1
			resume["lignes"].append(
				{
					"name": reponse.get("name"),
					"etat": "cree",
					"projet": projet,
					"heures": mesure["heures"],
					"reference_source": ref,
				}
			)

	return resume


def collecter_planifie():
	"""Hook scheduler : 2 dernières fenêtres de 5 min."""
	collecter(nombre=2, pas_minutes=PAS_MINUTES)


@frappe.whitelist()
def collecter_depuis_desk(fenetres=12, pas_minutes=PAS_MINUTES):
	"""Bouton Desk : Relevés CPU depuis Prometheus (métrique cAdvisor)."""
	if not frappe.has_permission("Releve de Consommation", "create"):
		frappe.throw(_("Pas le droit de créer un Relevé."))
	return collecter(
		nombre=int(fenetres),
		pas_minutes=int(pas_minutes),
		inclure_en_cours=True,
	)
