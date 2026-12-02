// Copyright (c) 2026, SAFAA BIFKIOUN - RACHIDA AMOURAK and contributors
// For license information, please see license.txt

frappe.query_reports["Cout par Projet"] = {
	filters: [
		{
			fieldname: "from_date",
			label: "Du",
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
		},
		{
			fieldname: "to_date",
			label: "Au",
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "projet",
			label: "Projet",
			fieldtype: "Link",
			options: "Project",
		},
		{
			fieldname: "client",
			label: "Client",
			fieldtype: "Link",
			options: "Customer",
		},
	],
};
