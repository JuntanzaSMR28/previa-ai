"""Pruebas del puente con la web. Sin red: usan modelos falsos y carpetas temporales."""

import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from previa.almacen import RAIZ
from previa.estratega import Propuesta, validar_propuesta
from previa.modelo import Costo, ErrorConfiguracionModelo, ErrorRespuestaModelo, ModeloFalso
from previa.personas import Grupo, cargar_capas, guardar_grupo, parejas_repetidas, validar_grupo
from previa.puente import atender, etiquetas, main, responder, responder_estratega
from previa.simulacion import (
    COMO_SE_DICE,
    PREGUNTAS_DE_LECTURA,
    Consecuencia,
    Simulacion,
    validar_prelectura,
    validar_reaccion,
)
from previa.sintesis import detectar_jerga
from test_estratega import propuesta_json, zona
from test_personas import grupo_variado
from test_simulacion import SINTESIS_DE_PRUEBA, ModeloPorPersona, grupo_de_prueba, por_persona, reaccion_json


class PruebaConCarpetas(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        raiz = Path(temporal.name)
        self.grupos, self.fijos, self.simulaciones = raiz / "grupos", raiz / "fijos", raiz / "simulaciones"
        self.grupo = grupo_de_prueba(6)
        guardar_grupo(self.grupo, self.grupos)

    def responder(self, peticion, modelo=None):
        avisos = []
        modelo = modelo or ModeloPorPersona(por_persona(self.grupo))
        respuesta = responder(
            peticion,
            modelo,
            avisar=avisos.append,
            carpetas_de_grupos=(self.grupos, self.fijos),
            carpeta_simulaciones=self.simulaciones,
        )
        return respuesta, modelo, avisos


PETICION = {"pieza": "Combo 2x1 hoy", "canal": "whatsapp", "grupo": "g"}


class TestResponder(PruebaConCarpetas):
    def test_con_un_grupo_guardado_devuelve_la_simulacion_el_grupo_y_las_etiquetas(self):
        respuesta, _, avisos = self.responder(PETICION)
        self.assertTrue(respuesta["ok"])
        self.assertEqual(len(respuesta["simulacion"]["reacciones"]), 6)
        self.assertEqual(respuesta["simulacion"]["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])
        self.assertEqual([p["nombre"] for p in respuesta["grupo"]["personas"]], [p.nombre for p in self.grupo.personas])
        self.assertIsNone(respuesta["sin_sintesis"])
        self.assertIsNone(respuesta["costo_grupo"])  # el grupo ya estaba armado: no costó nada ahora
        self.assertEqual(respuesta["etiquetas"], etiquetas())
        self.assertIn("Leyendo la pieza...", avisos)

    def test_la_corrida_se_guarda_y_el_id_es_el_del_archivo(self):
        respuesta, _, _ = self.responder(PETICION)
        guardada = self.simulaciones / f"{respuesta['simulacion']['id']}.json"
        self.assertTrue(guardada.exists())
        self.assertEqual(json.loads(guardada.read_text(encoding="utf-8"))["id"], respuesta["simulacion"]["id"])

    def test_la_respuesta_se_puede_pasar_a_json(self):
        respuesta, _, _ = self.responder({**PETICION, "visual": "Foto del combo"})
        self.assertEqual(json.loads(json.dumps(respuesta, ensure_ascii=False)), respuesta)
        self.assertEqual(respuesta["simulacion"]["pieza"]["visual"], "Foto del combo")

    def test_busca_el_grupo_tambien_en_los_grupos_fijos(self):
        fijo = grupo_de_prueba(6)
        fijo.nombre = "fijo"
        guardar_grupo(fijo, self.fijos)
        respuesta, _, _ = self.responder({**PETICION, "grupo": "fijo"}, ModeloPorPersona(por_persona(fijo)))
        self.assertTrue(respuesta["ok"])
        self.assertEqual(respuesta["grupo"]["nombre"], "fijo")

    def test_con_un_publico_arma_el_grupo_lo_guarda_y_simula(self):
        datos = grupo_variado(6)
        respuestas = {p["nombre"]: reaccion_json() for p in datos["personas"]}
        modelo = ModeloPorPersona(respuestas)
        generador = ModeloFalso([datos])
        # La generación del grupo va por un modelo y lo demás por el otro, como lo haría el real.
        modelo_mixto = _Mixto(generador, modelo)
        respuesta, _, avisos = self.responder(
            {"pieza": "Combo 2x1 hoy", "canal": "whatsapp", "publico": "mamás de Medellín", "marca": "Frisby"},
            modelo_mixto,
        )
        self.assertTrue(respuesta["ok"], respuesta)
        nombre = respuesta["grupo"]["nombre"]
        self.assertTrue(nombre.startswith("web-"))
        self.assertTrue((self.grupos / f"{nombre}.json").exists())
        self.assertEqual(respuesta["grupo"]["personas"][0]["barrio"], "Belén")
        self.assertEqual(generador.llamadas[0]["variables"]["marca"], "Frisby")
        self.assertIn("Armando el grupo...", avisos)
        # Armar el grupo es una llamada aparte, que el costo de la simulación no incluye.
        self.assertEqual(respuesta["costo_grupo"]["llamadas"], 1)
        self.assertEqual(respuesta["simulacion"]["costo"]["llamadas"], modelo_mixto.costo.llamadas - 1)

    def test_si_el_proveedor_rechaza_la_llave_es_de_configuracion(self):
        modelo = ModeloPorPersona(por_persona(self.grupo))
        with mock.patch.object(modelo, "json", side_effect=ErrorConfiguracionModelo("401: revisa API_KEY")):
            respuesta, _, _ = self.responder(PETICION, modelo)
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "configuracion"))

    def test_si_la_sintesis_falla_la_corrida_igual_se_entrega_y_se_guarda(self):
        modelo = ModeloPorPersona(por_persona(self.grupo), sintesis=ErrorRespuestaModelo("La respuesta se cortó"))
        respuesta, _, _ = self.responder(PETICION, modelo)
        self.assertTrue(respuesta["ok"])
        self.assertIn("se cortó", respuesta["sin_sintesis"])
        self.assertIsNone(respuesta["simulacion"]["sintesis"])
        self.assertEqual(len(list(self.simulaciones.glob("*.json"))), 1)

    def test_si_una_persona_falla_las_demas_se_entregan_con_la_falla_aparte(self):
        respuestas = por_persona(self.grupo)
        respuestas["Persona3"] = [reaccion_json(consecuencia="feliz")] * 2
        respuesta, _, _ = self.responder(PETICION, ModeloPorPersona(respuestas))
        self.assertTrue(respuesta["ok"])
        self.assertEqual(len(respuesta["simulacion"]["reacciones"]), 5)
        self.assertIn("Persona3", respuesta["simulacion"]["fallas"])


class TestErrores(PruebaConCarpetas):
    def assertFallaSinGastar(self, peticion, *, en=""):
        respuesta, modelo, _ = self.responder(peticion)
        self.assertFalse(respuesta["ok"])
        self.assertEqual(respuesta["codigo"], "entrada")
        self.assertIn(en, respuesta["error"])
        self.assertEqual(modelo.llamadas, [])

    def test_lo_que_falla_antes_de_gastar_es_de_entrada_y_no_llama_al_modelo(self):
        self.assertFallaSinGastar([], en="objeto")
        self.assertFallaSinGastar({"canal": "whatsapp", "grupo": "g"}, en="pieza")
        self.assertFallaSinGastar({**PETICION, "pieza": "   "}, en="vacía")
        self.assertFallaSinGastar({**PETICION, "canal": "telegram"}, en="Canal desconocido")
        self.assertFallaSinGastar({**PETICION, "visual": 3}, en="visual")
        self.assertFallaSinGastar({**PETICION, "grupo": "no-existe"}, en="No existe")
        self.assertFallaSinGastar({**PETICION, "grupo": "../fuera"}, en="inválido")

    def test_hay_que_dar_un_grupo_o_un_publico_y_no_los_dos(self):
        self.assertFallaSinGastar({"pieza": "Combo", "canal": "whatsapp"}, en="uno de los dos")
        self.assertFallaSinGastar({**PETICION, "publico": "mamás"}, en="uno de los dos")

    def test_si_la_prelectura_falla_es_del_modelo(self):
        modelo = ModeloPorPersona(por_persona(self.grupo), prelectura=ErrorRespuestaModelo("La respuesta se cortó"))
        respuesta, _, _ = self.responder(PETICION, modelo)
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "modelo"))

    def test_si_el_grupo_nuevo_no_sale_es_del_modelo(self):
        roto = grupo_variado(6)
        del roto["personas"][0]["barrio"]
        respuesta, _, _ = self.responder(
            {"pieza": "Combo", "canal": "whatsapp", "publico": "mamás"}, ModeloFalso([roto, roto])
        )
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "modelo"))
        self.assertIn("barrio", respuesta["error"])


