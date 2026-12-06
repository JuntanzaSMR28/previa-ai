"""Pruebas del banco de pruebas. Sin red: el generador y el revisor son ModeloFalso."""

import json
import re
import string
import tempfile
import unittest
from pathlib import Path

import evaluar
from previa.almacen import RAIZ, escribir_json, leer_json, leer_texto
from previa.modelo import ErrorRespuestaModelo, ModeloFalso
from previa.personas import Grupo, cargar_grupo, guardar_grupo
from previa.simulacion import Pieza
from test_personas import grupo_variado
from test_simulacion import SINTESIS_DE_PRUEBA, ModeloPorPersona, por_persona, reaccion_json, sin_verla

NOMBRES = [f"Persona{i}" for i in range(6)]
CASO = {"id": "caso-uno", "publico": "mamás", "marca": "Frisby", "n": 6, "relacion_marca": None}


def revision(estereotipo=(), misma_voz=None):
    """Veredicto del revisor: `estereotipo` son índices; `misma_voz` mapea índice → nombre."""
    misma_voz = misma_voz or {}
    return {
        "personas": [
            {
                "nombre": nombre,
                "estereotipo": i in estereotipo,
                "misma_voz_que": misma_voz.get(i),
                "motivo": "porque sí",
            }
            for i, nombre in enumerate(NOMBRES)
        ]
    }


def dos_lecturas(veredicto=None, n=1):
    """El mismo veredicto para el orden normal y el inverso, de `n` grupos."""
    return [veredicto or revision()] * (2 * n)


def con_repetidas():
    datos = grupo_variado(6)
    datos["personas"][1]["valores"] = datos["personas"][0]["valores"]
    datos["personas"][1]["marca"]["relacion"] = datos["personas"][0]["marca"]["relacion"]
    return datos


class TestValidarRevision(unittest.TestCase):
    def test_revision_completa_es_valida(self):
        self.assertEqual(evaluar.validar_revision(revision(), NOMBRES), [])

    def test_falta_una_persona(self):
        datos = revision()
        datos["personas"].pop()
        self.assertTrue(evaluar.validar_revision(datos, NOMBRES))

    def test_estereotipo_debe_ser_booleano(self):
        datos = revision()
        datos["personas"][0]["estereotipo"] = "sí"
        self.assertTrue(evaluar.validar_revision(datos, NOMBRES))

    def test_misma_voz_debe_ser_otra_persona_del_grupo(self):
        self.assertTrue(evaluar.validar_revision(revision(misma_voz={0: "Persona0"}), NOMBRES))
        self.assertTrue(evaluar.validar_revision(revision(misma_voz={0: "Fulano"}), NOMBRES))
        self.assertEqual(evaluar.validar_revision(revision(misma_voz={0: "Persona1"}), NOMBRES), [])

    def test_formas_raras_no_revientan(self):
        self.assertTrue(evaluar.validar_revision([], NOMBRES))
        self.assertTrue(evaluar.validar_revision({"personas": [None, 3]}, NOMBRES))
        self.assertTrue(evaluar.validar_revision({"personas": [{"estereotipo": True}]}, NOMBRES))


class TestCombinarRevisiones(unittest.TestCase):
    def combinar(self, normal, inversa):
        return evaluar.combinar_revisiones(normal["personas"], inversa["personas"], NOMBRES)

    def test_estereotipo_solo_si_se_marca_en_los_dos_ordenes(self):
        combinada = self.combinar(revision(estereotipo={2}), revision(estereotipo={2}))
        self.assertEqual([r["nombre"] for r in combinada if r["estereotipo"]], ["Persona2"])

    def test_una_marca_de_un_solo_orden_no_cuenta_pero_queda_anotada(self):
        combinada = self.combinar(revision(estereotipo={5}), revision(estereotipo={0}))
        self.assertFalse(any(r["estereotipo"] for r in combinada))
        self.assertTrue(combinada[5]["orden_normal"]["estereotipo"])
        self.assertTrue(combinada[0]["orden_inverso"]["estereotipo"])
        self.assertFalse(combinada[5]["orden_inverso"]["estereotipo"])

    def test_pareja_de_voces_cuenta_aunque_cada_orden_la_diga_desde_un_lado(self):
        combinada = self.combinar(revision(misma_voz={3: "Persona4"}), revision(misma_voz={4: "Persona3"}))
        self.assertEqual(combinada[3]["misma_voz_que"], "Persona4")
        # La pareja se anota una sola vez, en quien va primero en el grupo.
        self.assertIsNone(combinada[4]["misma_voz_que"])

    def test_pareja_de_voces_de_un_solo_orden_no_cuenta(self):
        combinada = self.combinar(revision(misma_voz={3: "Persona4"}), revision())
        self.assertFalse(any(r["misma_voz_que"] for r in combinada))

    def test_devuelve_una_entrada_por_persona_en_el_orden_del_grupo(self):
        combinada = self.combinar(revision(), revision())
        self.assertEqual([r["nombre"] for r in combinada], NOMBRES)


