"""Pruebas del módulo modelo. No llaman a ningún modelo real: usan ModeloFalso."""

import threading
import unittest
from types import SimpleNamespace
from unittest import mock

import httpx
from openai import APIStatusError, RateLimitError

from previa.modelo import Costo, ErrorConfiguracionModelo, ErrorRespuestaModelo, Modelo, ModeloFalso


class TestModeloFalsoJson(unittest.TestCase):
    def test_json_bueno_se_devuelve_tal_cual(self):
        modelo = ModeloFalso([{"nombre": "Ana"}])
        datos = modelo.json("hola {nombre}", nombre="Ana")
        self.assertEqual(datos, {"nombre": "Ana"})
        self.assertEqual(len(modelo.llamadas), 1)
        self.assertEqual(modelo.costo.llamadas, 1)

    def test_un_salto_de_linea_real_dentro_del_texto_se_lee_a_la_primera(self):
        # Al separar párrafos, los modelos escriben saltos de línea reales y no "\n" escapado.
        crudo = '{"sintesis": "Primer párrafo.\n\nSegundo párrafo."}'
        modelo = ModeloFalso([crudo])
        self.assertEqual(modelo.json("x"), {"sintesis": "Primer párrafo.\n\nSegundo párrafo."})
        self.assertEqual(modelo.costo.llamadas, 1)

    def test_json_malo_se_reintenta_una_vez_y_pasa(self):
        modelo = ModeloFalso(["esto no es json", {"nombre": "Ana"}])
        datos = modelo.json("hola")
        self.assertEqual(datos, {"nombre": "Ana"})
        # Dos intentos de texto, pero una sola llamada a json() desde afuera.
        self.assertEqual(modelo.costo.llamadas, 2)
        self.assertEqual(len(modelo.llamadas), 1)

    def test_json_malo_dos_veces_lanza_error_claro(self):
        modelo = ModeloFalso(["esto no es json", "tampoco esto"])
        with self.assertRaises(ErrorRespuestaModelo):
            modelo.json("hola")

    def test_una_lista_no_cuenta_como_diccionario_valido(self):
        modelo = ModeloFalso([[1, 2, 3], {"ok": True}])
        datos = modelo.json("hola")
        self.assertEqual(datos, {"ok": True})

    def test_sin_respuestas_configuradas_lanza_error_claro(self):
        modelo = ModeloFalso([])
        with self.assertRaises(ErrorRespuestaModelo):
            modelo.json("hola")

    def test_rol_principal_y_personas_usan_ids_distintos(self):
        modelo = ModeloFalso([{"ok": True}, {"ok": True}])
        modelo.json("hola", rol="principal")
        modelo.json("hola", rol="personas")
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")
        self.assertEqual(modelo.llamadas[1]["rol"], "personas")

    def test_variables_rellenan_el_prompt(self):
        modelo = ModeloFalso([{"ok": True}])
        modelo.json("público: {publico}, marca: {marca}", publico="mamás", marca="Frisby")
        self.assertEqual(
            modelo.llamadas[0]["variables"], {"publico": "mamás", "marca": "Frisby"}
        )


class ClienteFalso:
    """Imita `cliente.chat.completions.create` devolviendo respuestas ya armadas."""

    def __init__(self, *respuestas):
        self._respuestas = list(respuestas)
        self.pedidos = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **pedido):
        self.pedidos.append(pedido)
        siguiente = self._respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


def error_del_proveedor(estado, clase=APIStatusError):
    """Lo que lanza el SDK cuando el proveedor contesta `estado`."""
    pedido = httpx.Request("POST", "http://localhost/chat/completions")
    return clase(f"Error code: {estado}", response=httpx.Response(estado, request=pedido), body=None)


def respuesta(texto, finish_reason="stop", costo=0.01):
    uso = SimpleNamespace(prompt_tokens=10, completion_tokens=20, cost=costo)
    mensaje = SimpleNamespace(content=texto)
    return SimpleNamespace(choices=[SimpleNamespace(message=mensaje, finish_reason=finish_reason)], usage=uso)


def modelo_con(cliente):
    modelo = Modelo(api_key="x", base_url="http://localhost", modelo_principal="p", modelo_personas="q")
    modelo.cliente = cliente
    return modelo