class TestMain(PruebaConCarpetas):
    def correr(self, texto, modelo=None):
        salida, avisos = io.StringIO(), io.StringIO()
        codigo = main(
            io.StringIO(texto),
            salida,
            avisos,
            modelo=modelo or ModeloPorPersona(por_persona(self.grupo)),
            carpetas_de_grupos=(self.grupos, self.fijos),
            carpeta_simulaciones=self.simulaciones,
        )
        return codigo, salida.getvalue(), avisos.getvalue()

    def test_por_stdout_sale_solo_el_json_y_los_avisos_van_aparte(self):
        codigo, salida, avisos = self.correr(json.dumps(PETICION))
        self.assertEqual(codigo, 0)
        self.assertTrue(json.loads(salida)["ok"])
        self.assertIn("Leyendo la pieza...", avisos)
        self.assertNotIn("Leyendo", salida)

    def test_las_tildes_salen_legibles(self):
        _, salida, _ = self.correr(json.dumps({**PETICION, "pieza": "Promoción de días"}, ensure_ascii=False))
        self.assertIn("Promoción de días", salida)

    def test_una_peticion_que_no_es_json_responde_con_json_de_error(self):
        codigo, salida, _ = self.correr("esto no es json")
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida)["codigo"], "entrada")

    def test_bytes_que_no_son_utf8_responden_con_json_de_error(self):
        salida = io.StringIO()
        entrada = io.TextIOWrapper(io.BytesIO(b'{"pieza": "\xff", "canal": "whatsapp"}'), encoding="utf-8")
        codigo = main(entrada, salida, io.StringIO(), modelo=_Roto())
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida.getvalue())["codigo"], "entrada")

    def test_un_json_anidado_sin_fin_responde_con_json_de_error(self):
        codigo, salida, _ = self.correr("[" * 100_000, modelo=_Roto())
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida)["codigo"], "entrada")

    def test_una_falla_inesperada_tambien_responde_con_json(self):
        codigo, salida, avisos = self.correr(json.dumps(PETICION), modelo=_Roto())
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida)["codigo"], "interno")
        self.assertIn("Traceback", avisos)


