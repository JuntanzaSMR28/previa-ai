"""Pruebas de simulación (pieza, canales y pre-lectura). Sin red: usan ModeloFalso."""

import json
import string
import threading
import time
import unittest

from previa.almacen import RAIZ, leer_texto
from previa.modelo import Costo, ErrorRespuestaModelo, ModeloFalso
from previa.personas import Grupo, Persona, cargar_capas
from previa.simulacion import (
    COMO_SE_DICE,
    ETIQUETAS_DE_LECTURA,
    PREGUNTAS_DE_LECTURA,
    TOPE_DE_TOKENS_DE_PERSONA,
    Consecuencia,
    ErrorSimulacion,
    Pieza,
    Prelectura,
    Reaccion,
    Simulacion,
    _ficha,
    _relacion_con_la_marca,
    _uso_del_canal,
    cargar_canales,
    correr_simulacion,
    prelectura,
    simular,
    simular_grupo,
    texto_de_canal,
    validar_prelectura,
    validar_reaccion,
)
from test_personas import grupo_variado, persona as persona_de_prueba

CANALES = ["whatsapp", "instagram", "facebook", "tiktok", "linkedin", "email", "apps"]


def lectura(**cambios):
    datos = {
        "referencias": [
            {
                "que": "La Maratón de Boston",
                "historia": "El 15 de abril de 2013 hubo un atentado con bombas en la meta.",
                "certeza": "alta",
                "quien_la_conoce": "Casi cualquier persona en Colombia",
            }
        ],
        "promete": "Celebrar a quien terminó la carrera",
        "pide": "Nada; solo felicitar",
        "tono": "Festivo y cercano",
        "dudas": [],
    }
    datos.update(cambios)
    return datos


class TestCanales(unittest.TestCase):
    def test_soporta_los_seis_canales_del_spec(self):
        self.assertEqual(list(cargar_canales()["canales"]), CANALES)
        for canal in CANALES:
            self.assertEqual(Pieza("hola", canal).canal, canal)
            self.assertTrue(texto_de_canal(canal).strip())

    def test_un_canal_desconocido_da_un_error_claro_con_los_disponibles(self):
        with self.assertRaises(ErrorSimulacion) as contexto:
            Pieza("hola", "telegram")
        mensaje = str(contexto.exception)
        self.assertIn("telegram", mensaje)
        for canal in CANALES:
            self.assertIn(canal, mensaje)
        with self.assertRaises(ErrorSimulacion):
            texto_de_canal("telegram")

    def test_el_canal_se_normaliza(self):
        self.assertEqual(Pieza("hola", " WhatsApp ").canal, "whatsapp")

    def test_pieza_acepta_formato_valido_y_es_pauta(self):
        pieza = Pieza("hola", "instagram", formato="reels_ad", es_pauta=True)
        self.assertEqual(pieza.formato, "reels_ad")
        self.assertTrue(pieza.es_pauta)
        self.assertIn("Reels Ad", texto_de_canal("instagram", "reels_ad", True))
        self.assertIn("Pauta", texto_de_canal("instagram", "reels_ad", True))

    def test_pieza_rechaza_formato_desconocido(self):
        with self.assertRaises(ErrorSimulacion) as ctx:
            Pieza("hola", "instagram", formato="formato_inventado")
        self.assertIn("Formato desconocido", str(ctx.exception))

    def test_una_pieza_vacia_se_rechaza(self):
        with self.assertRaises(ErrorSimulacion):
            Pieza("   ", "whatsapp")

    def test_lo_no_verificado_va_marcado_en_el_texto_del_canal(self):
        self.assertIn("[SIN VERIFICAR]", texto_de_canal("whatsapp"))
        self.assertIn("[SIN VERIFICAR]", texto_de_canal("facebook"))
        self.assertNotIn("[", texto_de_canal("instagram"))

    def test_lo_descartado_por_el_agente_no_llega_a_las_personas(self):
        self.assertNotIn("adultos", texto_de_canal("facebook").lower())

    def test_cada_dato_trae_estado_valido_y_nota(self):
        canales = cargar_canales()
        self.assertEqual(canales["alcance_colombia"]["estado"], "VERIFICADO")
        for canal, datos in canales["canales"].items():
            self.assertTrue(datos["criterio"].strip(), canal)
            for dato in datos["datos"]:
                self.assertIn(dato["estado"], ("VERIFICADO", "SIN VERIFICAR"), canal)
                self.assertTrue(dato["nota"].strip(), canal)