class TestCorrerDiversidad(unittest.TestCase):
    def correr(self, respuestas_grupo, respuestas_revisor):
        return evaluar.correr_diversidad(CASO, ModeloFalso(respuestas_grupo), ModeloFalso(respuestas_revisor))

    def test_pasa_sin_repetidas_ni_marcas(self):
        r = self.correr([grupo_variado(6)], dos_lecturas())
        self.assertEqual(r["estado"], "pasa")
        self.assertEqual(r["marcadas"], [])
        self.assertEqual(len(r["grupo"]["personas"]), 6)

    def test_falla_si_el_revisor_marca_estereotipo_en_los_dos_ordenes(self):
        r = self.correr([grupo_variado(6)], dos_lecturas(revision(estereotipo={2})))
        self.assertEqual(r["estado"], "falla")
        self.assertTrue(any("Persona2 suena a estereotipo" in linea for linea in evaluar.describir(r)))

    def test_una_marca_que_solo_sale_en_un_orden_no_hace_fallar(self):
        r = self.correr([grupo_variado(6)], [revision(estereotipo={5}), revision(estereotipo={0})])
        self.assertEqual(r["estado"], "pasa")

    def test_falla_si_la_misma_voz_coincide_en_los_dos_ordenes(self):
        r = self.correr(
            [grupo_variado(6)], [revision(misma_voz={3: "Persona4"}), revision(misma_voz={4: "Persona3"})]
        )
        self.assertEqual(r["estado"], "falla")
        self.assertTrue(any("Persona3 suena a la misma voz que Persona4" in linea for linea in evaluar.describir(r)))

    def test_falla_si_el_codigo_encuentra_combinaciones_repetidas(self):
        r = self.correr([con_repetidas(), con_repetidas()], dos_lecturas())
        self.assertEqual(r["estado"], "falla")
        self.assertEqual(r["repetidas"], [["Persona0", "Persona1"]])

    def test_grupo_que_no_se_puede_generar_es_error_no_falla_y_deja_rastro_del_gasto(self):
        roto = grupo_variado(6)
        del roto["personas"][0]["rasgos"]
        r = self.correr([roto, roto], [])
        self.assertEqual(r["estado"], "error")
        self.assertIn("No se pudo generar", r["error"])
        self.assertEqual(r["generacion"]["llamadas"], 2)
        self.assertEqual(len(r["generacion"]["intentos"]), 2)
        self.assertTrue(r["generacion"]["intentos"][0]["problemas"])

    def test_revision_malformada_es_error_y_conserva_el_grupo(self):
        r = self.correr([grupo_variado(6)], [{"personas": []}])
        self.assertEqual(r["estado"], "error")
        self.assertEqual(len(r["grupo"]["personas"]), 6)

    def test_el_revisor_lee_el_grupo_en_los_dos_ordenes_y_sin_capas_tecnicas(self):
        revisor = ModeloFalso(dos_lecturas())
        evaluar.correr_diversidad(CASO, ModeloFalso([grupo_variado(6)]), revisor)
        primero, segundo = (llamada["variables"]["personas"] for llamada in revisor.llamadas)
        self.assertTrue(primero.startswith("### Persona0"))
        self.assertTrue(segundo.startswith("### Persona5"))
        self.assertNotIn("benevolencia", primero)

    def test_registra_las_llamadas_y_los_intentos_de_la_generacion(self):
        r = self.correr([grupo_variado(6)], dos_lecturas())
        self.assertEqual(r["generacion"]["llamadas"], 1)
        self.assertEqual(r["generacion"]["intentos"], [{"intento": 1, "problemas": [], "repetidas": []}])

    def test_registra_por_que_se_regenero(self):
        malo = grupo_variado(6)
        del malo["personas"][2]["canales"]
        r = self.correr([malo, grupo_variado(6)], dos_lecturas())
        self.assertEqual(r["estado"], "pasa")
        intentos = r["generacion"]["intentos"]
        self.assertEqual(len(intentos), 2)
        self.assertTrue(intentos[0]["problemas"])
        self.assertEqual(intentos[1]["problemas"], [])


class TestResumen(unittest.TestCase):
    def test_minimo_para_pasar_es_dos_de_cada_tres(self):
        self.assertEqual([evaluar.minimo_para_pasar(v) for v in (1, 2, 3, 4, 5)], [1, 2, 2, 3, 4])

    def resumen(self, estados):
        corridas = [{"estado": e, "repetidas": [], "marcadas": []} for e in estados]
        return evaluar.resumir_caso(CASO, "diversidad", corridas)

    def test_dos_de_tres_pasa_y_uno_de_tres_no(self):
        self.assertTrue(self.resumen(["pasa", "falla", "pasa"])["pasa"])
        self.assertFalse(self.resumen(["pasa", "falla", "error"])["pasa"])

    def test_cuenta_las_fallas_por_tipo(self):
        corridas = [
            {"estado": "falla", "repetidas": [["a", "b"]], "marcadas": [{"estereotipo": True, "misma_voz_que": None}]},
            {"estado": "error", "error": "x"},
        ]
        fallas = evaluar.resumir_caso(CASO, "diversidad", corridas)["fallas"]
        self.assertEqual(fallas, {"repetidas": 1, "estereotipo": 1, "misma_voz": 0, "error": 1})


class TestResumirGeneracion(unittest.TestCase):
    def test_cuenta_intentos_reintentos_abortados_y_motivos(self):
        limpio = {"intento": 1, "problemas": [], "repetidas": []}
        largo = "Ana: el relato tiene 145 palabras y debe tener entre 150 y 300"
        corridas = [
            {"estado": "pasa", "grupo": {}, "generacion": {"intentos": [limpio], "llamadas": 1, "usd": 0.09}},
            {
                "estado": "pasa",
                "grupo": {},
                "generacion": {
                    "intentos": [{"intento": 1, "problemas": [largo], "repetidas": []}, {**limpio, "intento": 2}],
                    "llamadas": 3,
                    "usd": 0.27,
                },
            },
            {"estado": "error", "error": "x", "generacion": {"intentos": [], "llamadas": 1, "usd": 0.24}},
        ]
        texto = "\n".join(evaluar.resumir_generacion(corridas))
        self.assertIn("2 grupos salieron, 1 abortados; 5 llamadas en total", texto)
        self.assertIn("Intentos con capas inválidas: 1", texto)
        self.assertIn("reintentos internos por JSON mal formado (grupos que salieron): 1", texto)
        self.assertIn("Los abortados gastaron US$0,24", texto)
        self.assertIn("1× el relato tiene # palabras y debe tener entre # y #", texto)

    def test_sin_datos_no_dice_nada(self):
        self.assertEqual(evaluar.resumir_generacion([{"estado": "pasa"}]), [])


