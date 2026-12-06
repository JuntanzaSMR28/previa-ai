"""Pruebas del medidor de corridas reales. Sin red: el proveedor es falso y contesta según el prompt."""

import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import httpx
from openai import APIStatusError, OpenAI

import medir_corrida
from medir_corrida import (
    Registro,
    buscar_caso,
    instrumentar,
    medir,
    medir_arranque,
    peticion_de_simulacion,
    problemas_de_la_corrida,
    texto_del_resumen,
)
from previa.modelo import Modelo
from previa.puente import ErrorPuente
from previa.sintesis import ErrorSintesis
from test_estratega import propuesta_json, zona
from test_modelo import respuesta
from test_personas import grupo_variado
from test_simulacion import SINTESIS_DE_PRUEBA, lectura, reaccion_json

CASO = {
    "id": "real-ig-prueba",
    "pieza": "Bienvenid@s a este canal de difusión. ¿Dónde estoy? Únete y entérate.",
    "canal": "instagram",
    "visual": "La publica el perfil oficial de la marca.",
    "marca": "Frisby",
    "relacion_marca": "le tienen cariño desde la infancia",
}

GRUPO = grupo_variado(6)
NOMBRES = [p["nombre"] for p in GRUPO["personas"]]
# La primera respuesta del estratega viene rota y la segunda dentro de un bloque de código: así se ve
# que lo crudo es lo que mandó el proveedor y no el JSON ya leído.
ESTRATEGA_ROTO = "Aquí va mi propuesta: {"
ESTRATEGA_EN_BLOQUE = "```json\n" + json.dumps(propuesta_json(), ensure_ascii=False) + "\n```"
COSTO = {"estratega": 0.015, "grupo": 0.11, "prelectura": 0.01, "persona": 0.02, "sintesis": 0.03}


def error_402():
    pedido = httpx.Request("POST", "http://localhost/chat/completions")
    return APIStatusError("Error code: 402 - créditos insuficientes", response=httpx.Response(402, request=pedido), body=None)


class ClienteDelProveedor:
    """Imita `chat.completions.create` y contesta según qué prompt le llegó, desde varios hilos a la vez.

    `estratega` son las respuestas del estratega en orden (texto, o texto y finish_reason); la
    última se repite. `personas` cambia la respuesta de alguien: un texto o un error para lanzar.
    """

    def __init__(self, estratega=(ESTRATEGA_ROTO, ESTRATEGA_EN_BLOQUE), personas=None, sintesis=None):
        self._estratega = [e if isinstance(e, tuple) else (e, "stop") for e in estratega]
        self._personas = personas or {}
        self._sintesis = sintesis or json.dumps(SINTESIS_DE_PRUEBA, ensure_ascii=False)
        self._cerrojo = threading.Lock()
        self.mensajes = []
        self.chat = mock.Mock()
        self.chat.completions.create = self._create

    def _create(self, **pedido):
        mensaje = pedido["messages"][0]["content"]
        with self._cerrojo:
            self.mensajes.append(mensaje)
        if "estratega de planeación de medios" in mensaje:
            with self._cerrojo:
                texto, final = self._estratega.pop(0) if len(self._estratega) > 1 else self._estratega[0]
            return respuesta(texto, finish_reason=final, costo=COSTO["estratega"])
        if "quien arma el público" in mensaje:
            return respuesta(json.dumps(GRUPO, ensure_ascii=False), costo=COSTO["grupo"])
        if "Vas a leer una pieza de marketing ANTES" in mensaje:
            return respuesta(json.dumps(lectura(referencias=[]), ensure_ascii=False), costo=COSTO["prelectura"])
        if "colega de marketing con buen ojo" in mensaje:
            return respuesta(self._sintesis, costo=COSTO["sintesis"])
        for nombre in NOMBRES:
            if mensaje.startswith(f"Eres {nombre}."):
                propia = self._personas.get(nombre)
                if isinstance(propia, Exception):
                    raise propia
                return respuesta(propia or json.dumps(reaccion_json(), ensure_ascii=False), costo=COSTO["persona"])
        raise AssertionError(f"Prompt que el cliente falso no conoce: {mensaje[:80]}")


def modelo_con(cliente):
    modelo = Modelo(api_key="x", base_url="http://localhost", modelo_principal="principal", modelo_personas="personas")
    modelo.cliente = cliente
    return modelo


