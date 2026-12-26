"""API de precios. POST / con una lista de avisos en JSON; responde la lista de precios sugeridos."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

MODELO = json.load(open("/srv/modelo/modelo.json"))
ZONAS = {"Miraflores": 1.0, "Barranco": 0.8, "Lince": 0.35, "Comas": 0.0}


def variables(aviso):
    return [1.0, aviso["area_total"], aviso["dormitorios"], ZONAS[aviso["distrito"]]]


def predecir(aviso):
    return round(sum(w * v for w, v in zip(MODELO["pesos"], variables(aviso))))


class Api(BaseHTTPRequestHandler):
    def do_POST(self):
        avisos = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        cuerpo = json.dumps([predecir(a) for a in avisos]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


print(f"modelo {MODELO['version']} escuchando en 127.0.0.1:8500", flush=True)
HTTPServer(("127.0.0.1", 8500), Api).serve_forever()
