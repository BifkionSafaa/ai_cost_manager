# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

import frappe
from frappe.query_builder.functions import Sum
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{
			"label": "Projet",
			"fieldname": "projet",
			"fieldtype": "Link",
			"options": "Project",
			"width": 160,
		},
		{
			"label": "Nom du projet",
			"fieldname": "project_name",
			"fieldtype": "Data",
			"width": 180,
		},
		{
			"label": "Client",
			"fieldname": "client",
			"fieldtype": "Link",
			"options": "Customer",
			"width": 160,
		},
		{"label": "Heures", "fieldname": "heures", "fieldtype": "Float", "width": 100},
		{
			"label": "Cout reel",
			"fieldname": "cout_reel",
			"fieldtype": "Currency",
			"width": 120,
		},
		{
			"label": "Montant facturable",
			"fieldname": "montant_facturable",
			"fieldtype": "Currency",
			"width": 150,
		},
		{"label": "Marge", "fieldname": "marge", "fieldtype": "Currency", "width": 120},
		{
			"label": "Taux de marge",
			"fieldname": "taux_marge",
			"fieldtype": "Percent",
			"width": 120,
		},
	]
	return columns, _get_data(filters)


def _get_data(filters):
	releve = frappe.qb.DocType("Releve de Consommation")
	projet = frappe.qb.DocType("Project")

	query = (
		frappe.qb.from_(releve)
		.left_join(projet)
		.on(releve.projet == projet.name)
		.select(
			releve.projet,
			projet.project_name,
			projet.customer.as_("client"),
			Sum(releve.heures).as_("heures"),
			Sum(releve.cout_reel).as_("cout_reel"),
			Sum(releve.montant_facturable).as_("montant_facturable"),
			Sum(releve.marge).as_("marge"),
		)
		.groupby(releve.projet, projet.project_name, projet.customer)
	)

	query = _apply_filters(query, releve, projet, filters)
	rows = query.run(as_dict=True)
	for row in rows:
		row["taux_marge"] = _taux(row.get("marge"), row.get("montant_facturable"))
	return rows


def _apply_filters(query, releve, projet, filters):
	if filters.get("from_date"):
		query = query.where(releve.date >= filters.get("from_date"))
	if filters.get("to_date"):
		query = query.where(releve.date <= filters.get("to_date"))
	if filters.get("projet"):
		query = query.where(releve.projet == filters.get("projet"))
	if filters.get("client"):
		query = query.where(projet.customer == filters.get("client"))
	return query


def _taux(marge, montant):
	montant = flt(montant)
	if not montant:
		return 0
	return (flt(marge) / montant) * 100
