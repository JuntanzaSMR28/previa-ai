"""Pruebas de la síntesis y del detector de jerga. Sin red: usan modelos falsos."""

import json
import string
import unittest

from previa.almacen import RAIZ, leer_texto
from previa.modelo import Costo, ErrorRespuestaModelo, ModeloFalso
from previa.simulacion import PREGUNTAS_DE_LECTURA, Pieza, Simulacion, correr_simulacion
from previa.sintesis import (
    Comparacion,
    INTENTOS_DE_SINTESIS,
    TOPE_DE_TOKENS_DE_SINTESIS,
    ErrorSintesis,
    Sintesis,
    _sin_nombrar,
    agregar_sintesis,
    agregar_sintesis_de_comparacion,
    correr_comparacion,
    detectar_jerga,
    sintetizar,
    sintetizar_comparacion,
    validar_sintesis,
)
from test_simulacion import (
    PIEZA_DE_PRUEBA,
    ModeloPorPersona,
    grupo_de_prueba,
    por_persona,
    reaccion_json,
    sin_verla,
)

LIMPIA = (
    "Cinco de las seis se detuvieron, casi todas por algo propio: el combo les sonó a cena resuelta. "
    "Las que ya conocen la marca lo leyeron con confianza; la única que no la conocía lo pasó de largo. "
    "Una lo resumió así: “Me quedé pensando en el combo, pero no sé si me lo cumplen”. "
    "Yo dejaría la promo como está y le pondría la hora límite del domingo."
)
CON_PORCENTAJE = "El 40% lo pasó de largo y el resto desconfió."
CON_RASGO = "Las más extrovertidas se detuvieron y las demás no."
CON_LOS_DOS = "El 40% fue extrovertida y con neuroticismo alto."


def simulacion_de_prueba(respuestas=None, grupo=None):
    """Una corrida de 6 personas ya hecha (con modelo falso) y el grupo que la vivió."""
    grupo = grupo or grupo_de_prueba(6)
    sim = correr_simulacion(grupo, PIEZA_DE_PRUEBA, ModeloPorPersona(respuestas or por_persona(grupo)))
    return sim, grupo


