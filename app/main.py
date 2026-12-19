"""Aplicación didáctica: portal sencillo de pedidos, sin dependencias externas."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


def estado_por_tiempo(milisegundos):
    """Decide si el tiempo de respuesta es aceptable para este ejemplo."""
    if milisegundos < 0:
        raise ValueError("El tiempo no puede ser negativo")
    return "saludable" if milisegundos <= 500 else "revisar"


def modo_mantenimiento_activo():
    """Lee MAINTENANCE_MODE en cada consulta; solo 'true' activa el mantenimiento."""
    return os.environ.get("MAINTENANCE_MODE", "false").strip().lower() == "true"


def estado_salud():
    """Devuelve el código HTTP y el cuerpo que debe responder la ruta /salud."""
    if modo_mantenimiento_activo():
        return 503, {"aplicacion": "portal-pedidos", "estado": "mantenimiento", "version": "1.1"}
    return 200, {"aplicacion": "portal-pedidos", "estado": "activo", "version": "1.1"}


class Manejador(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/salud"):
            self.send_error(404, "Ruta no encontrada")
            return
        codigo, respuesta = estado_salud()
        datos = json.dumps(respuesta).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", "8080"))
    print(f"Portal de ejemplo disponible en http://localhost:{puerto}", flush=True)
    print(f"MAINTENANCE_MODE={os.environ.get('MAINTENANCE_MODE', '(no definida)')}", flush=True)
    HTTPServer(("0.0.0.0", puerto), Manejador).serve_forever()
