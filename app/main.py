"""Aplicación didáctica: portal sencillo de pedidos, sin dependencias externas."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

APP_VERSION = "2.0"
LIMITE_PEDIDOS_PREDETERMINADO = 20


def estado_por_tiempo(milisegundos):
    """Decide si el tiempo de respuesta es aceptable para este ejemplo."""
    if milisegundos < 0:
        raise ValueError("El tiempo no puede ser negativo")
    return "saludable" if milisegundos <= 500 else "revisar"


def entorno_actual():
    return os.environ.get("APP_ENV", "local")


def modo_mantenimiento_activo():
    """Lee MAINTENANCE_MODE en cada consulta; solo 'true' activa el mantenimiento."""
    return os.environ.get("MAINTENANCE_MODE", "false").strip().lower() == "true"


def estado_salud():
    """Devuelve el código HTTP y el cuerpo que debe responder la ruta /salud."""
    cuerpo = {"aplicacion": "portal-pedidos", "version": APP_VERSION, "entorno": entorno_actual()}
    if modo_mantenimiento_activo():
        return 503, {**cuerpo, "estado": "mantenimiento"}
    return 200, {**cuerpo, "estado": "activo"}


def limite_pedidos():
    """Devuelve (límite, origen). LIMITE_PEDIDOS, si está definida, tiene prioridad."""
    valor = os.environ.get("LIMITE_PEDIDOS", "").strip()
    if not valor:
        return LIMITE_PEDIDOS_PREDETERMINADO, "predeterminado"
    if not valor.isdigit() or int(valor) < 1:
        raise ValueError(f"LIMITE_PEDIDOS debe ser un entero positivo (recibido: {valor!r})")
    return int(valor), "configurado"


def respuesta_limite():
    """Devuelve el código HTTP y el cuerpo que debe responder la ruta /pedidos/limite."""
    cuerpo = {"aplicacion": "portal-pedidos", "version": APP_VERSION, "entorno": entorno_actual()}
    try:
        limite, origen = limite_pedidos()
    except ValueError as error:
        return 500, {**cuerpo, "error": str(error)}
    return 200, {**cuerpo, "limite_pedidos": limite, "origen": origen}


class Manejador(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/salud"):
            codigo, respuesta = estado_salud()
        elif self.path == "/pedidos/limite":
            codigo, respuesta = respuesta_limite()
        else:
            self.send_error(404, "Ruta no encontrada")
            return
        datos = json.dumps(respuesta).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", "8080"))
    print(f"Portal de ejemplo v{APP_VERSION} disponible en http://localhost:{puerto}", flush=True)
    print(f"MAINTENANCE_MODE={os.environ.get('MAINTENANCE_MODE', '(no definida)')} "
          f"LIMITE_PEDIDOS={os.environ.get('LIMITE_PEDIDOS', '(no definida)')}", flush=True)
    HTTPServer(("0.0.0.0", puerto), Manejador).serve_forever()