class PruebaConCarpetas(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)
        self.carpetas = {
            "carpetas_de_grupos": (self.raiz / "grupos", self.raiz / "fijos"),
            "carpeta_simulaciones": self.raiz / "simulaciones",
        }
        # Los reintentos de red del motor esperan 2 y 4 s: aquí no hace falta esperar.
        dormir = mock.patch("previa.modelo.time.sleep")
        dormir.start()
        self.addCleanup(dormir.stop)

    def medir(self, cliente=None, **opciones):
        cliente = cliente or ClienteDelProveedor()
        return medir(CASO, modelo_con(cliente), **self.carpetas, **opciones), cliente


class TestMedir(PruebaConCarpetas):
    def test_mide_cada_fase_y_cada_persona(self):
        medicion, _ = self.medir()
        self.assertEqual(problemas_de_la_corrida(medicion), [])
        self.assertEqual(list(medicion["fases"]), ["estratega", "grupo", "prelectura", "persona", "sintesis"])
        self.assertEqual(sorted(medicion["personas"]), sorted(NOMBRES))
        for persona in medicion["personas"].values():
            self.assertEqual((persona["intentos"], persona["fallo"], persona["reintentos_de_red"]), (1, None, 0))
            self.assertGreaterEqual(persona["llegada"], persona["segundos"])
        self.assertEqual(medicion["fases"]["persona"]["llamadas"], 6)
        # En orden: el estratega antes que el grupo, y la síntesis después de la última persona.
        fases = medicion["fases"]
        self.assertLessEqual(fases["estratega"]["fin"], fases["grupo"]["inicio"])
        self.assertLessEqual(fases["persona"]["fin"], fases["sintesis"]["inicio"])
        self.assertEqual(list(medicion["tramos"]), ["estratega", "simulacion"])
        self.assertIn("Armando el grupo...", [a["texto"] for a in medicion["avisos"]])

    def test_guarda_lo_que_devolvio_el_estratega_tal_cual(self):
        medicion, _ = self.medir()
        crudo = medicion["estratega_crudo"]
        self.assertEqual([c["texto"] for c in crudo], [ESTRATEGA_ROTO, ESTRATEGA_EN_BLOQUE])
        self.assertEqual([c["json_roto_antes"] for c in crudo], [False, True])
        self.assertEqual([c["aceptada"] for c in crudo], [False, True])
        self.assertEqual([c["usd"] for c in crudo], [COSTO["estratega"]] * 2)
        self.assertIn(ESTRATEGA_EN_BLOQUE, texto_del_resumen(medicion))

    def test_una_correccion_del_estratega_dice_que_se_objeto(self):
        suma_mal = json.dumps(propuesta_json(zonas=[zona(personas=2), zona(zona="Robledo", personas=3)]))
        medicion, _ = self.medir(ClienteDelProveedor(estratega=(suma_mal, json.dumps(propuesta_json()))))
        primera, segunda = medicion["estratega_crudo"]
        self.assertIsNone(primera["correcciones_pedidas"])
        self.assertIn("deben sumar 6", segunda["correcciones_pedidas"])
        self.assertFalse(segunda["json_roto_antes"])
        self.assertEqual([primera["aceptada"], segunda["aceptada"]], [False, True])

    def test_el_costo_por_llamada_cuadra_con_el_que_cuenta_el_motor(self):
        medicion, _ = self.medir()
        fases, motor = medicion["fases"], medicion["costo_del_motor"]
        self.assertAlmostEqual(sum(ll["usd"] for ll in medicion["llamadas"]), motor["total"]["usd"])
        self.assertEqual(motor["total"]["llamadas"], len(medicion["llamadas"]))
        self.assertAlmostEqual(fases["estratega"]["usd"], motor["estratega"]["usd"])
        self.assertAlmostEqual(fases["grupo"]["usd"], motor["grupo"]["usd"])
        simulacion = fases["prelectura"]["usd"] + fases["persona"]["usd"] + fases["sintesis"]["usd"]
        self.assertAlmostEqual(simulacion, motor["simulacion"]["usd"])

    def test_hace_lo_mismo_que_la_web(self):
        medicion, cliente = self.medir()
        al_estratega = next(m for m in cliente.mensajes if "estratega de planeación de medios" in m)
        self.assertIn(CASO["visual"], al_estratega)
        self.assertIn("PISTA DE MARCA: Frisby", al_estratega)
        # El grupo se arma con el público que propuso el estratega, y la relación con la marca no
        # viaja: en la web no hay dónde escribirla.
        al_grupo = next(m for m in cliente.mensajes if "quien arma el público" in m)
        self.assertIn(propuesta_json()["publico"], al_grupo)
        self.assertNotIn(CASO["relacion_marca"], " ".join(cliente.mensajes))
        self.assertTrue(medicion["respuestas"]["simulacion"]["grupo"]["nombre"].startswith("web-"))

    def test_si_el_estratega_no_sale_no_simula_y_lo_dice(self):
        mala = json.dumps(propuesta_json(zonas=[]))
        medicion, cliente = self.medir(ClienteDelProveedor(estratega=(mala,)))
        self.assertIsNone(medicion["respuestas"]["simulacion"])
        self.assertEqual(list(medicion["tramos"]), ["estratega"])
        self.assertFalse(any("quien arma el público" in m for m in cliente.mensajes))
        self.assertFalse(any(c["aceptada"] for c in medicion["estratega_crudo"]))
        self.assertIn("falló estratega (modelo)", texto_del_resumen(medicion))

    def test_una_respuesta_cortada_por_el_tope_se_paga_y_su_texto_queda(self):
        cortada = ('{"ciudad": "Medellín", "publico": "Mamás de', "length")
        medicion, _ = self.medir(ClienteDelProveedor(estratega=(cortada,)))
        (crudo,) = medicion["estratega_crudo"]
        self.assertEqual((crudo["texto"], crudo["finish_reason"], crudo["usd"]), (cortada[0], "length", COSTO["estratega"]))
        self.assertIn("se cortó", crudo["error"])
        self.assertAlmostEqual(medicion["llamadas"][0]["usd"], medicion["costo_del_motor"]["total"]["usd"])

    def test_personas_caidas_por_saldo_hacen_la_corrida_incompleta(self):
        # Ya pasó en la Tarea 12: OpenRouter devolvió 402 a mitad, con las llamadas simultáneas.
        caidas = {NOMBRES[0]: error_402(), NOMBRES[3]: error_402()}
        medicion, _ = self.medir(ClienteDelProveedor(personas=caidas))
        self.assertTrue(medicion["respuestas"]["simulacion"]["ok"])  # el puente la entrega igual
        self.assertIn("402", medicion["personas"][NOMBRES[0]]["fallo"])
        self.assertIsNone(medicion["personas"][NOMBRES[1]]["fallo"])
        self.assertEqual(medicion["fases"]["persona"]["fallidas"], 2)
        problemas = problemas_de_la_corrida(medicion)
        self.assertTrue(any(p.startswith(f"{NOMBRES[0]} quedó sin reacción") for p in problemas), problemas)
        resumen = texto_del_resumen(medicion)
        self.assertIn("CORRIDA INCOMPLETA", resumen)
        self.assertIn("SIN REACCIÓN", resumen)

    def test_sin_sintesis_la_corrida_es_incompleta(self):
        with mock.patch("previa.puente.agregar_sintesis", side_effect=ErrorSintesis("no salió")):
            medicion, _ = self.medir()
        self.assertIn("sin síntesis: no salió", problemas_de_la_corrida(medicion))

    def test_si_el_motor_revienta_a_mitad_la_medicion_se_guarda_con_lo_gastado(self):
        # Algo que el puente no espera, después de pagar a las seis personas.
        with mock.patch("previa.puente.agregar_sintesis", side_effect=RuntimeError("se cayó el disco")):
            medicion, _ = self.medir()
        simulacion = medicion["respuestas"]["simulacion"]
        self.assertEqual((simulacion["ok"], simulacion["codigo"]), (False, "interno"))
        self.assertIn("se cayó el disco", simulacion["error"])
        self.assertEqual(medicion["fases"]["persona"]["llamadas"], 6)  # lo gastado queda medido
        self.assertGreater(medicion["costo_del_motor"]["total"]["usd"], 0)

    def test_un_corte_guarda_lo_medido_hasta_ahi_y_deja_seguir_el_corte(self):
        parciales = []
        with mock.patch("previa.puente.agregar_sintesis", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.medir(al_cortarse=parciales.append)
        (parcial,) = parciales
        self.assertEqual(parcial["interrumpida"], "KeyboardInterrupt")
        self.assertEqual(parcial["fases"]["persona"]["llamadas"], 6)
        self.assertTrue(parcial["estratega_crudo"][-1]["aceptada"])
        self.assertNotIn("segundos", parcial["tramos"]["simulacion"])
        self.assertIn("se cortó a mitad (KeyboardInterrupt)", problemas_de_la_corrida(parcial))

    def test_cada_llamada_queda_en_el_diario_apenas_termina(self):
        diario = self.raiz / "medicion.jsonl"
        registro = Registro(diario=diario)
        medicion, _ = self.medir(registro=registro)
        registro.cerrar()
        lineas = [json.loads(linea) for linea in diario.read_text(encoding="utf-8").splitlines()]
        por_tipo = {tipo: [l for l in lineas if l["tipo"] == tipo] for tipo in ("llamada", "aviso", "respuesta")}
        self.assertEqual(len(por_tipo["llamada"]), len(medicion["llamadas"]))
        self.assertEqual(len(por_tipo["aviso"]), len(medicion["avisos"]))
        self.assertEqual([r["de"] for r in por_tipo["respuesta"]], ["estratega", "simulacion"])
        self.assertEqual(por_tipo["llamada"][0]["texto_crudo"], ESTRATEGA_ROTO)

    def test_avisa_si_la_web_habria_cortado_un_tramo(self):
        medicion, _ = self.medir()
        self.assertNotIn("OJO", texto_del_resumen(medicion))
        medicion["tramos"]["simulacion"]["segundos"] = 299.5
        medicion["arranque"] = [0.9, None]
        self.assertIn("OJO: en la web este tramo se habría cortado (límite de 300 s)", texto_del_resumen(medicion))

    def test_sin_costo_informado_lo_dice_en_vez_de_sumar_corto(self):
        medicion, _ = self.medir()
        medicion["llamadas"][0]["usd"] = None
        self.assertIn("1 llamada(s) sin costo informado: el costo total queda corto", problemas_de_la_corrida(medicion))

    def test_la_medicion_se_guarda_como_json_y_se_resume(self):
        medicion, _ = self.medir()
        self.assertEqual(json.loads(json.dumps(medicion, ensure_ascii=False))["caso"], CASO["id"])
        resumen = texto_del_resumen(medicion)
        for texto in ("estratega:", "simulacion:", "persona:", "Costo total", "Grupo: web-"):
            self.assertIn(texto, resumen)
        self.assertNotIn("CORRIDA INCOMPLETA", resumen)


class TestReintentosDeRed(unittest.TestCase):
    """Con el SDK de verdad y un transporte falso: cada pedido HTTP queda anotado, con su estado."""

    def test_un_429_que_el_sdk_reintenta_queda_anotado(self):
        estados = iter([429, 200])

        def contestar(pedido):
            estado = next(estados)
            if estado == 429:
                return httpx.Response(429, headers={"retry-after-ms": "1"}, json={"error": {"message": "despacio"}})
            cuerpo = {
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "principal",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": '{"ok": true}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5, "cost": 0.004},
            }
            return httpx.Response(200, json=cuerpo)

        modelo = Modelo(api_key="x", base_url="http://proveedor/v1", modelo_principal="principal", modelo_personas="p")
        modelo.cliente = OpenAI(
            api_key="x", base_url="http://proveedor/v1", http_client=httpx.Client(transport=httpx.MockTransport(contestar))
        )
        registro = Registro()
        instrumentar(modelo, registro)
        self.assertEqual(modelo.json("hola", rol="principal"), {"ok": True})
        (llamada,) = registro.llamadas
        self.assertEqual([p["estado"] for p in llamada["http"]], [429, 200])
        self.assertEqual([p["reintento_del_sdk"] for p in llamada["http"]], [0, 1])
        self.assertEqual((llamada["usd"], llamada["fase"]), (0.004, "otra"))


class TestMain(PruebaConCarpetas):
    def correr(self, cliente=None, argv=()):
        salida = self.raiz / "mediciones"
        with mock.patch.object(medir_corrida, "_modelo_desde_env", return_value=modelo_con(cliente or ClienteDelProveedor())), \
                mock.patch.object(medir_corrida, "medir_arranque", return_value=[0.8]), \
                redirect_stdout(io.StringIO()) as texto, redirect_stderr(io.StringIO()) as avisos:
            codigo = medir_corrida.main(["--caso", "frisby", "--salida", str(salida), *argv], **self.carpetas)
        return codigo, texto.getvalue(), avisos.getvalue(), salida

    def test_una_corrida_completa_sale_con_0_y_deja_la_medicion_y_el_diario(self):
        codigo, texto, avisos, salida = self.correr()
        self.assertEqual(codigo, 0)
        self.assertIn("Llama al modelo real", avisos.splitlines()[0])
        (archivo,) = salida.glob("*.json")
        (diario,) = salida.glob("*.jsonl")
        self.assertEqual(json.loads(archivo.read_text(encoding="utf-8"))["arranque"], [0.8])
        self.assertTrue(diario.read_text(encoding="utf-8"))
        self.assertIn("Respuesta cruda del estratega", texto)

    def test_una_corrida_incompleta_sale_con_1(self):
        codigo, texto, _, _ = self.correr(ClienteDelProveedor(personas={NOMBRES[2]: error_402()}))
        self.assertEqual(codigo, 1)
        self.assertIn("CORRIDA INCOMPLETA", texto)

    def test_un_corte_sale_con_130_y_deja_la_medicion_parcial(self):
        with mock.patch("previa.puente.agregar_sintesis", side_effect=KeyboardInterrupt):
            codigo, _, avisos, salida = self.correr()
        self.assertEqual(codigo, 130)
        self.assertIn("La corrida se cortó", avisos)
        (archivo,) = salida.glob("*.json")
        self.assertEqual(json.loads(archivo.read_text(encoding="utf-8"))["interrumpida"], "KeyboardInterrupt")

    def test_sin_llave_lo_explica_y_no_llama_a_nadie(self):
        falla = ErrorPuente("Falta API_KEY en el .env (mira .env.example).", "configuracion")
        with mock.patch.object(medir_corrida, "_modelo_desde_env", side_effect=falla), mock.patch.object(
            medir_corrida, "medir"
        ) as medir_falso, redirect_stderr(io.StringIO()) as errores:
            self.assertEqual(medir_corrida.main(["--caso", "frisby", "--salida", str(self.raiz / "m")]), 2)
        medir_falso.assert_not_called()
        self.assertIn("Falta API_KEY", errores.getvalue())


class TestPiezas(unittest.TestCase):
    def test_sin_pista_la_marca_es_la_que_leyo_el_estratega(self):
        pedido = {"pieza": "Hola", "canal": "whatsapp"}
        self.assertEqual(peticion_de_simulacion(pedido, propuesta_json(marca="Brasa"))["marca"], "Brasa")
        self.assertNotIn("marca", peticion_de_simulacion(pedido, propuesta_json(marca=None)))
        self.assertNotIn("visual", peticion_de_simulacion(pedido, propuesta_json()))
        con_pista = peticion_de_simulacion({**pedido, "marca": "Frisby"}, propuesta_json(marca="Otra"))
        self.assertEqual(con_pista["marca"], "Frisby")

    def test_el_caso_se_busca_por_id_o_por_un_pedazo_sin_dudas(self):
        casos = [{"id": "real-ig-frisby-canal"}, {"id": "real-ig-rappi"}]
        self.assertEqual(buscar_caso("frisby", casos)["id"], "real-ig-frisby-canal")
        self.assertEqual(buscar_caso("real-ig-rappi", casos)["id"], "real-ig-rappi")
        for clave in ("real-ig", "avianca"):
            with self.assertRaises(SystemExit):
                buscar_caso(clave, casos)

    def test_los_casos_del_banco_se_encuentran(self):
        casos = json.loads(medir_corrida.CASOS.read_text(encoding="utf-8"))["casos"]
        for clave in ("frisby", "rappi", "avianca"):
            self.assertIn(clave, buscar_caso(clave, casos)["id"])

    def test_el_arranque_del_puente_se_mide_sin_gastar(self):
        (segundos,) = medir_arranque(veces=1)
        self.assertGreater(segundos, 0)
        self.assertLess(segundos, 30)


if __name__ == "__main__":
    unittest.main()