PETICION_ESTRATEGA = {"accion": "proponer_panel", "pieza": "Combo 2x1 hoy", "canal": "whatsapp"}


class _ModeloQueCobra:
    """Como ModeloFalso, pero cada respuesta cuesta tokens y plata, para ver qué costo devuelve el puente."""

    def __init__(self, respuestas):
        self._falso = ModeloFalso(respuestas)
        self.llamadas = self._falso.llamadas
        self.costo = Costo()

    def json(self, prompt, **kwargs):
        datos = self._falso.json(prompt, **kwargs)
        self.costo.sumar(tokens_entrada=1500, tokens_salida=700, usd=0.0158)
        return datos


class TestEstratega(unittest.TestCase):
    def responder(self, peticion, modelo=None):
        avisos = []
        modelo = modelo or _ModeloQueCobra([propuesta_json()])
        return responder_estratega(peticion, modelo, avisar=avisos.append), modelo, avisos

    def test_devuelve_la_propuesta_y_lo_que_costo(self):
        respuesta, modelo, avisos = self.responder(PETICION_ESTRATEGA)
        self.assertEqual(set(respuesta), {"ok", "propuesta", "costo"})
        self.assertTrue(respuesta["ok"])
        self.assertEqual(respuesta["propuesta"], propuesta_json())
        self.assertEqual(
            respuesta["costo"], {"llamadas": 1, "tokens_entrada": 1500, "tokens_salida": 700, "usd": 0.0158}
        )
        self.assertEqual(json.loads(json.dumps(respuesta, ensure_ascii=False)), respuesta)
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")
        self.assertIn("Leyendo el copy para proponer el panel...", avisos)

    def test_el_costo_es_solo_el_de_esta_propuesta(self):
        modelo = _ModeloQueCobra([propuesta_json(ciudad=""), propuesta_json()])
        modelo.costo.sumar(tokens_entrada=50000, tokens_salida=9000, usd=0.19)  # lo que ya traía gastado
        respuesta, _, _ = self.responder(PETICION_ESTRATEGA, modelo)
        self.assertEqual(
            respuesta["costo"], {"llamadas": 2, "tokens_entrada": 3000, "tokens_salida": 1400, "usd": 0.0316}
        )

    def test_las_pistas_y_la_imagen_llegan_al_estratega(self):
        peticion = {**PETICION_ESTRATEGA, "visual": "Foto del combo", "marca": " Brasa Aburrá ", "ciudad": "Medellín"}
        respuesta, modelo, _ = self.responder(peticion, _ModeloQueCobra([propuesta_json(marca="Brasa Aburrá")]))
        self.assertTrue(respuesta["ok"], respuesta)
        self.assertEqual(len(modelo.llamadas), 1)
        variables = modelo.llamadas[0]["variables"]
        self.assertIn("Foto del combo", variables["visual"])
        self.assertEqual(variables["marca"], "Brasa Aburrá")
        self.assertEqual(variables["ciudad"], "Medellín")
        self.assertEqual(variables["canal"], "WhatsApp")

    def test_pistas_vacias_cuentas_como_que_no_vinieron(self):
        _, modelo, _ = self.responder({**PETICION_ESTRATEGA, "marca": "  ", "ciudad": ""})
        self.assertIn("no la dieron", modelo.llamadas[0]["variables"]["marca"])
        self.assertIn("no la dieron", modelo.llamadas[0]["variables"]["ciudad"])

    def test_pasa_formato_y_enfoque_nse_en_puente(self):
        respuesta, modelo, _ = self.responder({
            **PETICION_ESTRATEGA,
            "canal": "instagram",
            "formato": "reels_ad",
            "es_pauta": True,
            "enfoque_nse": "estrato 3 y 4",
        })
        self.assertTrue(respuesta["ok"])
        variables = modelo.llamadas[0]["variables"]
        self.assertIn("Reels Ad", variables["formato"])
        self.assertIn("estrato 3 y 4", variables["enfoque_nse"])

    def test_lo_que_falla_antes_de_gastar_es_de_entrada_y_no_llama_al_modelo(self):
        for peticion, en in (
            ([], "objeto"),
            ({"accion": "proponer_panel", "canal": "whatsapp"}, "pieza"),
            ({**PETICION_ESTRATEGA, "pieza": "   "}, "vacía"),
            ({**PETICION_ESTRATEGA, "canal": "telegram"}, "Canal desconocido"),
            ({**PETICION_ESTRATEGA, "visual": 3}, "visual"),
            ({**PETICION_ESTRATEGA, "marca": ["Frisby"]}, "marca"),
            ({**PETICION_ESTRATEGA, "ciudad": 5}, "ciudad"),
        ):
            respuesta, modelo, avisos = self.responder(peticion)
            self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "entrada"), peticion)
            self.assertIn(en, respuesta["error"])
            self.assertEqual(modelo.llamadas, [], peticion)
            self.assertEqual(avisos, [], peticion)

    def test_sin_env_es_de_configuracion(self):
        # Sin .env ni variables: ni el .env de quien corre las pruebas puede colarse y gastar.
        with mock.patch("previa.puente.load_dotenv"), mock.patch.dict(os.environ, {}, clear=True):
            respuesta = responder_estratega(PETICION_ESTRATEGA)
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "configuracion"))
        self.assertIn(".env", respuesta["error"])

    def test_una_variable_vacia_es_como_si_faltara(self):
        # .env.example trae las variables vacías: copiarlo sin pegar la llave no es una falla interna.
        lleno = {"API_KEY": "x", "PROVEEDOR_URL": "http://localhost", "MODEL_PRINCIPAL": "p", "MODEL_PERSONAS": "q"}
        for vacia in lleno:
            with mock.patch("previa.puente.load_dotenv"), mock.patch.dict(os.environ, {**lleno, vacia: "  "}, clear=True):
                respuesta = atender(PETICION_ESTRATEGA)
            self.assertEqual((respuesta["codigo"], respuesta["error"]), ("configuracion", f"Falta {vacia} en el .env (mira .env.example)."))

    def test_si_el_proveedor_rechaza_la_llave_es_de_configuracion_y_no_del_modelo(self):
        modelo = _ModeloQueCobra([])
        with mock.patch.object(modelo, "json", side_effect=ErrorConfiguracionModelo("401: revisa API_KEY")):
            respuesta, _, _ = self.responder(PETICION_ESTRATEGA, modelo)
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "configuracion"))

    def test_la_entrada_se_revisa_antes_que_el_env(self):
        with mock.patch("previa.puente.load_dotenv"), mock.patch.dict(os.environ, {}, clear=True):
            respuesta = responder_estratega({**PETICION_ESTRATEGA, "canal": "telegram"})
        self.assertEqual(respuesta["codigo"], "entrada")

    def test_si_la_propuesta_no_sale_es_del_modelo(self):
        mala = propuesta_json(zonas=[zona(personas=2)])
        respuesta, modelo, _ = self.responder(PETICION_ESTRATEGA, _ModeloQueCobra([mala, mala]))
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "modelo"))
        self.assertIn("deben sumar 6", respuesta["error"])
        self.assertEqual(len(modelo.llamadas), 2)

    def test_una_respuesta_sin_la_clave_marca_se_corrige_y_no_es_una_falla_interna(self):
        sin_marca = propuesta_json()
        del sin_marca["marca"]
        respuesta, modelo, _ = self.responder(PETICION_ESTRATEGA, _ModeloQueCobra([sin_marca, propuesta_json()]))
        self.assertTrue(respuesta["ok"], respuesta)
        self.assertEqual(respuesta["costo"]["llamadas"], 2)
        self.assertIn("falta marca", modelo.llamadas[1]["variables"]["correcciones"])

    def test_si_ignora_la_ciudad_de_la_agencia_dos_veces_es_del_modelo(self):
        mala = propuesta_json(ciudad="Bogotá")
        respuesta, _, _ = self.responder({**PETICION_ESTRATEGA, "ciudad": "Medellín"}, _ModeloQueCobra([mala, mala]))
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "modelo"))
        self.assertIn('la que dio la agencia ("Medellín")', respuesta["error"])

    def test_si_el_modelo_no_devuelve_json_es_del_modelo(self):
        respuesta, _, _ = self.responder(PETICION_ESTRATEGA, _ModeloQueCobra(["no es json", "tampoco"]))
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "modelo"))