class TestValidarPrelectura(unittest.TestCase):
    def test_una_lectura_completa_es_valida(self):
        self.assertEqual(validar_prelectura(lectura()), [])

    def test_sin_referencias_es_valida(self):
        self.assertEqual(validar_prelectura(lectura(referencias=[])), [])

    def test_faltantes_y_formas_raras_se_rechazan(self):
        self.assertTrue(validar_prelectura(lectura(promete="")))
        self.assertTrue(validar_prelectura(lectura(tono=None)))
        self.assertTrue(validar_prelectura(lectura(dudas="no sé")))
        self.assertTrue(validar_prelectura(lectura(referencias="Boston")))
        self.assertTrue(validar_prelectura(lectura(referencias=[3])))
        self.assertTrue(validar_prelectura([]))

    def test_certeza_fuera_de_alta_o_baja_se_rechaza(self):
        referencia = dict(lectura()["referencias"][0], certeza="media")
        self.assertTrue(validar_prelectura(lectura(referencias=[referencia])))

    def test_una_referencia_sin_historia_se_rechaza(self):
        referencia = dict(lectura()["referencias"][0], historia=" ")
        self.assertTrue(validar_prelectura(lectura(referencias=[referencia])))


class TestPrelectura(unittest.TestCase):
    def pieza(self):
        return Pieza("Congrats, you survived the Boston Marathon!", "email")

    def test_devuelve_la_lectura_y_la_historia_llega_al_texto_para_las_personas(self):
        modelo = ModeloFalso([lectura()])
        resultado = prelectura(self.pieza(), modelo)
        self.assertEqual(resultado.promete, "Celebrar a quien terminó la carrera")
        self.assertIn("atentado", resultado.a_texto())
        self.assertNotIn("no está confirmado", resultado.a_texto())

    def test_no_duplica_el_punto_final_de_quien_la_conoce(self):
        referencia = dict(lectura()["referencias"][0], quien_la_conoce="Quien sigue el tema.")
        texto = prelectura(self.pieza(), ModeloFalso([lectura(referencias=[referencia])])).a_texto()
        self.assertIn("Lo conoce: Quien sigue el tema.", texto)
        self.assertNotIn("..", texto)

    def test_usa_el_modelo_principal_y_le_pasa_pieza_canal_e_imagen(self):
        modelo = ModeloFalso([lectura()])
        pieza = Pieza("Combo del día", "instagram", visual="foto de la hamburguesa")
        prelectura(pieza, modelo)
        llamada = modelo.llamadas[0]
        self.assertEqual(llamada["rol"], "principal")
        self.assertEqual(llamada["variables"]["pieza"], "Combo del día")
        self.assertEqual(llamada["variables"]["canal"], "Instagram")
        self.assertIn("foto de la hamburguesa", llamada["variables"]["visual"])

    def test_sin_imagen_no_se_inventa_una(self):
        modelo = ModeloFalso([lectura()])
        prelectura(self.pieza(), modelo)
        self.assertEqual(modelo.llamadas[0]["variables"]["visual"], "")

    def test_si_duda_lo_marca_en_el_texto_en_vez_de_darlo_por_cierto(self):
        dudosa = dict(lectura()["referencias"][0], certeza="baja")
        resultado = prelectura(self.pieza(), ModeloFalso([lectura(referencias=[dudosa], dudas=["No sé de qué marca es"])]))
        self.assertIn("no está confirmado", resultado.a_texto())
        self.assertIn("No se sabe: No sé de qué marca es", resultado.a_texto_para_informe())

    def test_las_dudas_son_del_informe_y_no_van_en_el_texto_para_las_personas(self):
        resultado = prelectura(self.pieza(), ModeloFalso([lectura(dudas=["Puede ser una estafa"])]))
        self.assertNotIn("No se sabe", resultado.a_texto())
        self.assertNotIn("estafa", resultado.a_texto())
        # El informe conserva todo lo que ven las personas, y además las dudas.
        self.assertIn(resultado.a_texto(), resultado.a_texto_para_informe())
        self.assertIn("No se sabe: Puede ser una estafa", resultado.a_texto_para_informe())

    def test_una_pieza_sin_historia_lo_dice(self):
        resultado = prelectura(self.pieza(), ModeloFalso([lectura(referencias=[])]))
        self.assertIn("no nombra nada del mundo real", resultado.a_texto())

    def test_una_lectura_mala_se_corrige_una_vez(self):
        modelo = ModeloFalso([lectura(promete=""), lectura()])
        resultado = prelectura(self.pieza(), modelo)
        self.assertEqual(len(modelo.llamadas), 2)
        self.assertIn("CORRIGE", modelo.llamadas[1]["variables"]["correcciones"])
        self.assertIn("promete", modelo.llamadas[1]["variables"]["correcciones"])
        self.assertTrue(resultado.tono)

    def test_dos_lecturas_malas_dan_un_error_claro(self):
        with self.assertRaises(ErrorSimulacion) as contexto:
            prelectura(self.pieza(), ModeloFalso([lectura(promete=""), lectura(promete="")]))
        self.assertIn("promete", str(contexto.exception))

    def test_el_prompt_real_se_rellena_sin_llaves_sueltas(self):
        prompt = leer_texto(RAIZ / "prompts" / "prelectura.md")
        texto = prompt.format(pieza="p {con llaves}", canal="Email", visual="", correcciones="")
        self.assertIn('"referencias"', texto)