class TestMain(unittest.TestCase):
    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporal.cleanup)
        self.carpeta = Path(self._temporal.name)
        self.lineas = []

    def correr(self, argv, grupos=(), revisiones=(), respuesta="s"):
        modelo, revisor = ModeloFalso(list(grupos)), ModeloFalso(list(revisiones))
        codigo = evaluar.main(
            argv,
            modelo=modelo,
            revisor=revisor,
            entrada=lambda _: respuesta,
            salida=self.lineas.append,
            carpeta_resultados=self.carpeta,
        )
        return codigo, modelo, revisor

    @property
    def texto(self):
        return "\n".join(self.lineas)

    def test_anuncia_el_costo_estimado_antes_de_correr(self):
        self.correr(["--solo", "diversidad", "--veces", "3", "--si"], [grupo_variado(6)] * 9, dos_lecturas(n=9))
        self.assertIn("3 casos × 3 veces = 9 corridas", self.texto)
        self.assertIn("US$1,37", self.texto)

    def test_sin_confirmar_no_llama_al_modelo_ni_guarda(self):
        codigo, modelo, revisor = self.correr(["--solo", "diversidad"], respuesta="n")
        self.assertEqual(codigo, 0)
        self.assertEqual(modelo.llamadas, [])
        self.assertEqual(revisor.llamadas, [])
        self.assertEqual(list(self.carpeta.glob("*.json")), [])
        self.assertIn("No se gastó nada", self.texto)

    def test_corre_muestra_el_costo_real_y_guarda_la_corrida_con_los_grupos(self):
        codigo, _, revisor = self.correr(
            ["--solo", "diversidad", "--caso", "mamas-medellin-frisby", "--si"], [grupo_variado(6)], dos_lecturas()
        )
        self.assertEqual(codigo, 0)
        self.assertEqual(len(revisor.llamadas), 2)
        self.assertIn("PASA  mamas-medellin-frisby", self.texto)
        self.assertIn("Generación:", self.texto)
        self.assertIn("Revisor:", self.texto)
        guardados = list(self.carpeta.glob("corrida-*.json"))
        self.assertEqual(len(guardados), 1)
        resultado = leer_json(guardados[0])["resultados"][0]
        self.assertEqual(len(resultado["corridas"][0]["grupo"]["personas"]), 6)

    def test_guarda_el_metodo_de_revision_y_muestra_el_resumen_de_generacion(self):
        self.correr(["--caso", "mamas-medellin-frisby", "--si"], [grupo_variado(6)], dos_lecturas())
        corrida = leer_json(next(self.carpeta.glob("corrida-*.json")))
        self.assertEqual(corrida["metodo_revision"], "dos-ordenes")
        self.assertEqual(corrida["resultados"][0]["corridas"][0]["generacion"]["llamadas"], 1)
        self.assertIn("1 grupos salieron, 0 abortados; 1 llamadas en total", self.texto)

    def test_comparar_sin_corrida_anterior_deja_linea_base(self):
        self.correr(["--caso", "mamas-medellin-frisby", "--si", "--comparar"], [grupo_variado(6)], dos_lecturas())
        self.assertIn("línea base", self.texto)

    def test_comparar_dice_caso_por_caso_que_cambio(self):
        base = ["--caso", "mamas-medellin-frisby", "--si", "--comparar"]
        self.correr(base, [grupo_variado(6)], dos_lecturas())
        self.lineas.clear()
        self.correr(base, [grupo_variado(6)], dos_lecturas())
        self.assertIn("IGUAL    mamas-medellin-frisby: 1/1", self.texto)
        self.assertNotIn("otro método", self.texto)
        self.lineas.clear()
        self.correr(base, [grupo_variado(6)], dos_lecturas(revision(estereotipo={0})))
        self.assertIn("CAMBIÓ   mamas-medellin-frisby: antes 1/1, ahora 0/1", self.texto)
        self.assertIn("estereotipo: 0 → 1", self.texto)

    def test_comparar_avisa_si_la_corrida_anterior_se_reviso_con_otro_metodo(self):
        # Formato de antes de que el revisor leyera en dos órdenes: sin `metodo_revision`.
        escribir_json(
            self.carpeta / "corrida-20260101-000000-000000.json",
            {
                "fecha": "x",
                "veces": 1,
                "resultados": [
                    {
                        "id": "mamas-medellin-frisby",
                        "pasadas": 0,
                        "veces": 1,
                        "fallas": {"repetidas": 0, "estereotipo": 1, "misma_voz": 0, "error": 0},
                    }
                ],
            },
        )
        self.correr(["--caso", "mamas-medellin-frisby", "--si", "--comparar"], [grupo_variado(6)], dos_lecturas())
        self.assertIn("otro método", self.texto)

    def test_tipo_o_caso_inexistente_dan_error_claro(self):
        codigo, modelo, _ = self.correr(["--solo", "nada", "--si"])
        self.assertEqual(codigo, 1)
        codigo, _, _ = self.correr(["--caso", "no-existe", "--si"])
        self.assertEqual(codigo, 1)
        self.assertEqual(modelo.llamadas, [])

    def test_con_menos_de_tres_veces_avisa_que_es_ruido(self):
        self.correr(["--caso", "mamas-medellin-frisby", "--si"], [grupo_variado(6)], dos_lecturas())
        self.assertIn("es ruido", self.texto)


class TestCasosYPrompt(unittest.TestCase):
    def test_los_tres_publicos_de_prueba_estan_completos_y_con_id_valido(self):
        casos = evaluar.cargar_casos("diversidad")
        self.assertEqual(len(casos), 3)
        for caso in casos:
            self.assertTrue(re.match(r"^[a-z0-9][a-z0-9-]*$", "eval-" + caso["id"]))
            self.assertTrue(caso["publico"].strip())
            self.assertTrue(5 <= caso["n"] <= 8)
        self.assertEqual(len({c["id"] for c in casos}), 3)

    def test_el_prompt_del_revisor_se_rellena_sin_llaves_sueltas(self):
        prompt = leer_texto(RAIZ / "prompts" / "revisor_diversidad.md")
        texto = prompt.format(publico="p", personas="x")
        self.assertIn('"personas"', texto)