class TestAcciones(PruebaConCarpetas):
    def atender(self, peticion, modelo):
        return atender(
            peticion,
            modelo,
            carpetas_de_grupos=(self.grupos, self.fijos),
            carpeta_simulaciones=self.simulaciones,
        )

    def test_sin_accion_o_con_simular_se_simula_como_siempre(self):
        for peticion in (PETICION, {**PETICION, "accion": "simular"}, {**PETICION, "accion": None}):
            respuesta = self.atender(peticion, ModeloPorPersona(por_persona(self.grupo)))
            self.assertTrue(respuesta["ok"], peticion)
            self.assertEqual(len(respuesta["simulacion"]["reacciones"]), 6)

    def test_proponer_panel_va_al_estratega(self):
        respuesta = self.atender(PETICION_ESTRATEGA, _ModeloQueCobra([propuesta_json()]))
        self.assertEqual(respuesta["propuesta"], propuesta_json())
        self.assertNotIn("simulacion", respuesta)

    def test_una_accion_desconocida_es_de_entrada_y_no_llama_al_modelo(self):
        for accion in ("borrar", "Proponer_Panel", 3, ["simular"]):
            modelo = _ModeloQueCobra([propuesta_json()])
            respuesta = self.atender({**PETICION_ESTRATEGA, "accion": accion}, modelo)
            self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "entrada"), accion)
            self.assertIn("proponer_panel", respuesta["error"])
            self.assertEqual(modelo.llamadas, [], accion)

    def test_una_peticion_que_no_es_objeto_sigue_siendo_de_entrada(self):
        respuesta = self.atender(["proponer_panel"], _ModeloQueCobra([]))
        self.assertEqual((respuesta["ok"], respuesta["codigo"]), (False, "entrada"))

    def test_por_main_sale_solo_el_json_de_la_propuesta(self):
        salida, avisos = io.StringIO(), io.StringIO()
        codigo = main(
            io.StringIO(json.dumps(PETICION_ESTRATEGA)),
            salida,
            avisos,
            modelo=_ModeloQueCobra([propuesta_json()]),
            carpetas_de_grupos=(self.grupos, self.fijos),
            carpeta_simulaciones=self.simulaciones,
        )
        self.assertEqual(codigo, 0)
        respuesta = json.loads(salida.getvalue())
        self.assertEqual(respuesta["propuesta"]["ciudad"], "Medellín")
        self.assertIn("Medellín", salida.getvalue())  # las tildes salen legibles, no como \u00ed
        self.assertIn("Leyendo el copy para proponer el panel...", avisos.getvalue())
        self.assertNotIn("Leyendo", salida.getvalue())
        self.assertEqual(list(self.simulaciones.glob("*")), [])  # proponer no guarda ninguna corrida

    def test_por_main_una_accion_desconocida_responde_json_de_error(self):
        salida = io.StringIO()
        codigo = main(io.StringIO(json.dumps({**PETICION, "accion": "x"})), salida, io.StringIO(), modelo=_Roto())
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(salida.getvalue())["codigo"], "entrada")


