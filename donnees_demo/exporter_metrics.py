"""Exporter Prometheus simule. Etiquette : projet = nom du document Project.

Usage (conteneur) :
  python donnees_demo/exporter_metrics.py
Puis : http://127.0.0.1:9100/metrics
"""
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 9100

# Noms de documents Project (pas le titre affiche).
PROJETS = {
	"PROJ-0001": 4.5,
	"PROJ-0002": 3.2,
	"PROJ-0003": 1.8,
}


def texte_metrics():
	lignes = [
		"# HELP gpu_heures Heures GPU/CPU simulees (temps CPU consomme)",
		"# TYPE gpu_heures gauge",
	]
	for projet, heures in PROJETS.items():
		lignes.append(f'gpu_heures{{projet="{projet}"}} {heures}')
	return "\n".join(lignes) + "\n"


class Handler(BaseHTTPRequestHandler):
	def do_GET(self):
		chemin = self.path.split("?", 1)[0]
		if chemin != "/metrics":
			self.send_error(404)
			return
		corps = texte_metrics().encode("utf-8")
		self.send_response(200)
		self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
		self.send_header("Content-Length", str(len(corps)))
		self.end_headers()
		self.wfile.write(corps)

	def log_message(self, format, *args):
		print(self.address_string(), "-", format % args)


if __name__ == "__main__":
	print(f"Exporter /metrics sur http://0.0.0.0:{PORT}/metrics")
	HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