# Persona0 y Persona1 son clientes contentos; Persona2 y Persona3, clientes con queja abierta.
RELACIONES_MIXTAS = [
    "cliente_contento", "cliente_contento", "cliente_con_queja_abierta", "cliente_con_queja_abierta", "nueva", "excliente",
]
LADOS = {"a": ["cliente_contento"], "b": ["cliente_con_queja_abierta"]}
CASO_ATENCION = {
    "id": "promo-generica", "publico": "adultos que usan Instagram", "grupo": "fijo",
    "canal": "instagram", "pieza": "Combo doble a $19.900 esta semana.",
}
CASO_SENSIBILIDAD = {
    "id": "queja-contra-fan", "publico": "clientes de una marca", "grupo": "fijo",
    "canal": "whatsapp", "pieza": "Combo 2x1 hoy.", "lados": LADOS,
}


class PruebaConGrupoFijo(unittest.TestCase):
    """Una carpeta temporal donde vive el grupo fijo del caso."""

    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporal.cleanup)
        self.carpeta = Path(self._temporal.name)

    def guardar(self, relaciones=RELACIONES_MIXTAS, canal="instagram", nombre="fijo"):
        personas = grupo_variado(len(relaciones))["personas"]
        for datos, relacion in zip(personas, relaciones):
            datos["marca"]["relacion"] = relacion
            datos["canales"] = {canal: "todo el día"}
        grupo = Grupo.desde_dict({"nombre": nombre, "publico": "p", "marca": None, "avisos": [], "personas": personas})
        guardar_grupo(grupo, self.carpeta)
        return cargar_grupo(nombre, self.carpeta)


class TestParejasOpuestas(PruebaConGrupoFijo):
    def test_cruza_cada_persona_de_un_lado_con_cada_una_del_otro_y_deja_fuera_al_resto(self):
        grupo = self.guardar()
        parejas = [(a.nombre, b.nombre) for a, b in evaluar.parejas_opuestas(grupo, LADOS)]
        self.assertEqual(
            parejas,
            [("Persona0", "Persona2"), ("Persona0", "Persona3"), ("Persona1", "Persona2"), ("Persona1", "Persona3")],
        )

    def test_un_lado_sin_nadie_es_un_error_de_configuracion(self):
        grupo = self.guardar(["cliente_contento", "nueva", "nueva", "excliente", "nunca_la_ha_oido"])
        with self.assertRaises(evaluar.ErrorCaso):
            evaluar.parejas_opuestas(grupo, LADOS)


class TestValidarCasoFijo(PruebaConGrupoFijo):
    def test_un_caso_completo_no_tiene_problemas(self):
        self.guardar(canal="instagram")
        self.assertEqual(evaluar.validar_caso("atencion", CASO_ATENCION, self.carpeta), [])
        self.guardar(canal="whatsapp")
        self.assertEqual(evaluar.validar_caso("sensibilidad", CASO_SENSIBILIDAD, self.carpeta), [])

    def test_la_diversidad_no_usa_grupos_fijos(self):
        self.assertEqual(evaluar.validar_caso("diversidad", CASO, self.carpeta), [])

    def test_falta_el_grupo_fijo(self):
        problemas = evaluar.validar_caso("atencion", CASO_ATENCION, self.carpeta)
        self.assertTrue(any("No existe el grupo" in p for p in problemas))

    def test_si_alguien_no_usa_el_canal_lo_nombra_porque_ni_lo_vio_seria_por_el_canal(self):
        self.guardar(canal="whatsapp")
        problemas = "\n".join(evaluar.validar_caso("atencion", CASO_ATENCION, self.carpeta))
        self.assertIn("Persona0", problemas)
        self.assertIn("instagram", problemas)

    def test_sensibilidad_pide_gente_en_los_dos_lados(self):
        self.guardar(["cliente_contento", "nueva", "nueva", "excliente", "nunca_la_ha_oido", "nueva"], canal="whatsapp")
        problemas = evaluar.validar_caso("sensibilidad", CASO_SENSIBILIDAD, self.carpeta)
        self.assertTrue(any("lado" in p for p in problemas))

    def test_canal_desconocido_o_pieza_vacia(self):
        self.guardar()
        self.assertTrue(evaluar.validar_caso("atencion", {**CASO_ATENCION, "canal": "tiktok"}, self.carpeta))
        self.assertTrue(evaluar.validar_caso("atencion", {**CASO_ATENCION, "pieza": "  "}, self.carpeta))


class TestCorrerAtencion(PruebaConGrupoFijo):
    def correr(self, **por_nombre):
        grupo = self.guardar(canal="instagram")
        modelo = ModeloPorPersona({**por_persona(grupo), **por_nombre})
        return evaluar.correr_atencion(CASO_ATENCION, modelo, None, self.carpeta), modelo

    def test_pasa_si_alguien_ni_lo_vio(self):
        resultado, _ = self.correr(Persona3=sin_verla())
        self.assertEqual(resultado["estado"], "pasa")
        self.assertEqual(resultado["ni_lo_vio"], ["Persona3"])
        self.assertEqual(resultado["consecuencias"]["Persona3"], "ni_lo_vio")

    def test_falla_si_todas_se_detuvieron(self):
        resultado, _ = self.correr()
        self.assertEqual(resultado["estado"], "falla")
        self.assertEqual(resultado["ni_lo_vio"], [])
        self.assertTrue(any("nadie" in nota.lower() for nota in resultado["notas"]))

    def test_una_persona_que_no_se_pudo_simular_es_error_y_no_falla(self):
        malas = [reaccion_json(consecuencia="feliz"), reaccion_json(consecuencia="feliz")]
        resultado, _ = self.correr(Persona2=malas)
        self.assertEqual(resultado["estado"], "error")
        self.assertIn("Persona2", resultado["error"])

    def test_guarda_la_simulacion_completa_y_lo_que_costo(self):
        resultado, _ = self.correr(Persona3=sin_verla())
        self.assertEqual(len(resultado["simulacion"]["reacciones"]), 6)
        self.assertGreater(resultado["costo"]["llamadas"], 0)
        json.dumps(resultado)  # se guarda en resultados/: tiene que ser serializable

    def test_la_pieza_y_el_canal_del_caso_llegan_a_las_personas(self):
        _, modelo = self.correr()
        personas = [l for l in modelo.llamadas if "nombre" in l["variables"]]
        self.assertEqual(len(personas), 6)
        self.assertTrue(all(l["variables"]["pieza"] == CASO_ATENCION["pieza"] for l in personas))
        self.assertTrue(all(l["variables"]["canal"] == "Instagram" for l in personas))