class TestEtiquetas(unittest.TestCase):
    def test_trae_las_seis_consecuencias_y_las_ocho_preguntas_en_orden(self):
        datos = etiquetas()
        self.assertEqual(datos["consecuencias"], {c.value: COMO_SE_DICE[c] for c in Consecuencia})
        self.assertEqual([p["clave"] for p in datos["lectura"]], list(PREGUNTAS_DE_LECTURA))
        self.assertEqual(datos["canales"]["whatsapp"], "WhatsApp")


MOCK = RAIZ / "web" / "src" / "mocks" / "simulacion-medellin.json"


class TestMock(unittest.TestCase):
    """El mock de la web dice lo mismo que diría el motor; si no, la interfaz se diseña sobre algo que nunca va a llegar."""

    @classmethod
    def setUpClass(cls):
        cls.datos = json.loads(MOCK.read_text(encoding="utf-8"))
        cls.sim = cls.datos["simulacion"]

    def test_tiene_la_forma_de_una_respuesta_del_puente(self):
        self.assertEqual(set(self.datos), {"ok", "simulacion", "grupo", "costo_grupo", "sin_sintesis", "etiquetas"})
        # La web siempre arma un grupo nuevo, así que su costo viene aparte del de la simulación.
        self.assertEqual(set(self.datos["costo_grupo"]), {"llamadas", "tokens_entrada", "tokens_salida", "usd"})
        self.assertTrue(self.datos["ok"])
        self.assertEqual(self.datos["etiquetas"], etiquetas())
        self.assertEqual(Simulacion.desde_dict(self.sim).a_dict(), self.sim)
        self.assertEqual(Grupo.desde_dict(self.datos["grupo"]).a_dict(), self.datos["grupo"])

    def test_el_grupo_pasaria_la_validacion_de_un_grupo_nuevo(self):
        self.assertEqual(validar_grupo(self.datos["grupo"], 6, cargar_capas()), [])
        self.assertEqual(parejas_repetidas(Grupo.desde_dict(self.datos["grupo"]).personas), [])

    def test_la_prelectura_y_cada_reaccion_pasarian_la_validacion(self):
        self.assertEqual(validar_prelectura(self.sim["prelectura"]), [])
        for reaccion in self.sim["reacciones"]:
            self.assertEqual(validar_reaccion(reaccion), [], reaccion["persona"])

    def test_hay_una_reaccion_por_persona_en_el_orden_del_grupo(self):
        self.assertEqual(
            [r["persona"] for r in self.sim["reacciones"]], [p["nombre"] for p in self.datos["grupo"]["personas"]]
        )

    def test_la_sintesis_va_en_dos_parrafos_sin_jerga_y_con_citas_textuales(self):
        texto = self.sim["sintesis"]["texto"]
        self.assertEqual(len(texto.split("\n\n")), 2)
        self.assertEqual(detectar_jerga(texto), [])
        testimonios = " ".join(r["testimonio"] for r in self.sim["reacciones"])
        citas = re.findall(r"“([^”]+)”", texto)
        self.assertTrue(citas)
        for cita in citas:
            self.assertIn(cita, testimonios)

    def test_trae_cada_caso_que_la_interfaz_tiene_que_pintar(self):
        consecuencias = {r["consecuencia"] for r in self.sim["reacciones"]}
        self.assertLessEqual({"actua", "desconfia", "se_va_callado", "reclama", "ni_lo_vio"}, consecuencias)


