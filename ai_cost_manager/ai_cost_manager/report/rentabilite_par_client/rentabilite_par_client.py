# Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
# For license information, please see license.txt

import frappe
from frappe.query_builder.functions import Sum
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{
			"label": "Client",
			"fieldname": "client",
			"fieldtype": "Link",
			"options": "Customer",
			"width": 180,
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
			projet.customer.as_("client"),
			Sum(releve.heures).as_("heures"),
			Sum(releve.cout_reel).as_("cout_reel"),
			Sum(releve.montant_facturable).as_("montant_facturable"),
			Sum(releve.marge).as_("marge"),
		)
		.groupby(projet.customer)
	)

	if filters.get("from_date"):
		query = query.where(releve.date >= filters.get("from_date"))
	if filters.get("to_date"):
		query = query.where(releve.date <= filters.get("to_date"))
	if filters.get("client"):
		query = query.where(projet.customer == filters.get("client"))

	rows = query.run(as_dict=True)
	for row in rows:
		montant = flt(row.get("montant_facturable"))
		row["taux_marge"] = (flt(row.get("marge")) / montant) * 100 if montant else 0
	return rows