class TestModeloRealConClienteFalso(unittest.TestCase):
    def test_usa_el_tope_por_defecto_y_permite_cambiarlo_por_llamada(self):
        cliente = ClienteFalso(respuesta('{"ok": true}'), respuesta('{"ok": true}'))
        modelo = modelo_con(cliente)
        modelo.json("hola")
        modelo.json("hola", max_tokens=16000)
        self.assertEqual([p["max_tokens"] for p in cliente.pedidos], [8192, 16000])

    def test_respuesta_cortada_por_el_tope_falla_claro_sin_reintentar_y_cobra_una_vez(self):
        cliente = ClienteFalso(respuesta('{"personas": [', finish_reason="length"))
        modelo = modelo_con(cliente)
        with self.assertRaises(ErrorRespuestaModelo) as contexto:
            modelo.json("hola")
        self.assertIn("se cortó", str(contexto.exception))
        self.assertEqual(len(cliente.pedidos), 1)
        self.assertEqual(modelo.costo.llamadas, 1)

    def test_json_dentro_de_bloque_de_codigo_se_lee(self):
        modelo = modelo_con(ClienteFalso(respuesta('```json\n{"ok": true}\n```')))
        self.assertEqual(modelo.json("hola"), {"ok": True})

    def test_el_costo_de_openrouter_se_acumula(self):
        modelo = modelo_con(ClienteFalso(respuesta('{"ok": true}', costo=0.05)))
        modelo.json("hola")
        self.assertAlmostEqual(modelo.costo.usd, 0.05)


@mock.patch("previa.modelo.time.sleep")
class TestReintentosDeRed(unittest.TestCase):
    def test_llave_saldo_permiso_o_modelo_malos_fallan_de_una_como_configuracion(self, dormir):
        for estado in (401, 402, 403, 404):
            cliente = ClienteFalso(error_del_proveedor(estado))
            with self.assertRaises(ErrorConfiguracionModelo) as contexto:
                modelo_con(cliente).json("hola")
            self.assertEqual(len(cliente.pedidos), 1, estado)  # repetirla daría lo mismo
            self.assertIn(".env", str(contexto.exception))
        dormir.assert_not_called()

    def test_una_peticion_mal_armada_tampoco_se_repite_pero_no_es_del_env(self, dormir):
        cliente = ClienteFalso(error_del_proveedor(400))
        with self.assertRaises(ErrorRespuestaModelo) as contexto:
            modelo_con(cliente).json("hola")
        self.assertNotIsInstance(contexto.exception, ErrorConfiguracionModelo)
        self.assertEqual(len(cliente.pedidos), 1)
        dormir.assert_not_called()

    def test_una_caida_del_proveedor_o_el_limite_de_tasa_se_reintentan(self, dormir):
        for error in (error_del_proveedor(503), error_del_proveedor(429, RateLimitError)):
            cliente = ClienteFalso(error, respuesta('{"ok": true}'))
            self.assertEqual(modelo_con(cliente).json("hola"), {"ok": True})
            self.assertEqual(len(cliente.pedidos), 2)
        self.assertEqual(dormir.call_count, 2)


class TestCosto(unittest.TestCase):
    def test_se_acumula_llamada_a_llamada(self):
        costo = Costo()
        costo.sumar(tokens_entrada=100, tokens_salida=50, usd=0.0020)
        costo.sumar(tokens_entrada=10, tokens_salida=5, usd=0.0001)
        self.assertEqual(costo.llamadas, 2)
        self.assertEqual(costo.tokens_entrada, 110)
        self.assertEqual(costo.tokens_salida, 55)
        self.assertAlmostEqual(costo.usd, 0.0021)

    def test_suma_bien_cuando_varios_hilos_escriben_a_la_vez(self):
        costo = Costo()

        def sumar_muchas_veces():
            for _ in range(2000):
                costo.sumar(tokens_entrada=1, tokens_salida=2, usd=0.001)

        hilos = [threading.Thread(target=sumar_muchas_veces) for _ in range(8)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join()
        self.assertEqual(costo.llamadas, 16000)
        self.assertEqual(costo.tokens_entrada, 16000)
        self.assertEqual(costo.tokens_salida, 32000)
        self.assertAlmostEqual(costo.usd, 16.0)

    def test_usd_none_no_rompe_el_conteo(self):
        costo = Costo()
        costo.sumar(tokens_entrada=100, tokens_salida=50, usd=None)
        self.assertEqual(costo.llamadas, 1)
        self.assertEqual(costo.usd, 0.0)

    def test_str_muestra_llamadas_tokens_y_costo(self):
        costo = Costo()
        costo.sumar(tokens_entrada=100, tokens_salida=50, usd=0.01)
        texto = str(costo)
        self.assertIn("1 llamadas", texto)
        self.assertIn("150 tokens", texto)
        self.assertIn("US$0.0100", texto)


if __name__ == "__main__":
    unittest.main()