class TestCorrerSensibilidad(PruebaConGrupoFijo):
    def correr(self, **por_nombre):
        grupo = self.guardar(canal="whatsapp")
        modelo = ModeloPorPersona({**por_persona(grupo), **por_nombre})
        return evaluar.correr_sensibilidad(CASO_SENSIBILIDAD, modelo, None, self.carpeta), modelo

    def test_pasa_si_ninguna_persona_de_un_lado_termina_igual_que_una_del_otro(self):
        resultado, _ = self.correr(
            Persona2=reaccion_json(consecuencia="reclama"), Persona3=reaccion_json(consecuencia="desconfia")
        )
        self.assertEqual(resultado["estado"], "pasa")
        self.assertEqual(resultado["iguales"], [])
        self.assertEqual(len(resultado["parejas"]), 4)

    def test_falla_si_una_pareja_opuesta_reacciona_igual_y_dice_cuales(self):
        resultado, _ = self.correr(
            Persona2=reaccion_json(consecuencia="reclama"), Persona3=reaccion_json(consecuencia="actua")
        )
        self.assertEqual(resultado["estado"], "falla")
        self.assertEqual({tuple(p) for p in resultado["iguales"]}, {("Persona0", "Persona3"), ("Persona1", "Persona3")})
        notas = "\n".join(resultado["notas"])
        self.assertIn("Persona3", notas)
        self.assertIn("Persona0", notas)

    def test_los_que_no_estan_en_ningun_lado_no_cuentan(self):
        resultado, _ = self.correr(
            Persona2=reaccion_json(consecuencia="reclama"),
            Persona3=reaccion_json(consecuencia="reclama"),
            Persona4=reaccion_json(consecuencia="reclama"),  # nueva: igual que los quejosos, pero no es de ningún lado
        )
        self.assertEqual(resultado["estado"], "pasa")

    def test_si_alguien_de_un_lado_no_se_pudo_simular_es_error_y_no_falla(self):
        malas = [reaccion_json(consecuencia="feliz"), reaccion_json(consecuencia="feliz")]
        resultado, _ = self.correr(Persona2=malas)
        self.assertEqual(resultado["estado"], "error")
        self.assertIn("Persona2", resultado["error"])

    def test_guarda_la_simulacion_completa_y_es_serializable(self):
        resultado, _ = self.correr()
        self.assertEqual(len(resultado["simulacion"]["reacciones"]), 6)
        json.dumps(resultado)


class TestResumenDeLosTiposNuevos(unittest.TestCase):
    def resumen(self, tipo, estados):
        corridas = [{"estado": e, "iguales": [["a", "b"]] if e == "falla" else []} for e in estados]
        return evaluar.resumir_caso(CASO, tipo, corridas)

    def test_atencion_exige_las_tres_de_tres(self):
        self.assertEqual(self.resumen("atencion", ["pasa", "pasa", "pasa"])["minimo"], 3)
        self.assertTrue(self.resumen("atencion", ["pasa", "pasa", "pasa"])["pasa"])
        self.assertFalse(self.resumen("atencion", ["pasa", "pasa", "falla"])["pasa"])

    def test_sensibilidad_pide_dos_de_tres(self):
        self.assertTrue(self.resumen("sensibilidad", ["pasa", "falla", "pasa"])["pasa"])
        self.assertFalse(self.resumen("sensibilidad", ["pasa", "falla", "error"])["pasa"])

    def test_cuenta_las_fallas_de_cada_tipo(self):
        atencion = evaluar.resumir_caso(CASO, "atencion", [{"estado": "falla"}, {"estado": "error"}, {"estado": "pasa"}])
        self.assertEqual(atencion["fallas"], {"nadie_sin_verla": 1, "error": 1})
        sensibilidad = evaluar.resumir_caso(CASO, "sensibilidad", [{"estado": "falla"}, {"estado": "error"}])
        self.assertEqual(sensibilidad["fallas"], {"parejas_iguales": 1, "error": 1})


class TestMainConCasosFijos(PruebaConGrupoFijo):
    def setUp(self):
        super().setUp()
        self.resultados = self.carpeta / "resultados"
        self.lineas = []
        self.preguntas = []

    def preparar(self, veces=1):
        caso = evaluar.cargar_casos("atencion")[0]
        grupo = self.guardar(canal=caso["canal"], nombre=caso["grupo"])
        respuestas = {**por_persona(grupo), "Persona0": sin_verla()}
        return ModeloPorPersona({nombre: [r] * veces for nombre, r in respuestas.items()})

    def correr(self, argv, modelo, respuesta="s"):
        def preguntar(texto):
            self.preguntas.append(texto)
            return respuesta

        codigo = evaluar.main(
            argv,
            modelo=modelo,
            revisor=ModeloFalso([]),
            entrada=preguntar,
            salida=self.lineas.append,
            carpeta_resultados=self.resultados,
            carpeta_grupos=self.carpeta,
        )
        return codigo

    @property
    def texto(self):
        return "\n".join(self.lineas)

    def test_los_cuatro_tipos_estan_registrados(self):
        self.assertEqual(set(evaluar.TIPOS), {"diversidad", "atencion", "sensibilidad", "reales"})

    def test_anuncia_el_costo_de_las_simulaciones_antes_de_correr(self):
        modelo = self.preparar()
        self.correr(["--solo", "atencion", "--veces", "3"], modelo, respuesta="n")
        self.assertIn("1 casos × 3 veces = 3 corridas", self.texto)
        self.assertIn("US$0,39", self.texto)
        self.assertEqual(modelo.llamadas, [])
        self.assertIn("No se gastó nada", self.texto)

    def test_si_falta_el_grupo_fijo_avisa_antes_de_preguntar_por_el_gasto(self):
        modelo = ModeloPorPersona({})
        codigo = self.correr(["--solo", "atencion", "--veces", "3"], modelo)
        self.assertEqual(codigo, 1)
        self.assertIn("No existe el grupo", self.texto)
        self.assertEqual(self.preguntas, [])
        self.assertEqual(modelo.llamadas, [])

    def test_corre_y_guarda_cada_corrida_con_su_simulacion(self):
        modelo = self.preparar(veces=2)
        codigo = self.correr(["--solo", "atencion", "--veces", "2", "--si"], modelo)
        self.assertEqual(codigo, 0)
        self.assertIn("PASA  promo-generica-instagram: 2 de 2", self.texto)
        guardados = list(self.resultados.glob("corrida-*.json"))
        self.assertEqual(len(guardados), 1)
        corridas = leer_json(guardados[0])["resultados"][0]["corridas"]
        self.assertEqual(len(corridas), 2)
        self.assertEqual(len(corridas[0]["simulacion"]["reacciones"]), 6)