class ModeloDeSintesis:
    """Responde la síntesis con lo que se le dé y cobra US$0,02 por llamada."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []
        self.costo = Costo()

    def json(self, prompt, *, rol="personas", max_tokens=None, **variables):
        self.llamadas.append({"prompt": prompt, "rol": rol, "max_tokens": max_tokens, "variables": variables})
        self.costo.sumar(tokens_entrada=1000, tokens_salida=200, usd=0.02)
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


class TestDetectarJerga(unittest.TestCase):
    def assertAtrapa(self, textos, motivo):
        for texto in textos:
            with self.subTest(texto=texto):
                hallazgos = detectar_jerga(texto)
                self.assertTrue(hallazgos, f"no atrapó: {texto}")
                self.assertTrue(any(motivo in h for h in hallazgos), f"{hallazgos} no dice {motivo!r}")

    def test_atrapa_porcentajes_en_todas_sus_formas(self):
        self.assertAtrapa(
            [
                "El 40% se fue callado.",
                "Un 12,5 % desconfió.",
                "Cuarenta por ciento lo ignoró.",
                "El 40 por ciento lo ignoró.",
                "Un porcentaje alto lo ignoró.",
                "Quedó cuatro puntos porcentuales arriba.",
                "Mitad y mitad (50%).",
            ],
            "porcentaje",
        )

    def test_atrapa_puntajes(self):
        self.assertAtrapa(["Sacó un puntaje alto.", "La puntuación fue buena.", "Su score es de siete."], "puntaje")

    def test_atrapa_nombres_de_teorias(self):
        self.assertAtrapa(
            [
                "Según la teoría de Schwartz, pesó lo suyo.",
                "Los Cinco Grandes rasgos las separan.",
                "Es un caso de Big Five.",
                "Un análisis de appraisal.",
                "Su tipo MBTI es claro.",
                "Según Maslow, no era su necesidad.",
                "Bronfenbrenner lo explica.",
                "Es un 4 en el eneagrama.",
            ],
            "teoría",
        )

    def test_atrapa_nombres_de_rasgos_y_de_valores(self):
        self.assertAtrapa(
            [
                "Mucha extroversión en las más jóvenes.",
                "Es introvertida y se quedó callada.",
                "Con neuroticismo alto, desconfió.",
                "Mucha apertura a la experiencia.",
                "Pesó el hedonismo de la más joven.",
                "Pesó la benevolencia con su familia.",
                "Decide por autodirección.",
                "Le habla al universalismo.",
                "Se ve en sus rasgos de personalidad.",
            ],
            "rasgo",
        )

    def test_atrapa_jerga_de_psicologia(self):
        self.assertAtrapa(
            ["Hay un sesgo cognitivo ahí.", "Le generó disonancia cognitiva.", "Un perfil psicológico claro."],
            "psicolog",
        )

    def test_no_distingue_tildes_ni_mayusculas(self):
        for texto in ("EXTROVERSIÓN", "Extroversion", "extraversión", "NEUROTICISMO", "Autodirección"):
            with self.subTest(texto=texto):
                self.assertTrue(detectar_jerga(f"Mucha {texto} en el grupo."))

    def test_atrapa_los_codigos_internos(self):
        self.assertAtrapa(
            [
                "Quedó en ni_lo_vio.",
                "Terminó en se_va_callado.",
                "Su relación es cliente_contento.",
                "En que_trae_con_la_marca dijo otra cosa.",
            ],
            "código",
        )

    def test_un_usuario_de_instagram_no_es_un_codigo(self):
        self.assertEqual(detectar_jerga("Escriban a @frisby_co por el combo."), [])

    def test_los_conteos_en_palabras_pasan(self):
        for texto in (
            "Dos de seis ni lo vieron.",
            "Tres de las seis desconfiaron.",
            "La mitad se fue callada.",
            "Casi todas lo pasaron de largo.",
            "Solo una se detuvo.",
            "Las seis lo leyeron.",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(detectar_jerga(texto), [])

    def test_las_palabras_de_todos_los_dias_pasan_aunque_suenen_a_teoria(self):
        # Son valores y rasgos de las capas, pero un colega las dice sin nombrar nada técnico.
        for texto in (
            "Les da seguridad que llegue a la casa.",
            "Quieren poder pedir sin llamar.",
            "Cuenta con la tradición de la marca.",
            "La responsabilidad de que llegue es del local.",
            "Les gustó la amabilidad del trato.",
            "Es un logro tener el combo a tiempo.",
            "Vieron la apertura del nuevo local.",
            "Les falta conformidad con el precio.",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(detectar_jerga(texto), [])

    def test_un_resumen_limpio_no_trae_hallazgos(self):
        self.assertEqual(detectar_jerga(LIMPIA), [])

    def test_cada_hallazgo_dice_que_encontro_y_no_se_repite(self):
        hallazgos = detectar_jerga("El 40% se detuvo y otro 40% no. Muy extrovertida.")
        self.assertEqual(len(hallazgos), 2)
        self.assertIn("40%", hallazgos[0])
        self.assertIn("extrovertida", hallazgos[1])

    def test_un_texto_vacio_no_trae_hallazgos(self):
        self.assertEqual(detectar_jerga(""), [])


class TestValidarSintesis(unittest.TestCase):
    def test_un_texto_en_el_campo_es_valido(self):
        self.assertEqual(validar_sintesis({"sintesis": LIMPIA}), [])

    def test_faltante_vacia_o_de_otra_forma_se_rechaza(self):
        for datos in ({}, {"sintesis": ""}, {"sintesis": "  "}, {"sintesis": None}, {"sintesis": ["a"]}, [], "texto"):
            with self.subTest(datos=datos):
                self.assertTrue(validar_sintesis(datos))


class TestPromptDeSintesis(unittest.TestCase):
    def setUp(self):
        self.prompt = leer_texto(RAIZ / "prompts" / "sintesis.md")

    def test_solo_admite_las_variables_de_la_sintesis(self):
        campos = {campo for _, campo, _, _ in string.Formatter().parse(self.prompt) if campo}
        self.assertEqual(campos, {"grupo", "canal", "pieza", "visual", "prelectura", "reacciones", "correcciones"})

    def test_se_rellena_sin_llaves_sueltas(self):
        texto = self.prompt.format(
            grupo="g", canal="Email", pieza="x {y}", visual="", prelectura="p", reacciones="r", correcciones=""
        )
        self.assertIn('"sintesis"', texto)

    def test_pide_lo_que_pide_el_spec(self):
        for pedido in ("5 a 10 frases", "testimonios", "porcentajes", "en palabras", "predic", "dos párrafos", "25 palabras"):
            self.assertIn(pedido, self.prompt)


class TestLoQueEntraALaSintesis(unittest.TestCase):
    def entrada(self, **cambios):
        sim, grupo = simulacion_de_prueba(**cambios)
        modelo = ModeloFalso([{"sintesis": LIMPIA}])
        sintetizar(sim, grupo, modelo)
        return modelo.llamadas[0]["variables"]

    def test_es_una_lista_cerrada_de_variables(self):
        self.assertEqual(
            set(self.entrada()), {"grupo", "canal", "pieza", "visual", "prelectura", "reacciones", "correcciones"}
        )

    def test_cada_persona_llega_con_quien_es_su_marca_y_su_testimonio(self):
        reacciones = self.entrada()["reacciones"]
        for i in range(6):
            self.assertIn(f"PERSONA{i} — Actúa (compra, responde, comparte)", reacciones)
            self.assertIn(f"ÚNICO-{i}", reacciones)
            self.assertIn(f"Testimonio de Persona{i}.", reacciones)
        self.assertIn("Con Frisby: Compra y está satisfecha.", reacciones)
        self.assertIn("¿Qué traigo yo con esta marca?", reacciones)

    def test_quien_no_se_detuvo_va_con_su_motivo_y_sin_lectura(self):
        grupo = grupo_de_prueba(6)
        respuestas = por_persona(grupo)
        respuestas["Persona3"] = sin_verla()
        reacciones = self.entrada(respuestas=respuestas, grupo=grupo)["reacciones"]
        bloque = reacciones.split("PERSONA3 — Ni lo vio")[1].split("PERSONA4")[0]
        self.assertIn("No se detuvo: Iba con afán", bloque)
        self.assertNotIn("¿Es bueno o malo para mí?", bloque)

    def test_sin_marca_no_habla_de_la_relacion_con_ninguna(self):
        grupo = grupo_de_prueba(6, marca=None)
        entrada = self.entrada(grupo=grupo)
        self.assertNotIn("Con Frisby", entrada["reacciones"])
        self.assertNotIn("Marca:", entrada["grupo"])

    def test_no_se_cuentan_las_que_fallaron_y_se_dice_quienes_son(self):
        grupo = grupo_de_prueba(6)
        respuestas = por_persona(grupo)
        respuestas["Persona2"] = [respuestas["Persona2"] | {"consecuencia": "feliz"}] * 2
        entrada = self.entrada(respuestas=respuestas, grupo=grupo)
        self.assertNotIn("PERSONA2", entrada["reacciones"])
        self.assertIn("respondieron: 5", entrada["grupo"])
        self.assertIn("Persona2", entrada["grupo"])

    def test_las_dudas_de_la_prelectura_no_entran(self):
        sim, grupo = simulacion_de_prueba()
        sim.prelectura.dudas = ["Si el mensaje viene de un canal oficial"]
        modelo = ModeloFalso([{"sintesis": LIMPIA}])
        sintetizar(sim, grupo, modelo)
        self.assertNotIn("canal oficial", str(modelo.llamadas[0]["variables"]))

    def test_la_pieza_el_canal_y_la_imagen_llegan(self):
        sim, grupo = simulacion_de_prueba()
        sim.pieza.visual = "foto del combo en fondo rojo"
        modelo = ModeloFalso([{"sintesis": LIMPIA}])
        sintetizar(sim, grupo, modelo)
        variables = modelo.llamadas[0]["variables"]
        self.assertEqual(variables["pieza"], "Combo 2x1 hoy")
        self.assertEqual(variables["canal"], "WhatsApp")
        self.assertIn("foto del combo en fondo rojo", variables["visual"])

    def test_lo_que_se_le_da_al_colega_no_trae_jerga(self):
        # Si entrara una etiqueta técnica, el colega la repetiría. Las respuestas de prueba
        # llevan el código de cada pregunta entre paréntesis, así que se usan unas limpias.
        grupo = grupo_de_prueba(6)
        limpia = {k: "Me sirve por mi situación" for k in PREGUNTAS_DE_LECTURA}
        entrada = self.entrada(respuestas=por_persona(grupo, lectura=limpia), grupo=grupo)
        self.assertEqual(detectar_jerga(str(entrada)), [])
        for tecnico in ("benevolencia", "neuroticismo", "cliente_contento", "ni_lo_vio"):
            self.assertNotIn(tecnico, str(entrada))


class TestSintetizar(unittest.TestCase):
    def sintetizar(self, respuestas, **cambios):
        sim, grupo = simulacion_de_prueba(**cambios)
        modelo = ModeloFalso(respuestas)
        return sintetizar(sim, grupo, modelo), modelo

    def test_si_sale_limpia_a_la_primera_es_una_sola_llamada(self):
        sintesis, modelo = self.sintetizar([{"sintesis": LIMPIA}])
        self.assertEqual(sintesis, Sintesis(texto=LIMPIA, avisos=[], intentos=1))
        self.assertEqual(len(modelo.llamadas), 1)

    def test_usa_el_modelo_principal_con_un_tope_holgado(self):
        _, modelo = self.sintetizar([{"sintesis": LIMPIA}])
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")
        self.assertEqual(modelo.llamadas[0]["max_tokens"], TOPE_DE_TOKENS_DE_SINTESIS)
        self.assertGreaterEqual(TOPE_DE_TOKENS_DE_SINTESIS, 8192)

    def test_los_conteos_en_palabras_no_gastan_una_segunda_llamada(self):
        _, modelo = self.sintetizar([{"sintesis": "Dos de seis ni lo vieron. Yo no tocaría la pieza."}])
        self.assertEqual(len(modelo.llamadas), 1)

    def test_el_texto_se_entrega_sin_espacios_de_mas(self):
        sintesis, _ = self.sintetizar([{"sintesis": f"  {LIMPIA}\n"}])
        self.assertEqual(sintesis.texto, LIMPIA)

    def test_un_porcentaje_regenera_una_vez_y_le_dice_que_corregir(self):
        sintesis, modelo = self.sintetizar([{"sintesis": CON_PORCENTAJE}, {"sintesis": LIMPIA}])
        self.assertEqual(sintesis, Sintesis(texto=LIMPIA, avisos=[], intentos=2))
        primera, segunda = modelo.llamadas
        self.assertEqual(primera["variables"]["correcciones"], "")
        self.assertIn("CORRIGE ESTO", segunda["variables"]["correcciones"])
        self.assertIn("40%", segunda["variables"]["correcciones"])

    def test_un_termino_de_psicologia_tambien_regenera(self):
        sintesis, modelo = self.sintetizar([{"sintesis": CON_RASGO}, {"sintesis": LIMPIA}])
        self.assertEqual(sintesis.texto, LIMPIA)
        self.assertIn("extrovertidas", modelo.llamadas[1]["variables"]["correcciones"])

    def test_si_sigue_sucia_tras_regenerar_la_entrega_con_aviso_y_no_pide_otra(self):
        sintesis, modelo = self.sintetizar([{"sintesis": CON_PORCENTAJE}, {"sintesis": CON_PORCENTAJE}, {"sintesis": LIMPIA}])
        self.assertEqual(len(modelo.llamadas), INTENTOS_DE_SINTESIS)
        self.assertEqual(sintesis.texto, CON_PORCENTAJE)
        self.assertEqual(sintesis.intentos, 2)
        self.assertEqual(len(sintesis.avisos), 1)
        self.assertIn("40%", sintesis.avisos[0])

    def test_entre_dos_intentos_sucios_se_queda_con_el_menos_sucio(self):
        peor_despues, _ = self.sintetizar([{"sintesis": CON_PORCENTAJE}, {"sintesis": CON_LOS_DOS}])
        self.assertEqual(peor_despues.texto, CON_PORCENTAJE)
        mejor_despues, _ = self.sintetizar([{"sintesis": CON_LOS_DOS}, {"sintesis": CON_PORCENTAJE}])
        self.assertEqual(mejor_despues.texto, CON_PORCENTAJE)
        self.assertEqual(len(mejor_despues.avisos), 1)

    def test_una_respuesta_sin_el_campo_se_corrige(self):
        sintesis, modelo = self.sintetizar([{"resumen": LIMPIA}, {"sintesis": LIMPIA}])
        self.assertEqual(sintesis.texto, LIMPIA)
        self.assertIn("sintesis", modelo.llamadas[1]["variables"]["correcciones"])

    def test_si_la_forma_sale_mal_dos_veces_falla_con_un_mensaje_claro(self):
        sim, grupo = simulacion_de_prueba()
        modelo = ModeloFalso([{"resumen": LIMPIA}, {"resumen": LIMPIA}])
        with self.assertRaises(ErrorSintesis) as contexto:
            sintetizar(sim, grupo, modelo)
        self.assertIn("sintesis", str(contexto.exception))
        self.assertEqual(len(modelo.llamadas), 2)

    def test_una_primera_sucia_y_una_segunda_mal_formada_entregan_la_primera_con_aviso(self):
        sintesis, _ = self.sintetizar([{"sintesis": CON_PORCENTAJE}, {"resumen": LIMPIA}])
        self.assertEqual(sintesis.texto, CON_PORCENTAJE)
        self.assertEqual(len(sintesis.avisos), 1)

    def test_sin_reacciones_no_hay_nada_que_resumir_y_no_se_llama_al_modelo(self):
        sim, grupo = simulacion_de_prueba()
        sim.reacciones = []
        modelo = ModeloFalso([{"sintesis": LIMPIA}])
        with self.assertRaises(ErrorSintesis):
            sintetizar(sim, grupo, modelo)
        self.assertEqual(modelo.llamadas, [])

    def test_si_el_grupo_ya_no_tiene_a_una_persona_la_sintesis_sigue(self):
        sim, grupo = simulacion_de_prueba()
        grupo.personas = grupo.personas[1:]
        modelo = ModeloFalso([{"sintesis": LIMPIA}])
        sintetizar(sim, grupo, modelo)
        reacciones = modelo.llamadas[0]["variables"]["reacciones"]
        self.assertIn("PERSONA0 — Actúa", reacciones)
        self.assertNotIn("ÚNICO-0", reacciones)

    def test_un_fallo_del_modelo_se_propaga(self):
        sim, grupo = simulacion_de_prueba()
        with self.assertRaises(ErrorRespuestaModelo):
            sintetizar(sim, grupo, ModeloDeSintesis([ErrorRespuestaModelo("La respuesta se cortó")]))


class TestSintesisGuardable(unittest.TestCase):
    def test_se_guarda_y_se_recarga_identica(self):
        sintesis = Sintesis(texto=LIMPIA, avisos=["algo"], intentos=2)
        self.assertEqual(Sintesis.desde_dict(json.loads(json.dumps(sintesis.a_dict()))), sintesis)


class TestAgregarSintesis(unittest.TestCase):
    def test_la_deja_en_la_simulacion_y_suma_su_costo_y_su_tiempo(self):
        sim, grupo = simulacion_de_prueba()
        antes, segundos = dict(sim.costo), sim.segundos
        agregar_sintesis(sim, grupo, ModeloDeSintesis([{"sintesis": LIMPIA}]))
        self.assertEqual(sim.sintesis, {"texto": LIMPIA, "avisos": [], "intentos": 1})
        self.assertEqual(sim.costo["llamadas"], antes["llamadas"] + 1)
        self.assertEqual(sim.costo["tokens_entrada"], antes["tokens_entrada"] + 1000)
        self.assertEqual(sim.costo["tokens_salida"], antes["tokens_salida"] + 200)
        self.assertAlmostEqual(sim.costo["usd"], antes["usd"] + 0.02)
        self.assertGreaterEqual(sim.segundos, segundos)

    def test_el_costo_es_lo_de_la_sintesis_aunque_el_modelo_ya_traiga_gasto(self):
        sim, grupo = simulacion_de_prueba()
        modelo = ModeloDeSintesis([{"sintesis": LIMPIA}])
        modelo.costo.sumar(tokens_entrada=9000, tokens_salida=9000, usd=1.0)  # gasto anterior
        antes = dict(sim.costo)
        agregar_sintesis(sim, grupo, modelo)
        self.assertAlmostEqual(sim.costo["usd"], antes["usd"] + 0.02)

    def test_si_regenera_suma_las_dos_llamadas(self):
        sim, grupo = simulacion_de_prueba()
        antes = dict(sim.costo)
        agregar_sintesis(sim, grupo, ModeloDeSintesis([{"sintesis": CON_PORCENTAJE}, {"sintesis": LIMPIA}]))
        self.assertEqual(sim.costo["llamadas"], antes["llamadas"] + 2)
        self.assertAlmostEqual(sim.costo["usd"], antes["usd"] + 0.04)
        self.assertEqual(sim.sintesis["intentos"], 2)

    def test_si_falla_suma_lo_que_ya_se_pago_y_no_deja_sintesis(self):
        sim, grupo = simulacion_de_prueba()
        antes = dict(sim.costo)
        with self.assertRaises(ErrorSintesis):
            agregar_sintesis(sim, grupo, ModeloDeSintesis([{"resumen": 1}, {"resumen": 2}]))
        self.assertIsNone(sim.sintesis)
        self.assertEqual(sim.costo["llamadas"], antes["llamadas"] + 2)
        self.assertAlmostEqual(sim.costo["usd"], antes["usd"] + 0.04)

    def test_avisa_de_la_etapa_antes_de_correrla(self):
        sim, grupo = simulacion_de_prueba()
        avisos = []
        agregar_sintesis(sim, grupo, ModeloDeSintesis([{"sintesis": LIMPIA}]), avisar=avisos.append)
        self.assertEqual(avisos, ["Armando la síntesis..."])

    def test_la_simulacion_se_recarga_identica_con_su_sintesis(self):
        sim, grupo = simulacion_de_prueba()
        agregar_sintesis(sim, grupo, ModeloDeSintesis([{"sintesis": LIMPIA}]))
        self.assertEqual(Simulacion.desde_dict(json.loads(json.dumps(sim.a_dict()))), sim)

    def test_las_corridas_guardadas_antes_de_la_sintesis_siguen_cargando(self):
        sim, _ = simulacion_de_prueba()
        guardada = sim.a_dict()
        del guardada["sintesis"]
        self.assertIsNone(Simulacion.desde_dict(guardada).sintesis)


PIEZA_B_DE_PRUEBA = Pieza("Combo 2x1 hoy, solo hasta el domingo", "whatsapp")


def comparacion_de_prueba(cambios_en_b=None, grupo=None, respuestas_b=None):
    """Dos corridas (con modelo falso) del mismo grupo: A deja a todas en `actua`; en B, `cambios_en_b`
    (nombre → respuesta) cambia la de quienes se nombren."""
    grupo = grupo or grupo_de_prueba(6)
    en_a = por_persona(grupo)
    en_b = {**en_a, **(cambios_en_b or {})}
    respuestas = {}
    for nombre in en_a:
        de_b = (respuestas_b or {}).get(nombre, en_b[nombre])  # una respuesta, o una lista si se reintenta
        respuestas[nombre] = [en_a[nombre], *(de_b if isinstance(de_b, list) else [de_b])]
    modelo = ModeloPorPersona(respuestas)
    return correr_comparacion(grupo, PIEZA_DE_PRUEBA, PIEZA_B_DE_PRUEBA, modelo), grupo, modelo


DESCONFIA = reaccion_json(consecuencia="desconfia", testimonio="No me cuadra tanta urgencia. Mejor lo dejo así y no pido nada.")
COMPARACION_LIMPIA = (
    "La B movió a dos de las seis: Persona0 pasó de pedir a desconfiar y Persona3 ni la vio. "
    "Persona0 lo dijo así: “No me cuadra tanta urgencia”. "
    "Las otras cuatro ni se inmutaron. Me quedaría con la A."
)


class TestCorrerComparacion(unittest.TestCase):
    def test_las_dos_piezas_ven_exactamente_a_las_mismas_personas_sin_regenerarlas(self):
        comp, grupo, modelo = comparacion_de_prueba()
        nombres = [p.nombre for p in grupo.personas]
        self.assertEqual([r.persona for r in comp.a.reacciones], nombres)
        self.assertEqual([r.persona for r in comp.b.reacciones], nombres)
        por_nombre = {}
        for llamada in modelo.llamadas:
            v = llamada["variables"]
            if "nombre" in v:
                por_nombre.setdefault(v["nombre"], []).append((v["relato"], v["ficha"], v["marca_y_relacion"], v["uso_del_canal"]))
        self.assertEqual(sorted(por_nombre), sorted(nombres))
        for nombre, vistas in por_nombre.items():
            with self.subTest(persona=nombre):
                self.assertEqual(len(vistas), 2)  # una por pieza
                self.assertEqual(vistas[0], vistas[1])  # y es la misma persona, palabra por palabra

    def test_no_se_llama_al_modelo_para_nada_que_no_sea_leer_y_simular(self):
        _, _, modelo = comparacion_de_prueba()
        # 2 pre-lecturas y 6 personas por pieza; ninguna llamada es de generar el grupo ni de síntesis.
        self.assertEqual(len(modelo.llamadas), 2 + 12)
        self.assertTrue(all("publico" not in l["variables"] and "parejas" not in l["variables"] for l in modelo.llamadas))

    def test_cada_pieza_llega_a_sus_personas(self):
        _, _, modelo = comparacion_de_prueba()
        piezas = [l["variables"]["pieza"] for l in modelo.llamadas if "nombre" in l["variables"]]
        self.assertEqual(piezas.count(PIEZA_DE_PRUEBA.texto), 6)
        self.assertEqual(piezas.count(PIEZA_B_DE_PRUEBA.texto), 6)

    def test_el_costo_es_la_suma_de_las_dos_corridas(self):
        comp, _, modelo = comparacion_de_prueba()
        self.assertEqual(comp.costo["llamadas"], 14)
        self.assertAlmostEqual(comp.costo["usd"], modelo.costo.usd)

    def test_avisa_de_cada_etapa_con_su_pieza(self):
        grupo = grupo_de_prueba(6)
        avisos = []
        correr_comparacion(grupo, PIEZA_DE_PRUEBA, PIEZA_B_DE_PRUEBA, ModeloPorPersona({p.nombre: [reaccion_json()] * 2 for p in grupo.personas}), avisar=avisos.append)
        self.assertEqual(avisos[0], "Pieza A: Leyendo la pieza...")
        self.assertIn("Pieza B: Leyendo la pieza...", avisos)

    def test_quien_cambio_lo_decide_la_consecuencia(self):
        comp, _, _ = comparacion_de_prueba({"Persona0": DESCONFIA, "Persona3": sin_verla()})
        self.assertEqual(comp.cambiaron(), ["Persona0", "Persona3"])

    def test_si_nadie_cambia_no_hay_cambiaron(self):
        comp, _, _ = comparacion_de_prueba()
        self.assertEqual(comp.cambiaron(), [])

    def test_quien_fallo_en_una_pieza_no_entra_en_las_parejas(self):
        grupo = grupo_de_prueba(6)
        falla = [ErrorRespuestaModelo("sin respuesta")] * 2  # la persona se reintenta una vez
        comp, _, _ = comparacion_de_prueba(grupo=grupo, respuestas_b={"Persona2": falla})
        self.assertEqual([a.persona for a, _ in comp.parejas()], [p.nombre for p in grupo.personas if p.nombre != "Persona2"])
        self.assertIn("Persona2", comp.sin_pareja())
        self.assertIn("pieza B", comp.sin_pareja()["Persona2"])


class TestPromptDeComparacion(unittest.TestCase):
    def setUp(self):
        self.prompt = leer_texto(RAIZ / "prompts" / "comparacion.md")

    def test_solo_admite_las_variables_de_la_comparacion(self):
        campos = {campo for _, campo, _, _ in string.Formatter().parse(self.prompt) if campo}
        self.assertEqual(
            campos,
            {"grupo", "canal", "pieza_a", "visual_a", "prelectura_a", "pieza_b", "visual_b", "prelectura_b", "parejas", "correcciones"},
        )

    def test_pide_lo_que_pide_el_spec(self):
        for pedido in ("CAMBIÓ", "Nombra a todas las que cambiaron", "porcentajes", "en palabras", "predic", "una o dos"):
            self.assertIn(pedido, self.prompt)


class TestSintetizarComparacion(unittest.TestCase):
    def sintetizar(self, respuestas, **cambios):
        comp, grupo, _ = comparacion_de_prueba(**cambios)
        modelo = ModeloDeSintesis(respuestas)
        return sintetizar_comparacion(comp, grupo, modelo), modelo

    CAMBIOS = {"cambios_en_b": {"Persona0": DESCONFIA, "Persona3": sin_verla()}}

    def test_le_dice_al_modelo_quien_cambio_y_quien_quedo_igual(self):
        _, modelo = self.sintetizar([{"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        parejas = modelo.llamadas[0]["variables"]["parejas"]
        self.assertIn("PERSONA0 — CAMBIÓ: de «Actúa (compra, responde, comparte)» con la A a «Se queda, pero desconfiando» con la B", parejas)
        self.assertIn("PERSONA1 — IGUAL en las dos", parejas)
        self.assertEqual(parejas.count("CAMBIÓ"), 2)
        self.assertEqual(parejas.count("IGUAL"), 4)

    def test_pasa_las_dos_piezas_con_su_pre_lectura_y_la_ruta_de_cada_persona_en_cada_una(self):
        _, modelo = self.sintetizar([{"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        v = modelo.llamadas[0]["variables"]
        self.assertEqual((v["pieza_a"], v["pieza_b"]), (PIEZA_DE_PRUEBA.texto, PIEZA_B_DE_PRUEBA.texto))
        self.assertIn("Con la pieza A:", v["parejas"])
        self.assertIn("Con la pieza B:", v["parejas"])
        self.assertIn("No me cuadra tanta urgencia", v["parejas"])
        self.assertIn("Personas que respondieron a las dos piezas: 6", v["grupo"])

    def test_las_consecuencias_van_en_palabras_de_gente_y_no_como_codigos(self):
        _, modelo = self.sintetizar([{"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        parejas = modelo.llamadas[0]["variables"]["parejas"]
        for codigo in ("ni_lo_vio", "se_va_callado", "lo_ignora"):
            self.assertNotIn(codigo, parejas)

    def test_usa_el_modelo_principal_en_una_sola_llamada(self):
        sintesis, modelo = self.sintetizar([{"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        self.assertEqual(sintesis, Sintesis(texto=COMPARACION_LIMPIA, avisos=[], intentos=1))
        self.assertEqual(len(modelo.llamadas), 1)
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")
        self.assertEqual(modelo.llamadas[0]["max_tokens"], TOPE_DE_TOKENS_DE_SINTESIS)

    def test_si_no_nombra_a_quien_cambio_se_regenera_diciendo_a_quien(self):
        sin_persona3 = COMPARACION_LIMPIA.replace(" y Persona3 ni la vio", "")
        sintesis, modelo = self.sintetizar([{"sintesis": sin_persona3}, {"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        self.assertEqual(sintesis.intentos, 2)
        self.assertEqual(sintesis.avisos, [])
        correcciones = modelo.llamadas[1]["variables"]["correcciones"]
        self.assertIn("no nombra a Persona3", correcciones)
        self.assertNotIn("Persona0", correcciones)

    def test_si_sigue_sin_nombrarla_se_entrega_con_aviso(self):
        sin_persona3 = COMPARACION_LIMPIA.replace(" y Persona3 ni la vio", "")
        sintesis, _ = self.sintetizar([{"sintesis": sin_persona3}, {"sintesis": sin_persona3}], **self.CAMBIOS)
        self.assertEqual(sintesis.texto, sin_persona3)
        self.assertEqual(len(sintesis.avisos), 1)
        self.assertIn("no nombra a Persona3", sintesis.avisos[0])

    def test_si_nadie_cambio_no_exige_nombres(self):
        sintesis, modelo = self.sintetizar([{"sintesis": "Nadie se movió: la diferencia no les dijo nada. Me quedaría con la A."}])
        self.assertEqual(sintesis.intentos, 1)
        self.assertEqual(len(modelo.llamadas), 1)

    def test_tambien_regenera_si_se_cuela_jerga_o_un_porcentaje(self):
        sucia = COMPARACION_LIMPIA + " El 40% cambió."
        sintesis, modelo = self.sintetizar([{"sintesis": sucia}, {"sintesis": COMPARACION_LIMPIA}], **self.CAMBIOS)
        self.assertEqual(sintesis.intentos, 2)
        self.assertIn("un porcentaje", modelo.llamadas[1]["variables"]["correcciones"])

    def test_sin_nadie_a_quien_comparar_no_gasta(self):
        grupo = grupo_de_prueba(6)
        falla = [ErrorRespuestaModelo("sin respuesta")] * 2
        comp, _, _ = comparacion_de_prueba(grupo=grupo, respuestas_b={p.nombre: falla for p in grupo.personas})
        modelo = ModeloDeSintesis([])
        with self.assertRaises(ErrorSintesis):
            sintetizar_comparacion(comp, grupo, modelo)
        self.assertEqual(modelo.llamadas, [])

    def test_a_quien_no_se_pudo_simular_se_le_dice_al_modelo_que_no_cuente(self):
        grupo = grupo_de_prueba(6)
        comp, _, _ = comparacion_de_prueba(grupo=grupo, respuestas_b={"Persona2": [ErrorRespuestaModelo("x")] * 2})
        modelo = ModeloDeSintesis([{"sintesis": "Nadie cambió. Me quedaría con la A."}])
        sintetizar_comparacion(comp, grupo, modelo)
        texto = modelo.llamadas[0]["variables"]["grupo"]
        self.assertIn("No se compara a Persona2", texto)
        self.assertIn("las 5 que respondieron a las dos", texto)
        self.assertNotIn("PERSONA2", modelo.llamadas[0]["variables"]["parejas"])


class TestNombrarSinTildes(unittest.TestCase):
    def test_nombra_por_el_primer_nombre_sin_importar_tildes_ni_mayusculas(self):
        self.assertEqual(_sin_nombrar("estefania ni la vio", ["Estefanía"]), [])
        self.assertEqual(_sin_nombrar("Andrés cambió", ["Andrés Zuluaga"]), [])
        self.assertEqual(_sin_nombrar("Diana cambió", ["Estefanía", "Diana"]), ["Estefanía"])

    def test_no_cuenta_como_nombrada_una_palabra_que_la_contiene(self):
        self.assertEqual(_sin_nombrar("Anabel cambió", ["Ana"]), ["Ana"])


class TestAgregarSintesisDeComparacion(unittest.TestCase):
    def test_la_deja_en_la_comparacion_y_suma_su_costo_y_su_tiempo(self):
        comp, grupo, _ = comparacion_de_prueba()
        antes, segundos = dict(comp.costo), comp.segundos
        avisos = []
        agregar_sintesis_de_comparacion(
            comp, grupo, ModeloDeSintesis([{"sintesis": "Nadie cambió. Me quedaría con la A."}]), avisar=avisos.append
        )
        self.assertEqual(comp.sintesis["intentos"], 1)
        self.assertEqual(comp.costo["llamadas"], antes["llamadas"] + 1)
        self.assertAlmostEqual(comp.costo["usd"], antes["usd"] + 0.02)
        self.assertGreaterEqual(comp.segundos, segundos)
        self.assertEqual(avisos, ["Armando la síntesis de la comparación..."])

    def test_si_falla_suma_lo_ya_pagado_y_no_deja_sintesis(self):
        comp, grupo, _ = comparacion_de_prueba()
        antes = dict(comp.costo)
        with self.assertRaises(ErrorSintesis):
            agregar_sintesis_de_comparacion(comp, grupo, ModeloDeSintesis([{"x": 1}, {"x": 2}]))
        self.assertIsNone(comp.sintesis)
        self.assertEqual(comp.costo["llamadas"], antes["llamadas"] + 2)

    def test_se_guarda_y_se_recarga_identica(self):
        comp, grupo, _ = comparacion_de_prueba({"Persona0": DESCONFIA})
        agregar_sintesis_de_comparacion(comp, grupo, ModeloDeSintesis([{"sintesis": COMPARACION_LIMPIA}]))
        self.assertEqual(Comparacion.desde_dict(json.loads(json.dumps(comp.a_dict()))), comp)


if __name__ == "__main__":
    unittest.main()