def reaccion_json(**cambios):
    datos = {
        "exposicion": "Me llega mientras hago el almuerzo",
        "se_detuvo": True,
        "por_que": "Me llamó la atención el precio",
        "lectura": {k: f"Me sirve por mi situación ({k})" for k in PREGUNTAS_DE_LECTURA},
        "consecuencia": "actua",
        "testimonio": "Me gustó el combo. Se lo mando a mi esposo. Ojalá no se demoren.",
    }
    datos.update(cambios)
    return datos


def sin_verla(**cambios):
    return reaccion_json(
        **{
            "se_detuvo": False,
            "lectura": {},
            "consecuencia": "ni_lo_vio",
            "por_que": "Iba con afán",
            "testimonio": "Ni lo vi, la verdad. Iba con afán y me lo pasé de largo.",
            **cambios,
        }
    )


def grupo_de_prueba(n=6, marca="Frisby"):
    """n personas con relato propio, para poder comprobar que ninguno se filtra a otra."""
    datos = grupo_variado(n)["personas"]
    for i, p in enumerate(datos):
        p["relato"] = f"Historia única número {i} [[ÚNICO-{i}]]. " + "y sigue la vida " * 10
        p["canales"] = {"whatsapp": f"Uso especial {i}"}
    return Grupo.desde_dict({"nombre": "g", "publico": "mamás", "marca": marca, "avisos": [], "personas": datos})


LECTURA_DE_PRUEBA = Prelectura(referencias=[], promete="Un combo", pide="Que pidan", tono="Comercial", dudas=[])
PIEZA_DE_PRUEBA = Pieza("Combo 2x1 hoy", "whatsapp")