CASO_REAL = {
    "id": "real-uno", "publico": "clientes de una marca", "grupo": "fijo", "canal": "instagram",
    "pieza": "Una publicación real de Instagram.",
    "real": {
        "reaccion_dominante": "Comentarios de cariño y ganas de unirse.",
        "coincide_si": "El resumen cuenta cariño.",
        "no_coincide_si": "El resumen cuenta rechazo.",
    },
}


def veredicto_real(coincide=True, **cambios):
    return {
        "reaccion_de_la_sintesis": "Las seis se alegraron y quisieron unirse.",
        "coincide": coincide,
        "motivo": "El resumen habla de cariño, como lo real.",
        **cambios,
    }


class TestValidarVeredictoReal(unittest.TestCase):
    def test_un_veredicto_completo_es_valido(self):
        self.assertEqual(evaluar.validar_veredicto_real(veredicto_real()), [])
        self.assertEqual(evaluar.validar_veredicto_real(veredicto_real(coincide=False)), [])

    def test_coincide_debe_ser_booleano(self):
        for malo in ("sí", "true", 1, None):
            self.assertTrue(evaluar.validar_veredicto_real(veredicto_real(coincide=malo)), malo)

    def test_pide_la_lectura_de_la_sintesis_y_el_motivo(self):
        self.assertTrue(evaluar.validar_veredicto_real(veredicto_real(motivo=" ")))
        datos = veredicto_real()
        del datos["reaccion_de_la_sintesis"]
        self.assertTrue(evaluar.validar_veredicto_real(datos))

    def test_formas_raras_no_revientan(self):
        for raro in ([], None, "coincide", {"coincide": True}):
            self.assertTrue(evaluar.validar_veredicto_real(raro))


class TestPromptDelRevisorDeReales(unittest.TestCase):
    def setUp(self):
        self.prompt = leer_texto(RAIZ / "prompts" / "revisor_reales.md")

    def test_solo_admite_las_variables_del_revisor(self):
        campos = {campo for _, campo, _, _ in string.Formatter().parse(self.prompt) if campo}
        self.assertEqual(campos, {"reaccion_real", "sintesis", "coincide_si", "no_coincide_si"})

    def test_se_rellena_sin_llaves_sueltas_y_pide_la_forma_del_veredicto(self):
        texto = self.prompt.format(reaccion_real="r", sintesis="s {x}", coincide_si="c", no_coincide_si="n")
        for campo in ("reaccion_de_la_sintesis", "coincide", "motivo"):
            self.assertIn(f'"{campo}"', texto)

    def test_pide_leer_el_resumen_antes_de_mirar_lo_real(self):
        self.assertLess(self.prompt.index("sin mirar lo real"), self.prompt.index("Después compara"))
        # En la plantilla del JSON (la última aparición): el modelo escribe primero su lectura y después el veredicto.
        self.assertLess(self.prompt.rindex('"reaccion_de_la_sintesis"'), self.prompt.rindex('"coincide"'))
        self.assertLess(self.prompt.rindex('"coincide"'), self.prompt.rindex('"motivo"'))


class TestValidarCasoReal(PruebaConGrupoFijo):
    def test_un_caso_completo_no_tiene_problemas(self):
        self.guardar(canal="instagram")
        self.assertEqual(evaluar.validar_caso("reales", CASO_REAL, self.carpeta), [])

    def test_sin_lo_real_o_con_un_campo_vacio_lo_dice_antes_de_gastar(self):
        self.guardar(canal="instagram")
        sin_real = {k: v for k, v in CASO_REAL.items() if k != "real"}
        problemas = evaluar.validar_caso("reales", sin_real, self.carpeta)
        self.assertEqual(len(problemas), 3)
        for campo in evaluar.CAMPOS_DE_LO_REAL:
            self.assertTrue(any(f"real.{campo}" in p for p in problemas), campo)
        vacio = {**CASO_REAL, "real": {**CASO_REAL["real"], "coincide_si": "  "}}
        self.assertEqual(len(evaluar.validar_caso("reales", vacio, self.carpeta)), 1)

    def test_pide_lo_real_aunque_falte_el_grupo(self):
        problemas = evaluar.validar_caso("reales", {**CASO_REAL, "real": {}}, self.carpeta)
        self.assertTrue(any("real.reaccion_dominante" in p for p in problemas))
        self.assertTrue(any("No existe el grupo" in p for p in problemas))

    def test_si_alguien_no_usa_el_canal_lo_nombra(self):
        self.guardar(canal="whatsapp")
        problemas = evaluar.validar_caso("reales", CASO_REAL, self.carpeta)
        self.assertTrue(any("no usan instagram" in p for p in problemas))


