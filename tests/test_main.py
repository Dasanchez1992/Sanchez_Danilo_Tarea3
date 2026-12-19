import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from unittest import mock

from app.main import Manejador, estado_por_tiempo, estado_salud


class PruebasEstado(unittest.TestCase):
    def test_respuesta_rapida(self):
        self.assertEqual(estado_por_tiempo(200), "saludable")

    def test_limite_aceptable(self):
        self.assertEqual(estado_por_tiempo(500), "saludable")

    def test_respuesta_lenta(self):
        self.assertEqual(estado_por_tiempo(750), "revisar")

    def test_rechaza_tiempo_negativo(self):
        with self.assertRaises(ValueError):
            estado_por_tiempo(-1)


class PruebasModoMantenimiento(unittest.TestCase):
    """Cada prueba fija MAINTENANCE_MODE por sí misma, sin depender del entorno externo."""

    def test_variable_no_definida_responde_activo(self):
        entorno = {k: v for k, v in os.environ.items() if k != "MAINTENANCE_MODE"}
        with mock.patch.dict(os.environ, entorno, clear=True):
            codigo, cuerpo = estado_salud()
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["estado"], "activo")

    def test_mantenimiento_false_responde_activo(self):
        with mock.patch.dict(os.environ, {"MAINTENANCE_MODE": "false"}):
            codigo, cuerpo = estado_salud()
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["estado"], "activo")

    def test_mantenimiento_true_responde_503(self):
        with mock.patch.dict(os.environ, {"MAINTENANCE_MODE": "true"}):
            codigo, cuerpo = estado_salud()
        self.assertEqual(codigo, 503)
        self.assertEqual(cuerpo["estado"], "mantenimiento")


class PruebasRutaSalud(unittest.TestCase):
    """Levanta el servidor en un hilo y consulta /salud por HTTP real."""

    @classmethod
    def setUpClass(cls):
        cls.servidor = HTTPServer(("127.0.0.1", 0), Manejador)
        cls.url = f"http://127.0.0.1:{cls.servidor.server_address[1]}/salud"
        cls.hilo = threading.Thread(target=cls.servidor.serve_forever, daemon=True)
        cls.hilo.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def consultar(self):
        try:
            with urllib.request.urlopen(self.url, timeout=5) as respuesta:
                return respuesta.status, json.loads(respuesta.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_salud_http_200_sin_mantenimiento(self):
        with mock.patch.dict(os.environ, {"MAINTENANCE_MODE": "false"}):
            codigo, cuerpo = self.consultar()
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["estado"], "activo")

    def test_salud_http_503_en_mantenimiento(self):
        with mock.patch.dict(os.environ, {"MAINTENANCE_MODE": "true"}):
            codigo, cuerpo = self.consultar()
        self.assertEqual(codigo, 503)
        self.assertEqual(cuerpo["estado"], "mantenimiento")


if __name__ == "__main__":
    unittest.main()