class TestValidarReaccion(unittest.TestCase):
    def test_una_reaccion_completa_es_valida(self):
        self.assertEqual(validar_reaccion(reaccion_json()), [])

    def test_quien_no_lo_vio_va_con_lectura_vacia(self):
        self.assertEqual(validar_reaccion(sin_verla()), [])

    def test_ni_lo_vio_con_lectura_llena_se_rechaza(self):
        self.assertTrue(validar_reaccion(sin_verla(lectura=reaccion_json()["lectura"])))

    def test_no_detenerse_exige_ni_lo_vio_y_detenerse_lo_prohibe(self):
        self.assertTrue(validar_reaccion(sin_verla(consecuencia="actua")))
        self.assertTrue(validar_reaccion(reaccion_json(consecuencia="ni_lo_vio")))

    def test_las_cinco_consecuencias_de_quien_se_detuvo_son_validas(self):
        for c in ("actua", "lo_ignora", "desconfia", "se_va_callado", "reclama"):
            self.assertEqual(validar_reaccion(reaccion_json(consecuencia=c)), [], c)

    def test_consecuencia_inventada_o_faltante_se_rechaza(self):
        self.assertTrue(validar_reaccion(reaccion_json(consecuencia="feliz")))
        self.assertTrue(validar_reaccion(reaccion_json(consecuencia=None)))

    def test_la_consecuencia_se_normaliza_sin_inventar_nada(self):
        self.assertEqual(validar_reaccion(reaccion_json(consecuencia=" ACTUA ")), [])
        reaccion = Reaccion.desde_json(reaccion_json(consecuencia=" ACTUA "), persona="Ana")
        self.assertEqual(reaccion.consecuencia, Consecuencia.ACTUA)

    def test_quien_se_detuvo_responde_exactamente_las_ocho_preguntas(self):
        lectura = reaccion_json()["lectura"]
        faltando = {k: v for k, v in lectura.items() if k != "le_cree"}
        self.assertTrue(validar_reaccion(reaccion_json(lectura=faltando)))
        self.assertTrue(validar_reaccion(reaccion_json(lectura={**lectura, "extra": "x"})))
        self.assertTrue(validar_reaccion(reaccion_json(lectura={**lectura, "le_cree": " "})))

    def test_se_detuvo_debe_ser_booleano(self):
        self.assertTrue(validar_reaccion(reaccion_json(se_detuvo="true")))

    def test_campos_faltantes_y_formas_raras(self):
        self.assertTrue(validar_reaccion(reaccion_json(exposicion="")))
        self.assertTrue(validar_reaccion(reaccion_json(por_que=None)))
        self.assertTrue(validar_reaccion(reaccion_json(lectura="nada")))
        self.assertTrue(validar_reaccion([]))

    def test_el_testimonio_tiene_de_dos_a_cuatro_frases(self):
        self.assertTrue(validar_reaccion(reaccion_json(testimonio="Me gustó.")))
        self.assertEqual(validar_reaccion(reaccion_json(testimonio="Me gustó. Lo compro.")), [])
        cinco = "Me gustó. Lo compro. Se lo cuento a mi mamá. Ojalá dure. Ya veremos."
        self.assertTrue(validar_reaccion(reaccion_json(testimonio=cinco)))

    def test_el_testimonio_debe_estar_en_primera_persona(self):
        tercera = "Ella vio el combo y le gustó. Lo pidió para la familia."
        self.assertTrue(validar_reaccion(reaccion_json(testimonio=tercera)))


class TestFicha(unittest.TestCase):
    def setUp(self):
        self.capas = cargar_capas()
        self.persona = Persona(**{c: persona_de_prueba()[c] for c in Persona.__dataclass_fields__})

    def test_las_capas_se_dicen_en_lenguaje_corriente_no_con_sus_nombres_tecnicos(self):
        ficha = _ficha(self.persona, self.capas)
        self.assertIn("Cuidar a los cercanos y ayudar", ficha)
        for jerga in ("benevolencia", "seguridad", "apertura", "extraversion", "neuroticismo"):
            self.assertNotIn(jerga, ficha.lower())

    def test_la_relacion_con_la_marca_va_con_su_detalle_o_dice_que_no_hay_marca(self):
        con = _relacion_con_la_marca(self.persona, "Frisby", self.capas)
        self.assertIn("Con Frisby:", con)
        self.assertIn("compra los viernes", con)
        self.assertNotIn("cliente_contento", con)
        self.assertIn("No hay una marca", _relacion_con_la_marca(self.persona, None, self.capas))

    def test_quien_no_usa_el_canal_lo_sabe(self):
        self.assertEqual(_uso_del_canal(self.persona, "whatsapp", "WhatsApp"), "WhatsApp: todo el día")
        self.assertIn("No sueles usar Instagram", _uso_del_canal(self.persona, "instagram", "Instagram"))