MOCK_DEL_ESTRATEGA = RAIZ / "web" / "src" / "mocks" / "propuesta-medellin.json"


class TestMockDelEstratega(unittest.TestCase):
    """La propuesta de ejemplo de la web es la que habría dado el estratega para la simulación de ejemplo."""

    @classmethod
    def setUpClass(cls):
        cls.datos = json.loads(MOCK_DEL_ESTRATEGA.read_text(encoding="utf-8"))
        cls.propuesta = cls.datos["propuesta"]
        cls.simulacion = json.loads(MOCK.read_text(encoding="utf-8"))

    def test_tiene_la_forma_de_una_respuesta_del_puente(self):
        self.assertEqual(set(self.datos), {"ok", "propuesta", "costo"})
        self.assertIs(self.datos["ok"], True)
        self.assertEqual(set(self.datos["costo"]), {"llamadas", "tokens_entrada", "tokens_salida", "usd"})
        self.assertEqual(self.datos["costo"]["llamadas"], 1)
        self.assertEqual(Propuesta.desde_dict(self.propuesta).a_dict(), self.propuesta)

    def test_el_costo_es_el_de_una_llamada_al_modelo_principal(self):
        costo = self.datos["costo"]
        for clave in ("llamadas", "tokens_entrada", "tokens_salida"):
            self.assertIs(type(costo[clave]), int, clave)  # ni texto ni bool
            self.assertGreater(costo[clave], 0, clave)
        self.assertIs(type(costo["usd"]), float)
        # Una sola llamada: mucho menos que la simulación de ejemplo, que hizo ocho.
        self.assertTrue(0.005 < costo["usd"] < 0.05, costo["usd"])
        self.assertLess(costo["usd"], self.simulacion["simulacion"]["costo"]["usd"])

    def test_pasaria_la_validacion_del_estratega_para_seis_personas(self):
        self.assertEqual(validar_propuesta(self.propuesta, 6), [])

    def test_seis_zonas_de_una_persona(self):
        self.assertEqual([z["personas"] for z in self.propuesta["zonas"]], [1] * 6)

    def test_nada_de_lo_que_lee_la_agencia_trae_jerga(self):
        p = self.propuesta
        textos = [p["ciudad"], p["publico"], *p["razones"], *p["dudas"]]
        textos += [texto for z in p["zonas"] for texto in (z["zona"], z["perfil"])]
        for texto in textos:
            self.assertEqual(detectar_jerga(texto), [], texto)

    def test_la_marca_y_el_publico_son_los_de_la_simulacion_de_ejemplo(self):
        self.assertEqual(self.propuesta["marca"], self.simulacion["simulacion"]["marca"])
        self.assertEqual(self.propuesta["marca"], self.simulacion["grupo"]["marca"])
        # El grupo de ejemplo se armó con este público: la agencia lo dejó como lo propuso el estratega.
        self.assertIn(self.simulacion["grupo"]["publico"], self.propuesta["publico"])

    def test_cada_persona_del_grupo_de_ejemplo_vive_en_una_zona_del_panel(self):
        # "La Magnolia, Envigado" es un barrio de otro municipio; sin municipio, la zona es de Medellín.
        # Se compara el municipio de cada zona y no la ciudad del panel, que nombra a Medellín siempre.
        zonas = []
        for z in self.propuesta["zonas"]:
            barrio, _, municipio = z["zona"].partition(", ")
            zonas.append((barrio, municipio or "Medellín"))
        personas = self.simulacion["grupo"]["personas"]
        self.assertEqual(sorted(zonas), sorted((p["barrio"], p["ciudad"]) for p in personas))
        for barrio, municipio in zonas:
            en_el_publico = barrio if municipio == "Medellín" else f"{barrio} ({municipio})"
            self.assertIn(en_el_publico, self.propuesta["publico"])

    def test_dice_lo_que_supuso_sobre_la_ciudad_y_no_inventa_historia_con_la_marca(self):
        dudas = " ".join(self.propuesta["dudas"]).lower()
        self.assertIn("ciudad", dudas)
        self.assertIn("compró", dudas)
        p = self.propuesta
        for texto in (p["publico"], *p["razones"], *(z["perfil"] for z in p["zonas"])):
            for historia in ("cliente", "le compr", "ya le", "queja", "reclam", p["marca"].lower()):
                self.assertNotIn(historia, texto.lower(), texto)


class _Mixto:
    """Manda la generación del grupo a un modelo y la simulación a otro."""

    def __init__(self, generador, simulador):
        self.generador, self.simulador = generador, simulador
        self.costo = simulador.costo
        self.llamadas = simulador.llamadas

    def json(self, prompt, **kwargs):
        if "publico" in kwargs and "capas" in kwargs:
            datos = self.generador.json(prompt, **kwargs)
            self.costo.sumar(tokens_entrada=0, tokens_salida=0, usd=0.0)  # una sola cuenta, como el real
            return datos
        return self.simulador.json(prompt, **kwargs)


class _Roto:
    """Un modelo que revienta de una forma que nadie esperaba."""

    costo = ModeloFalso([]).costo
    llamadas = []

    def json(self, prompt, **kwargs):
        raise RuntimeError("se fue la luz")


if __name__ == "__main__":
    unittest.main()
