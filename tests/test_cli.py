"""Pruebas del comando previa. Sin red: usan ModeloFalso y una carpeta temporal."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from previa.almacen import RAIZ, escribir_json, leer_json
from previa.modelo import ErrorRespuestaModelo, ModeloFalso
from previa.personas import guardar_grupo
from test_personas import grupo_variado
from test_simulacion import (
    SINTESIS_DE_PRUEBA,
    ModeloPorPersona,
    grupo_de_prueba,
    lectura,
    por_persona,
    reaccion_json,
    sin_verla,
)

# `previa.py` comparte nombre con el paquete `previa/`, así que se carga por ruta.
_spec = importlib.util.spec_from_file_location("previa_cli", RAIZ / "previa.py")
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


class Consola:
    """Recoge lo que el comando imprime y responde a sus preguntas con respuestas dadas."""

    def __init__(self, respuestas=()):
        self.respuestas = list(respuestas)
        self.preguntas = []
        self.lineas = []

    def entrada(self, pregunta):
        self.preguntas.append(pregunta)
        return self.respuestas.pop(0) if self.respuestas else ""

    def salida(self, texto):
        self.lineas.append(texto)

    @property
    def texto(self):
        return "\n".join(self.lineas)


class PruebaConCarpeta(unittest.TestCase):
    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporal.cleanup)
        self.carpeta = Path(self._temporal.name)

    def correr(self, argv, consola=None, respuestas_del_modelo=None):
        consola = consola or Consola()
        modelo = ModeloFalso(respuestas_del_modelo if respuestas_del_modelo is not None else [grupo_variado(6)])
        codigo = cli.main(argv, modelo=modelo, entrada=consola.entrada, salida=consola.salida, carpeta=self.carpeta)
        return codigo, consola, modelo


class TestPreguntasSobreLaMarca(PruebaConCarpeta):
    def test_con_marca_y_sin_relacion_pregunta_y_nunca_mas_de_dos(self):
        consola = Consola(["Ya la conocen", "Hubo una queja por demoras", "esto sobra"])
        codigo, consola, modelo = self.correr(
            ["grupo", "crear", "mamas", "--publico", "mamás", "--marca", "Frisby"], consola
        )
        self.assertEqual(codigo, 0)
        self.assertEqual(len(consola.preguntas), 2)
        relacion = modelo.llamadas[0]["variables"]["relacion_marca"]
        self.assertIn("Ya la conocen", relacion)
        self.assertIn("demoras", relacion)

    def test_sin_marca_no_pregunta(self):
        codigo, consola, _ = self.correr(["grupo", "crear", "mamas", "--publico", "mamás"])
        self.assertEqual(codigo, 0)
        self.assertEqual(consola.preguntas, [])

    def test_con_relacion_dada_no_pregunta(self):
        _, consola, modelo = self.correr(
            ["grupo", "crear", "mamas", "--publico", "mamás", "--marca", "Frisby", "--relacion", "todas con queja"]
        )
        self.assertEqual(consola.preguntas, [])
        self.assertEqual(modelo.llamadas[0]["variables"]["relacion_marca"], "todas con queja")

    def test_si_no_sabe_avisa_que_la_lectura_vale_menos(self):
        _, consola, _ = self.correr(["grupo", "crear", "mamas", "--publico", "mamás", "--marca", "Frisby"])
        self.assertEqual(len(consola.preguntas), 2)
        self.assertIn("valdrá menos", consola.texto)


class TestCrearVerListar(PruebaConCarpeta):
    def test_crear_guarda_muestra_a_las_personas_y_el_costo(self):
        codigo, consola, _ = self.correr(["grupo", "crear", "mamas", "--publico", "mamás"])
        self.assertEqual(codigo, 0)
        self.assertTrue((self.carpeta / "mamas.json").exists())
        self.assertIn("PERSONA0", consola.texto)
        self.assertIn("PERSONA5", consola.texto)
        self.assertIn("Costo:", consola.texto)

    def test_ver_no_expone_las_capas_tecnicas(self):
        self.correr(["grupo", "crear", "mamas", "--publico", "mamás", "--marca", "Frisby", "--relacion", "x"])
        codigo, consola, _ = self.correr(["grupo", "ver", "mamas"])
        self.assertEqual(codigo, 0)
        texto = consola.texto.lower()
        self.assertIn("persona0", texto)
        self.assertIn("compra los viernes", texto)
        for jerga in ("rasgos", "apertura", "extraversion", "neuroticismo", "valores", "autodireccion", "benevolencia", "cliente_contento"):
            self.assertNotIn(jerga, texto)

    def test_ver_un_grupo_que_no_existe_da_error_claro(self):
        codigo, consola, _ = self.correr(["grupo", "ver", "no-existe"])
        self.assertEqual(codigo, 1)
        self.assertIn("No existe el grupo", consola.texto)

    def test_listar_sin_grupos_y_con_grupos(self):
        _, consola, _ = self.correr(["grupo", "listar"])
        self.assertIn("Todavía no hay grupos", consola.texto)
        self.correr(["grupo", "crear", "mamas", "--publico", "mamás de Medellín"])
        _, consola, _ = self.correr(["grupo", "listar"])
        self.assertIn("mamas (6 personas): mamás de Medellín", consola.texto)

    def test_crear_sobre_un_grupo_existente_no_gasta_y_pide_reemplazar(self):
        self.correr(["grupo", "crear", "mamas", "--publico", "mamás"])
        codigo, consola, modelo = self.correr(["grupo", "crear", "mamas", "--publico", "mamás"])
        self.assertEqual(codigo, 1)
        self.assertIn("--reemplazar", consola.texto)
        self.assertEqual(modelo.llamadas, [])
        codigo, _, _ = self.correr(["grupo", "crear", "mamas", "--publico", "mamás", "--reemplazar"])
        self.assertEqual(codigo, 0)

    def test_un_grupo_con_avisos_los_muestra(self):
        repetido = grupo_variado(6)
        repetido["personas"][1]["valores"] = repetido["personas"][0]["valores"]
        repetido["personas"][1]["marca"]["relacion"] = repetido["personas"][0]["marca"]["relacion"]
        _, consola, _ = self.correr(
            ["grupo", "crear", "mamas", "--publico", "mamás"], respuestas_del_modelo=[repetido, repetido]
        )
        self.assertIn("Ojo:", consola.texto)

    def test_errores_salen_como_mensaje_y_no_como_traza(self):
        codigo, consola, _ = self.correr(["grupo", "crear", "mamas", "--publico", "mamás", "--n", "4"])
        self.assertEqual(codigo, 1)
        self.assertIn("entre 5 y 8", consola.texto)
        codigo, consola, _ = self.correr(["grupo", "crear", "Mal Nombre", "--publico", "mamás"])
        self.assertEqual(codigo, 1)


class PruebaDeSimulacion(unittest.TestCase):
    """Un grupo guardado, una pieza en un archivo y carpetas temporales para todo lo demás."""

    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporal.cleanup)
        raiz = Path(self._temporal.name)
        self.grupos, self.simulaciones = raiz / "grupos", raiz / "simulaciones"
        self.grupo = grupo_de_prueba(6)
        guardar_grupo(self.grupo, self.grupos)
        self.pieza = raiz / "promo.txt"
        self.pieza.write_text("Combo 2x1 hoy", encoding="utf-8")

    def correr(self, argv, modelo=None):
        consola = Consola()
        modelo = modelo or ModeloPorPersona(por_persona(self.grupo))
        codigo = cli.main(
            argv,
            modelo=modelo,
            entrada=consola.entrada,
            salida=consola.salida,
            carpeta=self.grupos,
            carpeta_simulaciones=self.simulaciones,
        )
        return codigo, consola, modelo

    def simular(self, *extra, modelo=None):
        return self.correr(["simular", str(self.pieza), "--grupo", "g", "--canal", "whatsapp", *extra], modelo)


class TestSimular(PruebaDeSimulacion):
    def test_de_punta_a_punta_muestra_a_cada_persona_y_el_costo(self):
        codigo, consola, _ = self.simular()
        self.assertEqual(codigo, 0)
        for i in range(6):
            self.assertIn(f"PERSONA{i} — Actúa (compra, responde, comparte)", consola.texto)
        self.assertIn('"Me quedé pensando. Testimonio de Persona0."', consola.texto)
        self.assertIn("Costo: 8 llamadas", consola.texto)  # la pre-lectura, las seis personas y la síntesis
        self.assertIn("US$0.2200", consola.texto)
        self.assertIn("Duración:", consola.texto)

    def test_termina_con_la_sintesis_justo_antes_del_costo(self):
        _, consola, _ = self.simular()
        texto = consola.texto
        self.assertIn(SINTESIS_DE_PRUEBA["sintesis"], texto)
        self.assertLess(texto.index("PERSONA5"), texto.index("LO QUE VI EN EL GRUPO"))
        self.assertLess(texto.index("LO QUE VI EN EL GRUPO"), texto.index("Duración:"))

    def test_pide_la_sintesis_una_sola_vez_y_con_el_modelo_principal(self):
        _, _, modelo = self.simular()
        sintesis = [l for l in modelo.llamadas if "reacciones" in l["variables"]]
        self.assertEqual(len(sintesis), 1)
        self.assertEqual(sintesis[0]["rol"], "principal")

    def test_la_sintesis_queda_guardada_y_al_releer_se_muestra(self):
        self.simular()
        datos = leer_json(next(self.simulaciones.glob("*.json")))
        self.assertEqual(datos["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])
        _, releida, _ = self.correr(["simulacion", "ver"])
        self.assertIn("LO QUE VI EN EL GRUPO", releida.texto)
        self.assertIn(SINTESIS_DE_PRUEBA["sintesis"], releida.texto)

    def test_con_detalle_trae_la_ruta_de_cada_persona_y_tambien_la_sintesis(self):
        _, consola, _ = self.simular("--detalle")
        self.assertIn("Le llegó:", consola.texto)
        self.assertIn("LO QUE VI EN EL GRUPO", consola.texto)

    def test_si_la_sintesis_sigue_con_jerga_tras_regenerar_la_entrega_con_un_ojo(self):
        sucia = {"sintesis": "El 40% lo pasó de largo."}
        modelo = ModeloPorPersona(por_persona(self.grupo), sintesis=[sucia, sucia])
        codigo, consola, _ = self.simular(modelo=modelo)
        self.assertEqual(codigo, 0)
        self.assertIn("El 40% lo pasó de largo.", consola.texto)
        self.assertIn("Ojo: Quedó un porcentaje («40%») en la síntesis", consola.texto)
        self.assertIn("Costo: 9 llamadas", consola.texto)  # las 7 de siempre y las 2 de la síntesis

    def test_si_la_sintesis_falla_la_corrida_se_guarda_igual_y_se_avisa(self):
        modelo = ModeloPorPersona(por_persona(self.grupo), sintesis=ErrorRespuestaModelo("La respuesta se cortó"))
        codigo, consola, _ = self.simular(modelo=modelo)
        self.assertEqual(codigo, 1)
        self.assertIn("No se pudo armar la síntesis: La respuesta se cortó", consola.texto)
        self.assertNotIn("LO QUE VI EN EL GRUPO", consola.texto)
        self.assertIn("PERSONA0 —", consola.texto)
        self.assertIn("Costo: 8 llamadas", consola.texto)  # la llamada que falló también se pagó
        datos = leer_json(next(self.simulaciones.glob("*.json")))
        self.assertEqual(len(datos["reacciones"]), 6)
        self.assertIsNone(datos["sintesis"])

    def test_si_nadie_pudo_ser_simulado_no_se_pide_la_sintesis(self):
        respuestas = {p.nombre: [reaccion_json(consecuencia="feliz")] * 2 for p in self.grupo.personas}
        codigo, consola, modelo = self.simular(modelo=ModeloPorPersona(respuestas))
        self.assertEqual(codigo, 1)
        self.assertFalse(any("reacciones" in l["variables"] for l in modelo.llamadas))
        self.assertNotIn("LO QUE VI EN EL GRUPO", consola.texto)
        self.assertNotIn("No se pudo armar la síntesis", consola.texto)

    def test_por_defecto_no_muestra_la_ruta_y_con_detalle_si(self):
        _, corto, _ = self.simular()
        self.assertNotIn("Le llegó:", corto.texto)
        self.assertNotIn("¿Es bueno o malo para mí?", corto.texto)
        _, largo, _ = self.simular("--detalle")
        self.assertIn("Le llegó: Me llega mientras hago el almuerzo", largo.texto)
        self.assertIn("Se detuvo: Me llamó la atención el precio", largo.texto)
        self.assertIn("¿Qué traigo yo con esta marca?", largo.texto)
        self.assertIn("Lo que se sabe alrededor de la pieza:", largo.texto)

    def test_quien_no_lo_vio_se_muestra_asi_y_sin_ruta_de_lectura(self):
        respuestas = por_persona(self.grupo)
        respuestas["Persona3"] = sin_verla()
        _, consola, _ = self.simular("--detalle", modelo=ModeloPorPersona(respuestas))
        self.assertIn("PERSONA3 — Ni lo vio", consola.texto)
        bloque = consola.texto.split("PERSONA3 — Ni lo vio")[1].split("PERSONA4")[0]
        self.assertIn("No se detuvo: Iba con afán", bloque)
        self.assertNotIn("¿Es bueno o malo para mí?", bloque)

    def test_no_muestra_los_codigos_internos_de_las_consecuencias(self):
        respuestas = por_persona(self.grupo)
        respuestas["Persona0"] = sin_verla()
        respuestas["Persona1"] = reaccion_json(consecuencia="se_va_callado")
        respuestas["Persona2"] = reaccion_json(consecuencia="lo_ignora")
        respuestas["Persona3"] = reaccion_json(consecuencia="reclama")
        _, consola, _ = self.simular(modelo=ModeloPorPersona(respuestas))
        for codigo in ("ni_lo_vio", "se_va_callado", "lo_ignora"):
            self.assertNotIn(codigo, consola.texto)
        for frase in ("Ni lo vio", "Se va callado", "Lo vio y siguió de largo", "Reclama en público"):
            self.assertIn(frase, consola.texto)

    def test_guarda_la_corrida_y_dice_como_releerla(self):
        _, consola, _ = self.simular()
        guardadas = list(self.simulaciones.glob("*.json"))
        self.assertEqual(len(guardadas), 1)
        datos = leer_json(guardadas[0])
        self.assertEqual(datos["grupo"], "g")
        self.assertEqual(len(datos["reacciones"]), 6)
        self.assertEqual(datos["pieza"]["texto"], "Combo 2x1 hoy")
        self.assertIn(f"Guardada como {guardadas[0].stem}", consola.texto)
        self.assertIn("simulacion ver", consola.texto)

    def test_la_pieza_la_imagen_y_el_canal_llegan_al_modelo(self):
        _, _, modelo = self.simular("--visual", "foto del combo en fondo rojo")
        personas = [l for l in modelo.llamadas if "nombre" in l["variables"]]
        self.assertEqual(len(personas), 6)
        self.assertTrue(all("foto del combo en fondo rojo" in l["variables"]["visual"] for l in personas))
        self.assertTrue(all(l["variables"]["pieza"] == "Combo 2x1 hoy" for l in personas))
        self.assertTrue(all(l["variables"]["canal"] == "WhatsApp" for l in personas))

    def test_avisa_de_cada_etapa(self):
        _, consola, _ = self.simular()
        self.assertIn("Leyendo la pieza...", consola.lineas)
        self.assertIn("Simulando a 6 personas, cada una por su cuenta...", consola.lineas)
        self.assertIn("Armando la síntesis...", consola.lineas)

    def test_si_la_pieza_nombra_algo_con_historia_lo_dice(self):
        referencia = {"que": "La Maratón de Boston", "historia": "Hubo un atentado en 2013.", "certeza": "baja", "quien_la_conoce": "Casi todos"}
        modelo = ModeloPorPersona(por_persona(self.grupo), prelectura=lectura(referencias=[referencia]))
        _, consola, _ = self.simular(modelo=modelo)
        self.assertIn("Ojo con lo que nombra la pieza:", consola.texto)
        self.assertIn("La Maratón de Boston: Hubo un atentado en 2013. (no está confirmado)", consola.texto)
        _, sin, _ = self.simular()
        self.assertNotIn("Ojo con lo que nombra", sin.texto)

    def test_las_dudas_de_la_prelectura_quedan_en_el_informe_y_no_llegan_a_las_personas(self):
        duda = "Si el mensaje viene de un canal oficial"
        modelo = ModeloPorPersona(por_persona(self.grupo), prelectura=lectura(dudas=[duda]))
        _, consola, modelo = self.simular("--detalle", modelo=modelo)
        self.assertIn(f"No se sabe: {duda}", consola.texto)
        personas = [l for l in modelo.llamadas if "nombre" in l["variables"]]
        self.assertEqual(len(personas), 6)
        self.assertTrue(all(duda not in str(l["variables"]) for l in personas))

    def test_lo_que_puede_fallar_sin_gastar_falla_antes_de_llamar_al_modelo(self):
        casos = [
            (["simular", str(self.pieza), "--grupo", "g", "--canal", "telegram"], "Canal desconocido"),
            (["simular", str(self.pieza), "--grupo", "no-existe", "--canal", "whatsapp"], "No existe el grupo"),
            (["simular", str(self.pieza.parent / "nada.txt"), "--grupo", "g", "--canal", "whatsapp"], "No encuentro el archivo"),
        ]
        vacia = self.pieza.parent / "vacia.txt"
        vacia.write_text("  \n", encoding="utf-8")
        casos.append((["simular", str(vacia), "--grupo", "g", "--canal", "whatsapp"], "La pieza está vacía"))
        for argv, mensaje in casos:
            codigo, consola, modelo = self.correr(argv)
            self.assertEqual(codigo, 1, mensaje)
            self.assertIn(mensaje, consola.texto)
            self.assertEqual(modelo.llamadas, [], mensaje)
        self.assertEqual(list(self.simulaciones.glob("*.json")) if self.simulaciones.exists() else [], [])

    def test_una_persona_que_falla_no_pierde_la_corrida_y_el_comando_lo_avisa(self):
        respuestas = por_persona(self.grupo)
        respuestas["Persona2"] = [reaccion_json(consecuencia="feliz")] * 2
        respuestas["Persona5"] = [ErrorRespuestaModelo("La respuesta se cortó")]
        codigo, consola, _ = self.simular(modelo=ModeloPorPersona(respuestas))
        self.assertEqual(codigo, 1)
        self.assertIn("No se pudo simular a Persona2", consola.texto)
        self.assertIn("No se pudo simular a Persona5", consola.texto)
        self.assertIn("PERSONA0 —", consola.texto)
        datos = leer_json(next(self.simulaciones.glob("*.json")))
        self.assertEqual(len(datos["reacciones"]), 4)
        self.assertEqual(set(datos["fallas"]), {"Persona2", "Persona5"})

    def test_si_la_prelectura_falla_no_se_simula_ni_se_guarda_nada(self):
        modelo = ModeloPorPersona(por_persona(self.grupo), prelectura=ErrorRespuestaModelo("La respuesta se cortó"))
        codigo, consola, _ = self.simular(modelo=modelo)
        self.assertEqual(codigo, 1)
        self.assertIn("Error: La respuesta se cortó", consola.texto)
        self.assertEqual(len(modelo.llamadas), 1)
        self.assertFalse(self.simulaciones.exists() and list(self.simulaciones.glob("*.json")))

    def test_el_archivo_de_la_pieza_con_marca_de_orden_de_bytes_se_lee_bien(self):
        self.pieza.write_bytes("﻿Combo 2x1 hoy ñandú".encode("utf-8"))
        _, _, modelo = self.simular()
        self.assertEqual(modelo.llamadas[1]["variables"]["pieza"], "Combo 2x1 hoy ñandú")


class TestReleerSimulaciones(PruebaDeSimulacion):
    def test_sin_simulaciones_lo_dice_y_como_crear_una(self):
        codigo, consola, _ = self.correr(["simulacion", "listar"])
        self.assertEqual(codigo, 0)
        self.assertIn("Todavía no hay simulaciones", consola.texto)
        codigo, consola, _ = self.correr(["simulacion", "ver"])
        self.assertEqual(codigo, 1)
        self.assertIn("Todavía no hay simulaciones guardadas", consola.texto)

    def test_ver_muestra_exactamente_lo_que_mostro_simular(self):
        _, consola, _ = self.simular()
        bloque = next(l for l in consola.lineas if l.startswith("Simulación "))
        id_ = bloque.splitlines()[0].removeprefix("Simulación ")
        codigo, releida, _ = self.correr(["simulacion", "ver", id_])
        self.assertEqual(codigo, 0)
        self.assertEqual(releida.lineas, [bloque])

    def test_una_corrida_guardada_antes_de_la_sintesis_se_relee_sin_ella(self):
        self.simular()
        ruta = next(self.simulaciones.glob("*.json"))
        datos = leer_json(ruta)
        del datos["sintesis"]  # así quedaban las corridas de antes de la Tarea 10
        escribir_json(ruta, datos)
        codigo, releida, _ = self.correr(["simulacion", "ver"])
        self.assertEqual(codigo, 0)
        self.assertIn("PERSONA0 —", releida.texto)
        self.assertNotIn("LO QUE VI EN EL GRUPO", releida.texto)

    def test_ver_con_detalle_trae_la_ruta_completa_de_lo_guardado(self):
        self.simular()
        _, releida, _ = self.correr(["simulacion", "ver", "--detalle"])
        self.assertIn("Le llegó: Me llega mientras hago el almuerzo", releida.texto)
        self.assertIn("¿Qué dirían los míos?", releida.texto)

    def test_ver_sin_id_muestra_la_ultima_y_listar_las_ordena(self):
        self.simular()
        self.simular("--visual", "foto del combo")
        codigo, consola, _ = self.correr(["simulacion", "listar"])
        self.assertEqual(codigo, 0)
        self.assertEqual(len(consola.lineas), 2)  # dos corridas, aunque hayan sido en el mismo segundo
        self.assertTrue(all("grupo g · whatsapp · 6 personas" in linea for linea in consola.lineas))
        _, ultima, _ = self.correr(["simulacion", "ver"])
        self.assertIn("Imagen: foto del combo", ultima.texto)

    def test_una_simulacion_que_no_existe_o_con_id_raro_da_error_claro(self):
        for id_, mensaje in (("20260101-000000-nada", "No existe la simulación"), ("../secreto", "inválido")):
            codigo, consola, _ = self.correr(["simulacion", "ver", id_])
            self.assertEqual(codigo, 1)
            self.assertIn(mensaje, consola.texto)


class TestComparar(PruebaDeSimulacion):
    def setUp(self):
        super().setUp()
        self.comparaciones = self.pieza.parent / "comparaciones"
        self.pieza_b = self.pieza.parent / "promo-b.txt"
        self.pieza_b.write_text("Combo 2x1 hoy, solo hasta el domingo", encoding="utf-8")

    def comparar(self, *extra, cambios_en_b=None, modelo=None, **modelo_kw):
        if modelo is None:
            en_a = por_persona(self.grupo)
            respuestas = {n: [r, (cambios_en_b or {}).get(n, r)] for n, r in en_a.items()}
            modelo = ModeloPorPersona(respuestas, **modelo_kw)
        consola = Consola()
        codigo = cli.main(
            ["comparar", str(self.pieza), str(self.pieza_b), "--grupo", "g", "--canal", "whatsapp", *extra],
            modelo=modelo,
            entrada=consola.entrada,
            salida=consola.salida,
            carpeta=self.grupos,
            carpeta_simulaciones=self.simulaciones,
            carpeta_comparaciones=self.comparaciones,
        )
        return codigo, consola, modelo

    def test_de_punta_a_punta_muestra_a_cada_persona_con_las_dos_piezas_la_sintesis_y_el_costo(self):
        codigo, consola, _ = self.comparar()
        self.assertEqual(codigo, 0)
        for i in range(6):
            self.assertIn(f"PERSONA{i} — A: Actúa (compra, responde, comparte) · B: Actúa", consola.texto)
        self.assertIn('  A: "Me quedé pensando. Testimonio de Persona0."', consola.texto)
        self.assertIn('  B: "Me quedé pensando. Testimonio de Persona0."', consola.texto)
        self.assertIn("LO QUE CAMBIÓ ENTRE LAS DOS", consola.texto)
        self.assertIn(SINTESIS_DE_PRUEBA["sintesis"], consola.texto)
        self.assertIn("Costo: 15 llamadas", consola.texto)  # 2 pre-lecturas, 12 personas y la síntesis
        self.assertIn("US$0.4200", consola.texto)
        self.assertNotIn("← cambió", consola.texto)

    def test_marca_solo_a_quien_cambio_y_pasa_la_sintesis_justo_antes_del_costo(self):
        cambio = reaccion_json(consecuencia="desconfia", testimonio="No me cuadra la urgencia. Mejor no pido.")
        _, consola, _ = self.comparar(cambios_en_b={"Persona1": cambio})
        lineas = [l for l in consola.texto.splitlines() if l.startswith("PERSONA")]
        self.assertEqual([("cambió" in l) for l in lineas], [False, True, False, False, False, False])
        self.assertIn('  B: "No me cuadra la urgencia. Mejor no pido."', consola.texto)
        self.assertLess(consola.texto.index("PERSONA5"), consola.texto.index("LO QUE CAMBIÓ ENTRE LAS DOS"))
        self.assertLess(consola.texto.index("LO QUE CAMBIÓ ENTRE LAS DOS"), consola.texto.index("Duración:"))

    def test_las_dos_piezas_usan_las_mismas_personas_y_el_grupo_guardado_no_se_toca(self):
        antes = (self.grupos / "g.json").read_bytes()
        _, _, modelo = self.comparar()
        self.assertEqual((self.grupos / "g.json").read_bytes(), antes)
        relatos = {}
        for llamada in modelo.llamadas:
            v = llamada["variables"]
            if "nombre" in v:
                relatos.setdefault(v["nombre"], set()).add(v["relato"])
        self.assertEqual(len(relatos), 6)
        self.assertTrue(all(len(vistos) == 1 for vistos in relatos.values()))  # la misma persona ante A y ante B
        self.assertEqual(len(modelo.llamadas), 15)  # nada de generar otro grupo

    def test_pide_la_sintesis_una_sola_vez_con_el_modelo_principal(self):
        _, _, modelo = self.comparar()
        sintesis = [l for l in modelo.llamadas if "parejas" in l["variables"]]
        self.assertEqual(len(sintesis), 1)
        self.assertEqual(sintesis[0]["rol"], "principal")

    def test_la_comparacion_queda_guardada_con_las_dos_corridas_y_la_sintesis(self):
        _, consola, _ = self.comparar()
        archivos = list(self.comparaciones.glob("*.json"))
        self.assertEqual(len(archivos), 1)
        datos = leer_json(archivos[0])
        self.assertEqual(datos["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])
        self.assertEqual(len(datos["a"]["reacciones"]), 6)
        self.assertEqual(datos["b"]["pieza"]["texto"], "Combo 2x1 hoy, solo hasta el domingo")
        self.assertIn(archivos[0].name, consola.texto)
        self.assertFalse(self.simulaciones.exists() and list(self.simulaciones.glob("*.json")))  # no ensucia `simulacion listar`

    def test_la_imagen_de_cada_pieza_llega_solo_a_su_pieza(self):
        _, consola, modelo = self.comparar("--visual-a", "foto del combo", "--visual-b", "foto de la caja")
        vistas = {(l["variables"]["pieza"], l["variables"]["visual"]) for l in modelo.llamadas if "nombre" in l["variables"]}
        self.assertEqual(len(vistas), 2)
        self.assertTrue(all(("foto del combo" in v) == (p == "Combo 2x1 hoy") for p, v in vistas))
        self.assertIn("Imagen de la A: foto del combo", consola.texto)
        self.assertIn("Imagen de la B: foto de la caja", consola.texto)

    def test_lo_que_puede_fallar_sin_gastar_falla_antes_de_llamar_al_modelo(self):
        nada = str(self.pieza.parent / "nada.txt")
        casos = [
            ([str(self.pieza), str(self.pieza_b), "--grupo", "g", "--canal", "telegram"], "Canal desconocido"),
            ([str(self.pieza), str(self.pieza_b), "--grupo", "no-existe", "--canal", "whatsapp"], "No existe el grupo"),
            ([nada, str(self.pieza_b), "--grupo", "g", "--canal", "whatsapp"], "No encuentro el archivo"),
            ([str(self.pieza), nada, "--grupo", "g", "--canal", "whatsapp"], "No encuentro el archivo"),
        ]
        for argv, mensaje in casos:
            modelo = ModeloPorPersona(por_persona(self.grupo))
            consola = Consola()
            codigo = cli.main(
                ["comparar", *argv], modelo=modelo, salida=consola.salida, carpeta=self.grupos, carpeta_comparaciones=self.comparaciones
            )
            self.assertEqual(codigo, 1, mensaje)
            self.assertIn(mensaje, consola.texto)
            self.assertEqual(modelo.llamadas, [], mensaje)
        self.assertFalse(self.comparaciones.exists())

    def test_si_la_sintesis_falla_la_comparacion_se_guarda_igual_y_se_avisa(self):
        codigo, consola, _ = self.comparar(modelo=self._modelo(sintesis=ErrorRespuestaModelo("se cortó")))
        self.assertEqual(codigo, 1)
        self.assertIn("No se pudo armar la síntesis: se cortó", consola.texto)
        self.assertNotIn("LO QUE CAMBIÓ ENTRE LAS DOS", consola.texto)
        self.assertEqual(len(list(self.comparaciones.glob("*.json"))), 1)
        self.assertIn("Costo: 15 llamadas", consola.texto)

    def test_una_persona_que_falla_en_una_pieza_no_se_compara_y_el_comando_lo_avisa(self):
        respuestas = {n: [r, r] for n, r in por_persona(self.grupo).items()}
        respuestas["Persona2"] = [respuestas["Persona2"][0], ErrorRespuestaModelo("se cortó"), ErrorRespuestaModelo("se cortó")]
        codigo, consola, _ = self.comparar(modelo=ModeloPorPersona(respuestas))
        self.assertEqual(codigo, 1)
        self.assertIn("No se compara a Persona2: no se pudo simular con la pieza B", consola.texto)
        self.assertNotIn("PERSONA2 — A:", consola.texto)
        self.assertIn("PERSONA3 — A:", consola.texto)

    def _modelo(self, **kw):
        return ModeloPorPersona({n: [r, r] for n, r in por_persona(self.grupo).items()}, **kw)


if __name__ == "__main__":
    unittest.main()