class TestSimular(unittest.TestCase):
    def simular(self, respuestas, marca="Frisby"):
        persona = grupo_de_prueba().personas[0]
        modelo = ModeloFalso(respuestas)
        reaccion = simular(persona, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo, marca=marca)
        return reaccion, modelo

    def test_devuelve_la_reaccion_completa(self):
        reaccion, modelo = self.simular([reaccion_json()])
        self.assertEqual(reaccion.persona, "Persona0")
        self.assertTrue(reaccion.se_detuvo)
        self.assertEqual(reaccion.consecuencia, Consecuencia.ACTUA)
        self.assertEqual(set(reaccion.lectura), set(PREGUNTAS_DE_LECTURA))
        self.assertEqual(len(modelo.llamadas), 1)

    def test_quien_no_lo_vio_queda_con_la_lectura_vacia(self):
        reaccion, _ = self.simular([sin_verla()])
        self.assertFalse(reaccion.se_detuvo)
        self.assertEqual(reaccion.lectura, {})
        self.assertEqual(reaccion.consecuencia, Consecuencia.NI_LO_VIO)

    def test_llama_con_el_modelo_de_personas_y_un_tope_holgado(self):
        _, modelo = self.simular([reaccion_json()])
        self.assertEqual(modelo.llamadas[0]["rol"], "personas")
        self.assertEqual(modelo.llamadas[0]["max_tokens"], TOPE_DE_TOKENS_DE_PERSONA)
        self.assertGreaterEqual(TOPE_DE_TOKENS_DE_PERSONA, 8192)

    def test_recibe_su_relato_la_prelectura_y_la_pieza(self):
        _, modelo = self.simular([reaccion_json()])
        variables = modelo.llamadas[0]["variables"]
        self.assertIn("Historia única número 0", variables["relato"])
        self.assertIn("Un combo", variables["prelectura"])
        self.assertEqual(variables["pieza"], "Combo 2x1 hoy")
        self.assertEqual(variables["canal"], "WhatsApp")
        self.assertIn("Uso especial 0", variables["uso_del_canal"])

    def test_las_dudas_de_la_prelectura_no_le_llegan_a_la_persona(self):
        # En la primera simulación real, las 6 personas desconfiaron por la misma sospecha de estafa
        # porque la pre-lectura se la sopló a todas. Ninguna variable del prompt puede llevarla.
        lectura_con_dudas = Prelectura(
            referencias=[], promete="Un combo", pide="Que pidan", tono="Comercial",
            dudas=["Puede ser una suplantación o una estafa"],
        )
        modelo = ModeloFalso([reaccion_json()])
        simular(grupo_de_prueba().personas[0], PIEZA_DE_PRUEBA, lectura_con_dudas, modelo, marca="Frisby")
        variables = modelo.llamadas[0]["variables"]
        self.assertIn("Un combo", variables["prelectura"])
        for valor in variables.values():
            self.assertNotIn("suplantación", str(valor))
            self.assertNotIn("No se sabe", str(valor))

    def test_una_reaccion_mala_se_corrige_una_vez(self):
        reaccion, modelo = self.simular([reaccion_json(consecuencia="feliz"), reaccion_json()])
        self.assertEqual(len(modelo.llamadas), 2)
        self.assertIn("CORRIGE", modelo.llamadas[1]["variables"]["correcciones"])
        self.assertIn("consecuencia", modelo.llamadas[1]["variables"]["correcciones"])
        self.assertEqual(reaccion.consecuencia, Consecuencia.ACTUA)

    def test_dos_reacciones_malas_dan_un_error_que_nombra_a_la_persona(self):
        with self.assertRaises(ErrorSimulacion) as contexto:
            self.simular([reaccion_json(consecuencia="feliz")] * 2)
        self.assertIn("Persona0", str(contexto.exception))


SINTESIS_DE_PRUEBA = {
    "sintesis": "Las seis se detuvieron y todas terminaron actuando por el precio. "
    "Una lo dijo así: “Me quedé pensando.” Yo dejaría la pieza como está."
}


