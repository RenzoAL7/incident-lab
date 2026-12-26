"""Tienda: servidor HTTP mínimo. El puerto se define en /etc/tienda.env."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer

VERSION = "2.3.0"
PORT = int(os.environ["PORT"])


class Tienda(BaseHTTPRequestHandler):
    def do_GET(self):
        cuerpo = f"<h1>Tienda</h1><p>Versión {VERSION}</p>\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


print(f"tienda {VERSION} escuchando en 127.0.0.1:{PORT}", flush=True)
HTTPServer(("127.0.0.1", PORT), Tienda).serve_forever()