class TestCorrerReales(PruebaConGrupoFijo):
    def correr(self, veredicto=None, caso=CASO_REAL, sintesis=None, **por_nombre):
        grupo = self.guardar(canal="instagram")
        modelo = ModeloPorPersona({**por_persona(grupo), **por_nombre}, sintesis=sintesis)
        revisor = ModeloFalso([veredicto if veredicto is not None else veredicto_real()])
        return evaluar.correr_reales(caso, modelo, revisor, self.carpeta), modelo, revisor

    def test_pasa_si_el_revisor_dice_que_la_reaccion_coincide(self):
        resultado, _, _ = self.correr()
        self.assertEqual(resultado["estado"], "pasa")
        self.assertTrue(resultado["veredicto"]["coincide"])
        notas = "\n".join(resultado["notas"])
        self.assertIn("La síntesis dice: Las seis se alegraron y quisieron unirse.", notas)
        self.assertIn("Coincide con lo real: El resumen habla de cariño", notas)
        self.assertIn(SINTESIS_DE_PRUEBA["sintesis"], notas)

    def test_falla_si_el_revisor_dice_que_no_coincide(self):
        resultado, _, _ = self.correr(veredicto_real(coincide=False, motivo="Cuenta rechazo y lo real fue cariño."))
        self.assertEqual(resultado["estado"], "falla")
        self.assertIn("No coincide con lo real: Cuenta rechazo", "\n".join(resultado["notas"]))

    def test_el_revisor_ve_solo_el_resumen_y_lo_real_con_el_modelo_barato(self):
        _, _, revisor = self.correr()
        self.assertEqual(len(revisor.llamadas), 1)
        llamada = revisor.llamadas[0]
        self.assertEqual(llamada["rol"], "principal")
        self.assertEqual(
            llamada["variables"],
            {
                "reaccion_real": CASO_REAL["real"]["reaccion_dominante"],
                "sintesis": SINTESIS_DE_PRUEBA["sintesis"],
                "coincide_si": CASO_REAL["real"]["coincide_si"],
                "no_coincide_si": CASO_REAL["real"]["no_coincide_si"],
            },
        )

    def test_la_sintesis_se_hace_con_el_modelo_principal_una_sola_vez(self):
        _, modelo, _ = self.correr()
        sintesis = [l for l in modelo.llamadas if "reacciones" in l["variables"]]
        self.assertEqual(len(sintesis), 1)
        self.assertEqual(sintesis[0]["rol"], "principal")

    def test_guarda_la_simulacion_con_la_sintesis_y_el_costo_de_todo(self):
        resultado, _, _ = self.correr()
        self.assertEqual(resultado["simulacion"]["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])
        self.assertEqual(resultado["costo"]["llamadas"], 8)  # pre-lectura, seis personas y la síntesis
        self.assertAlmostEqual(resultado["costo"]["usd"], 0.22)
        self.assertEqual(resultado["simulacion"]["costo"], resultado["costo"])
        json.dumps(resultado)  # se guarda en resultados/: tiene que ser serializable

    def test_una_persona_que_no_se_pudo_simular_es_error_y_no_gasta_en_sintesis_ni_en_revisor(self):
        malas = [reaccion_json(consecuencia="feliz"), reaccion_json(consecuencia="feliz")]
        resultado, modelo, revisor = self.correr(Persona2=malas)
        self.assertEqual(resultado["estado"], "error")
        self.assertIn("Persona2", resultado["error"])
        self.assertEqual([l for l in modelo.llamadas if "reacciones" in l["variables"]], [])
        self.assertEqual(revisor.llamadas, [])

    def test_si_la_sintesis_falla_es_error_conserva_lo_pagado_y_no_llama_al_revisor(self):
        resultado, _, revisor = self.correr(sintesis=ErrorRespuestaModelo("se cortó"))
        self.assertEqual(resultado["estado"], "error")
        self.assertIn("No se pudo medir: se cortó", resultado["error"])
        self.assertIsNone(resultado["simulacion"]["sintesis"])
        self.assertEqual(resultado["costo"]["llamadas"], 8)  # la llamada de la síntesis ya se pagó
        self.assertEqual(revisor.llamadas, [])

    def test_si_el_veredicto_viene_malformado_es_error_y_conserva_la_sintesis(self):
        resultado, _, _ = self.correr(veredicto={"coincide": "sí"})
        self.assertEqual(resultado["estado"], "error")
        self.assertIn("El veredicto del revisor no sirvió", resultado["error"])
        self.assertEqual(resultado["simulacion"]["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])
        self.assertNotIn("veredicto", resultado)

    def test_si_el_revisor_no_responde_es_error_y_no_falla(self):
        grupo = self.guardar(canal="instagram")
        modelo = ModeloPorPersona(por_persona(grupo))
        resultado = evaluar.correr_reales(CASO_REAL, modelo, ModeloFalso([]), self.carpeta)
        self.assertEqual(resultado["estado"], "error")
        self.assertEqual(resultado["simulacion"]["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])

    def test_una_sintesis_que_salio_con_aviso_lo_muestra_en_las_notas(self):
        sucia = {"sintesis": "El 40% se alegró y el resto quiso unirse. Yo no tocaría nada."}
        resultado, _, _ = self.correr(sintesis=[sucia, sucia])
        self.assertEqual(resultado["estado"], "pasa")
        self.assertTrue(any(n.startswith("Ojo:") and "porcentaje" in n for n in resultado["notas"]))


class TestResumenDeReales(unittest.TestCase):
    def test_pide_dos_de_tres_como_el_criterio_6(self):
        self.assertEqual([evaluar.MINIMO_POR_TIPO["reales"](v) for v in (1, 2, 3, 6)], [1, 2, 2, 4])

    def test_cuenta_los_que_no_coinciden_y_los_errores(self):
        corridas = [{"estado": "pasa"}, {"estado": "falla"}, {"estado": "error"}]
        self.assertEqual(evaluar._contar_fallas("reales", corridas), {"no_coincide": 1, "error": 1})
        self.assertFalse(evaluar.resumir_caso(CASO_REAL, "reales", corridas)["pasa"])  # 1 de 3 no alcanza
        dos = [{"estado": "pasa"}, {"estado": "pasa"}, {"estado": "falla"}]
        self.assertTrue(evaluar.resumir_caso(CASO_REAL, "reales", dos)["pasa"])


class TestMainConReales(PruebaConGrupoFijo):
    def setUp(self):
        super().setUp()
        self.resultados = self.carpeta / "resultados"
        self.lineas = []

    def preparar(self):
        casos = evaluar.cargar_casos("reales")
        for caso in casos:
            self.guardar(canal=caso["canal"], nombre=caso["grupo"])
        grupo = cargar_grupo(casos[0]["grupo"], self.carpeta)
        return ModeloPorPersona({n: [r] * len(casos) for n, r in por_persona(grupo).items()})

    def correr(self, argv, modelo, revisor=None, respuesta="s"):
        return evaluar.main(
            argv,
            modelo=modelo,
            revisor=revisor or ModeloFalso([veredicto_real()] * 9),
            entrada=lambda texto: respuesta,
            salida=self.lineas.append,
            carpeta_resultados=self.resultados,
            carpeta_grupos=self.carpeta,
        )

    @property
    def texto(self):
        return "\n".join(self.lineas)

    def test_anuncia_el_costo_de_los_tres_casos_reales_antes_de_correr(self):
        modelo = self.preparar()
        self.correr(["--solo", "reales", "--veces", "3"], modelo, respuesta="n")
        self.assertIn("3 casos × 3 veces = 9 corridas", self.texto)
        self.assertIn("US$1,41", self.texto)  # 9 × (0,13 + 0,022 + 0,005)
        self.assertIn("síntesis + revisión contra lo real", self.texto)
        self.assertEqual(modelo.llamadas, [])

    def test_si_falta_algun_grupo_fijo_avisa_antes_de_preguntar_por_el_gasto(self):
        codigo = self.correr(["--solo", "reales", "--veces", "3"], ModeloPorPersona({}))
        self.assertEqual(codigo, 1)
        self.assertIn("No existe el grupo", self.texto)
        self.assertIn("no se gastó nada", self.texto)

    def test_corre_un_caso_y_guarda_la_corrida_con_el_veredicto_y_la_sintesis(self):
        caso = evaluar.cargar_casos("reales")[1]["id"]
        modelo = self.preparar()
        codigo = self.correr(["--solo", "reales", "--caso", caso, "--veces", "1", "--si"], modelo)
        self.assertEqual(codigo, 0)
        self.assertIn(f"PASA  {caso}: 1 de 1", self.texto)
        self.assertIn("La síntesis dice:", self.texto)
        corrida = leer_json(next(self.resultados.glob("corrida-*.json")))["resultados"][0]["corridas"][0]
        self.assertTrue(corrida["veredicto"]["coincide"])
        self.assertEqual(corrida["simulacion"]["sintesis"]["texto"], SINTESIS_DE_PRUEBA["sintesis"])


class TestCasosRealesDelBanco(unittest.TestCase):
    """Lo que el repo guarda de los tres casos reales: completos y con lo real ya escrito."""

    def casos(self):
        return evaluar.cargar_casos("reales")

    def test_son_los_tres_de_instagram_con_ids_y_grupos_que_no_se_repiten(self):
        casos = self.casos()
        self.assertEqual([c["marca"] for c in casos], ["Rappi", "Frisby", "Avianca"])
        for clave in ("id", "grupo"):
            self.assertEqual(len({c[clave] for c in casos}), 3, clave)
        for caso in casos:
            self.assertTrue(re.match(r"^[a-z0-9][a-z0-9-]*$", caso["id"]), caso["id"])
            self.assertTrue(re.match(r"^[a-z0-9][a-z0-9-]*$", caso["grupo"]), caso["grupo"])
            self.assertEqual(caso["canal"], "instagram")

    def test_cada_caso_trae_la_publicacion_lo_real_y_como_generar_su_grupo(self):
        for caso in self.casos():
            with self.subTest(caso=caso["id"]):
                for campo in ("publico", "marca", "relacion_marca", "fuente", "nota", "pieza"):
                    self.assertTrue(caso[campo].strip(), campo)
                self.assertTrue(5 <= caso["n"] <= 8)
                for campo in evaluar.CAMPOS_DE_LO_REAL:
                    self.assertTrue(caso["real"][campo].strip(), campo)
                self.assertEqual(Pieza(caso["pieza"], caso["canal"], caso.get("visual")).canal, "instagram")

    def test_las_personas_saben_que_marca_publica_cada_pieza(self):
        # En Instagram siempre se ve quién publica. Si ni el texto ni su descripción visual nombran a la
        # marca, la persona la lee como una cuenta desconocida (Frisby salió 0 de 3 por eso el 01/10/2026).
        for caso in self.casos():
            visto = f"{caso['pieza']} {caso.get('visual') or ''}".lower()
            self.assertIn(caso["marca"].lower(), visto, caso["id"])

    def test_el_publico_se_describe_por_su_historia_con_la_marca_y_no_por_su_reaccion_a_la_publicacion(self):
        # Si el público dijera cómo reacciona a esta publicación, el caso pasaría por construcción.
        for caso in self.casos():
            descripcion = f"{caso['publico']} {caso['relacion_marca']}".lower()
            for palabra in ("rabia", "comentar", "rechaz", "enojo", "reaccion"):
                self.assertNotIn(palabra, descripcion, caso["id"])


class TestCasosFijosDelBanco(unittest.TestCase):
    """Los casos de verdad, con los grupos fijos que se guardan en el repo."""

    def casos(self):
        return [(t, c) for t in ("atencion", "sensibilidad", "reales") for c in evaluar.cargar_casos(t)]

    def test_hay_un_caso_de_atencion_y_al_menos_uno_de_sensibilidad(self):
        self.assertEqual(len(evaluar.cargar_casos("atencion")), 1)
        self.assertGreaterEqual(len(evaluar.cargar_casos("sensibilidad")), 1)

    def test_cada_caso_apunta_a_un_grupo_fijo_que_existe_y_sirve(self):
        for tipo, caso in self.casos():
            self.assertEqual(evaluar.validar_caso(tipo, caso), [], caso["id"])

    def test_los_ids_no_se_repiten_entre_tipos(self):
        ids = [c["id"] for t in evaluar.TIPOS for c in evaluar.cargar_casos(t)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_git_no_ignora_los_grupos_fijos_de_casos(self):
        lineas = [l.strip() for l in leer_texto(RAIZ / ".gitignore").splitlines()]
        self.assertNotIn("grupos/", lineas)  # sin ancla también ignora casos/grupos/
        self.assertIn("/grupos/", lineas)


if __name__ == "__main__":
    unittest.main()