class ModeloPorPersona:
    """Responde según el nombre de la persona: sirve aunque las llamadas lleguen en desorden (hilos).

    La pre-lectura y la síntesis tampoco vienen de ninguna persona; cada una tiene su respuesta
    aparte. `sintesis` puede ser un diccionario, un error o una lista de respuestas en orden
    (si es una sola, se repite en cada llamada).
    """

    def __init__(self, respuestas, pausas=None, prelectura=None, sintesis=None):
        self.respuestas = {nombre: list(r) if isinstance(r, list) else [r] for nombre, r in respuestas.items()}
        self.pausas = pausas or {}
        self.prelectura = prelectura
        self.sintesis = list(sintesis) if isinstance(sintesis, list) else [sintesis or SINTESIS_DE_PRUEBA]
        self.llamadas = []
        self.costo = Costo()
        self.activas = 0
        self.pico = 0
        self._cerrojo = threading.Lock()

    def json(self, prompt, *, rol="personas", max_tokens=None, **variables):
        if "reacciones" in variables or "parejas" in variables:  # la síntesis de todo el grupo, o la comparativa
            with self._cerrojo:
                self.llamadas.append({"prompt": prompt, "rol": rol, "variables": variables})
                respuesta = self.sintesis.pop(0) if len(self.sintesis) > 1 else self.sintesis[0]
            self.costo.sumar(tokens_entrada=2000, tokens_salida=300, usd=0.02)
            if isinstance(respuesta, Exception):
                raise respuesta
            return respuesta
        if "nombre" not in variables:  # la pre-lectura de la pieza no viene de ninguna persona
            with self._cerrojo:
                self.llamadas.append({"prompt": prompt, "rol": rol, "variables": variables})
            self.costo.sumar(tokens_entrada=200, tokens_salida=100, usd=0.02)
            if isinstance(self.prelectura, Exception):
                raise self.prelectura
            return self.prelectura or lectura(referencias=[])
        nombre = variables["nombre"]
        self.costo.sumar(tokens_entrada=1000, tokens_salida=500, usd=0.03)
        with self._cerrojo:
            self.llamadas.append({"prompt": prompt, "rol": rol, "variables": variables})
            self.activas += 1
            self.pico = max(self.pico, self.activas)
            respuesta = self.respuestas[nombre].pop(0)
        time.sleep(self.pausas.get(nombre, 0))
        with self._cerrojo:
            self.activas -= 1
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


def por_persona(grupo, **cambios):
    return {p.nombre: reaccion_json(testimonio=f"Me quedé pensando. Testimonio de {p.nombre}.", **cambios) for p in grupo.personas}


