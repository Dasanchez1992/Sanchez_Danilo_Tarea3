import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from unittest import mock

from app.main import (
    APP_VERSION,
    LIMITE_PEDIDOS_PREDETERMINADO,
    Manejador,
    estado_por_tiempo,
    estado_salud,
    limite_pedidos,
)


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


class PruebasLimitePedidos(unittest.TestCase):
    """LIMITE_PEDIDOS tiene prioridad sobre el valor predeterminado de cada versión."""

    def test_predeterminado_corresponde_a_la_version(self):
        self.assertEqual(LIMITE_PEDIDOS_PREDETERMINADO, {"1.0": 10, "2.0": 20}[APP_VERSION])

    def test_sin_variable_usa_predeterminado(self):
        entorno = {k: v for k, v in os.environ.items() if k != "LIMITE_PEDIDOS"}
        with mock.patch.dict(os.environ, entorno, clear=True):
            self.assertEqual(limite_pedidos(), (LIMITE_PEDIDOS_PREDETERMINADO, "predeterminado"))

    def test_variable_tiene_prioridad(self):
        with mock.patch.dict(os.environ, {"LIMITE_PEDIDOS": "5"}):
            self.assertEqual(limite_pedidos(), (5, "configurado"))

    def test_variable_invalida_se_rechaza(self):
        for valor in ("abc", "0", "-3"):
            with self.subTest(valor=valor), mock.patch.dict(os.environ, {"LIMITE_PEDIDOS": valor}):
                with self.assertRaises(ValueError):
                    limite_pedidos()


class PruebasRutaSalud(unittest.TestCase):
    """Levanta el servidor en un hilo y consulta /salud por HTTP real."""

    @classmethod
    def setUpClass(cls):
        cls.servidor = HTTPServer(("127.0.0.1", 0), Manejador)
        cls.base = f"http://127.0.0.1:{cls.servidor.server_address[1]}"
        cls.hilo = threading.Thread(target=cls.servidor.serve_forever, daemon=True)
        cls.hilo.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def consultar(self, ruta="/salud"):
        try:
            with urllib.request.urlopen(self.base + ruta, timeout=5) as respuesta:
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

    def test_limite_http_predeterminado(self):
        entorno = {k: v for k, v in os.environ.items() if k != "LIMITE_PEDIDOS"}
        with mock.patch.dict(os.environ, entorno, clear=True):
            codigo, cuerpo = self.consultar("/pedidos/limite")
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["limite_pedidos"], LIMITE_PEDIDOS_PREDETERMINADO)
        self.assertEqual(cuerpo["origen"], "predeterminado")
        self.assertEqual(cuerpo["version"], APP_VERSION)

    def test_limite_http_configurado(self):
        with mock.patch.dict(os.environ, {"LIMITE_PEDIDOS": "5"}):
            codigo, cuerpo = self.consultar("/pedidos/limite")
        self.assertEqual(codigo, 200)
        self.assertEqual(cuerpo["limite_pedidos"], 5)
        self.assertEqual(cuerpo["origen"], "configurado")

    def test_limite_http_invalido_responde_500(self):
        with mock.patch.dict(os.environ, {"LIMITE_PEDIDOS": "muchos"}):
            codigo, cuerpo = self.consultar("/pedidos/limite")
        self.assertEqual(codigo, 500)
        self.assertIn("error", cuerpo)

    def test_ruta_inexistente_responde_404(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(self.base + "/no-existe", timeout=5)
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