class TestSimularGrupo(unittest.TestCase):
    def test_simula_a_todas_y_devuelve_en_el_orden_del_grupo_aunque_terminen_desordenadas(self):
        grupo = grupo_de_prueba(6)
        pausas = {"Persona0": 0.08, "Persona1": 0.04}  # las primeras terminan al final
        modelo = ModeloPorPersona(por_persona(grupo), pausas)
        reacciones, fallas = simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        self.assertEqual(fallas, {})
        self.assertEqual([r.persona for r in reacciones], [p.nombre for p in grupo.personas])

    def test_ninguna_llamada_recibe_lo_que_dijeron_las_demas(self):
        grupo = grupo_de_prueba(6)
        modelo = ModeloPorPersona(por_persona(grupo), {p.nombre: 0.02 for p in grupo.personas})
        simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        self.assertEqual(len(modelo.llamadas), 6)
        for i, llamada in enumerate(modelo.llamadas):
            variables = llamada["variables"]
            propia = next(p for p in grupo.personas if p.nombre == variables["nombre"])
            todo = "\n".join(str(v) for v in variables.values())
            self.assertIn(propia.relato, todo)
            for j, otra in enumerate(grupo.personas):
                if otra.nombre != propia.nombre:
                    # Un fragmento cualquiera del relato ajeno basta para delatar la fuga.
                    self.assertNotIn(f"[[ÚNICO-{j}]]", todo)
                    self.assertNotIn(otra.relato, todo)
                    self.assertNotIn(otra.nombre, todo)
            self.assertNotIn("Testimonio de", todo)

    def test_lo_unico_que_entra_a_la_llamada_de_una_persona_esta_en_una_lista_cerrada(self):
        grupo = grupo_de_prueba(6)
        modelo = ModeloPorPersona(por_persona(grupo))
        simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        permitidas = {
            "nombre", "relato", "ficha", "marca_y_relacion", "uso_del_canal", "criterio_del_canal",
            "prelectura", "canal", "pieza", "visual", "correcciones",
        }
        for llamada in modelo.llamadas:
            self.assertEqual(set(llamada["variables"]), permitidas)

    def test_corre_en_paralelo_con_un_maximo_de_seis_a_la_vez(self):
        grupo = grupo_de_prueba(8)
        modelo = ModeloPorPersona(por_persona(grupo), {p.nombre: 0.05 for p in grupo.personas})
        reacciones, _ = simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        self.assertEqual(len(reacciones), 8)
        self.assertGreaterEqual(modelo.pico, 2)
        self.assertLessEqual(modelo.pico, 6)

    def test_una_falla_no_tira_las_reacciones_de_las_demas(self):
        grupo = grupo_de_prueba(6)
        respuestas = por_persona(grupo)
        respuestas["Persona2"] = [reaccion_json(consecuencia="feliz")] * 2
        respuestas["Persona4"] = [ErrorRespuestaModelo("La respuesta se cortó")]
        reacciones, fallas = simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, ModeloPorPersona(respuestas))
        self.assertEqual([r.persona for r in reacciones], ["Persona0", "Persona1", "Persona3", "Persona5"])
        self.assertEqual(set(fallas), {"Persona2", "Persona4"})
        self.assertIn("consecuencia", fallas["Persona2"])
        self.assertIn("se cortó", fallas["Persona4"])

    def test_pasa_la_marca_del_grupo_a_cada_persona(self):
        grupo = grupo_de_prueba(5, marca="Frisby")
        modelo = ModeloPorPersona(por_persona(grupo))
        simular_grupo(grupo, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        self.assertTrue(all("Con Frisby:" in l["variables"]["marca_y_relacion"] for l in modelo.llamadas))
        sin_marca = grupo_de_prueba(5, marca=None)
        modelo = ModeloPorPersona(por_persona(sin_marca))
        simular_grupo(sin_marca, PIEZA_DE_PRUEBA, LECTURA_DE_PRUEBA, modelo)
        self.assertTrue(all("No hay una marca" in l["variables"]["marca_y_relacion"] for l in modelo.llamadas))


class TestCorrerSimulacion(unittest.TestCase):
    def correr(self, respuestas=None, prelectura_falsa=None, grupo=None, avisos=None):
        grupo = grupo or grupo_de_prueba(6)
        modelo = ModeloPorPersona(respuestas or por_persona(grupo), prelectura=prelectura_falsa)
        sim = correr_simulacion(grupo, PIEZA_DE_PRUEBA, modelo, avisar=(avisos.append if avisos is not None else lambda t: None))
        return sim, modelo

    def test_junta_la_prelectura_y_las_reacciones_de_todo_el_grupo(self):
        sim, _ = self.correr()
        self.assertEqual(sim.grupo, "g")
        self.assertEqual(sim.marca, "Frisby")
        self.assertEqual(len(sim.reacciones), 6)
        self.assertEqual(sim.fallas, {})
        self.assertEqual(sim.pieza.texto, "Combo 2x1 hoy")

    def test_la_prelectura_se_hace_una_sola_vez_y_antes_que_las_personas(self):
        sim, modelo = self.correr()
        de_prelectura = [i for i, l in enumerate(modelo.llamadas) if "nombre" not in l["variables"]]
        self.assertEqual(de_prelectura, [0])
        self.assertEqual(len(modelo.llamadas), 7)

    def test_el_costo_es_lo_que_gasto_esta_corrida_aunque_el_modelo_ya_traiga_gasto(self):
        grupo = grupo_de_prueba(6)
        modelo = ModeloPorPersona(por_persona(grupo))
        modelo.costo.sumar(tokens_entrada=5000, tokens_salida=5000, usd=1.0)  # gasto anterior
        sim = correr_simulacion(grupo, PIEZA_DE_PRUEBA, modelo)
        self.assertEqual(sim.costo["llamadas"], 7)
        self.assertAlmostEqual(sim.costo["usd"], 0.02 + 6 * 0.03)
        self.assertEqual(sim.costo["tokens_entrada"], 200 + 6 * 1000)

    def test_avisa_de_cada_etapa_antes_de_correrla(self):
        avisos = []
        self.correr(avisos=avisos)
        self.assertEqual(len(avisos), 2)
        self.assertIn("pieza", avisos[0])
        self.assertIn("6 personas", avisos[1])

    def test_las_fallas_quedan_registradas_junto_a_las_reacciones_que_si_salieron(self):
        grupo = grupo_de_prueba(6)
        respuestas = por_persona(grupo)
        respuestas["Persona1"] = [reaccion_json(consecuencia="feliz")] * 2
        sim, _ = self.correr(respuestas=respuestas, grupo=grupo)
        self.assertEqual(len(sim.reacciones), 5)
        self.assertEqual(list(sim.fallas), ["Persona1"])

    def test_si_la_prelectura_falla_no_se_simula_a_nadie(self):
        grupo = grupo_de_prueba(6)
        with self.assertRaises(ErrorRespuestaModelo):
            self.correr(prelectura_falsa=ErrorRespuestaModelo("se cortó"), grupo=grupo)

    def test_el_id_lleva_la_fecha_y_el_grupo_y_sirve_de_nombre_de_archivo(self):
        sim, _ = self.correr()
        self.assertRegex(sim.id, r"^\d{8}-\d{6}-g$")

    def test_se_guarda_y_se_recarga_identica(self):
        sim, _ = self.correr(respuestas={**por_persona(grupo_de_prueba(6))})
        recargada = Simulacion.desde_dict(json.loads(json.dumps(sim.a_dict())))
        self.assertEqual(recargada, sim)

    def test_una_reaccion_se_recarga_con_su_consecuencia_como_enumeracion(self):
        reaccion = Reaccion.desde_json(sin_verla(), persona="Ana")
        recargada = Reaccion.desde_dict(json.loads(json.dumps(reaccion.a_dict())))
        self.assertEqual(recargada, reaccion)
        self.assertIs(recargada.consecuencia, Consecuencia.NI_LO_VIO)


class TestComoSeDice(unittest.TestCase):
    def test_cada_consecuencia_tiene_su_frase_de_gente_sin_codigos(self):
        self.assertEqual(set(COMO_SE_DICE), set(Consecuencia))
        for frase in COMO_SE_DICE.values():
            self.assertNotIn("_", frase)

    def test_cada_pregunta_de_lectura_tiene_su_etiqueta(self):
        self.assertEqual(set(ETIQUETAS_DE_LECTURA), set(PREGUNTAS_DE_LECTURA))


class TestPromptDeSimulacion(unittest.TestCase):
    def setUp(self):
        self.prompt = leer_texto(RAIZ / "prompts" / "simulacion.md")

    def test_solo_admite_las_variables_de_una_persona(self):
        campos = {campo for _, campo, _, _ in string.Formatter().parse(self.prompt) if campo}
        self.assertEqual(
            campos,
            {
                "nombre", "relato", "ficha", "marca_y_relacion", "uso_del_canal", "criterio_del_canal",
                "prelectura", "canal", "pieza", "visual", "correcciones",
            },
        )

    def test_se_rellena_sin_llaves_sueltas(self):
        texto = self.prompt.format(
            nombre="Ana", relato="r", ficha="f", marca_y_relacion="m", uso_del_canal="u",
            criterio_del_canal="c", prelectura="p", canal="Email", pieza="x {y}", visual="", correcciones="",
        )
        self.assertIn('"consecuencia"', texto)

    def test_nombra_las_ocho_preguntas_y_las_seis_consecuencias_del_codigo(self):
        for pregunta in PREGUNTAS_DE_LECTURA:
            self.assertIn(pregunta, self.prompt)
        for consecuencia in Consecuencia:
            self.assertIn(consecuencia.value, self.prompt)


if __name__ == "__main__":
    unittest.main()
