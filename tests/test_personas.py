"""Pruebas del módulo personas. No llaman a ningún modelo real: usan ModeloFalso."""

import copy
import tempfile
import unittest
from pathlib import Path

from previa.almacen import RAIZ, leer_texto
from previa.modelo import ModeloFalso
from previa.almacen import escribir_json
from previa.personas import (
    EDAD_MAX,
    EDAD_MIN,
    ErrorGrupo,
    Grupo,
    cargar_capas,
    cargar_grupo,
    generar_grupo,
    guardar_grupo,
    parejas_repetidas,
    validar_persona,
)

CAPAS = cargar_capas()
VALORES = list(CAPAS["valores"]["opciones"])
RELACIONES = list(CAPAS["relacion_marca"]["opciones"])


def persona(nombre="Ana", valores=("benevolencia", "seguridad"), relacion="cliente_contento", palabras=200):
    return {
        "nombre": nombre,
        "edad": 35,
        "ciudad": "Medellín",
        "barrio": "Belén",
        "relato": " ".join(["palabra"] * palabras),
        "rasgos": {d: "medio" for d in CAPAS["rasgos"]["dimensiones"]},
        "valores": list(valores),
        "contexto": {c: "algo" for c in CAPAS["contexto"]["campos"]},
        "situacion": {c: "algo" for c in CAPAS["situacion"]["campos"]},
        "marca": {"relacion": relacion, "detalle": "compra los viernes"},
        "canales": {"whatsapp": "todo el día"},
    }


def grupo_variado(n=6):
    """n personas que no repiten valores ni relación a la vez."""
    return {
        "personas": [
            persona(nombre=f"Persona{i}", valores=(VALORES[i], VALORES[(i + 1) % 10]), relacion=RELACIONES[i % 5])
            for i in range(n)
        ]
    }


class TestValidarPersona(unittest.TestCase):
    def test_persona_completa_no_tiene_problemas(self):
        self.assertEqual(validar_persona(persona(), CAPAS), [])

    def test_relato_muy_corto_o_muy_largo_se_rechaza(self):
        self.assertTrue(validar_persona(persona(palabras=149), CAPAS))
        self.assertTrue(validar_persona(persona(palabras=301), CAPAS))
        self.assertEqual(validar_persona(persona(palabras=150), CAPAS), [])
        self.assertEqual(validar_persona(persona(palabras=300), CAPAS), [])

    def test_capa_faltante_se_rechaza(self):
        for capa in ("rasgos", "valores", "contexto", "situacion", "marca", "canales"):
            datos = persona()
            del datos[capa]
            self.assertTrue(validar_persona(datos, CAPAS), capa)

    def test_campo_vacio_dentro_de_una_capa_se_rechaza(self):
        datos = persona()
        datos["situacion"]["preocupaciones"] = "  "
        self.assertTrue(validar_persona(datos, CAPAS))

    def test_valores_fuera_de_lista_repetidos_o_en_cantidad_mala(self):
        self.assertTrue(validar_persona(persona(valores=("dinero", "seguridad")), CAPAS))
        self.assertTrue(validar_persona(persona(valores=("logro", "logro")), CAPAS))
        self.assertTrue(validar_persona(persona(valores=("logro",)), CAPAS))
        self.assertTrue(validar_persona(persona(valores=("logro", "poder", "hedonismo", "tradicion")), CAPAS))

    def test_rasgo_con_nivel_invalido_se_rechaza(self):
        datos = persona()
        datos["rasgos"]["apertura"] = "altísimo"
        self.assertTrue(validar_persona(datos, CAPAS))

    def test_relacion_con_la_marca_invalida_se_rechaza(self):
        self.assertTrue(validar_persona(persona(relacion="fan"), CAPAS))

    def test_canal_desconocido_se_rechaza(self):
        datos = persona()
        datos["canales"] = {"tiktok": "mucho"}
        self.assertTrue(validar_persona(datos, CAPAS))

    def test_ciudad_barrio_y_edad_son_obligatorios_en_una_persona_nueva(self):
        for campo in ("ciudad", "barrio", "edad"):
            datos = persona()
            del datos[campo]
            self.assertTrue(validar_persona(datos, CAPAS), campo)
        for campo in ("ciudad", "barrio"):
            datos = persona()
            datos[campo] = "  "
            self.assertTrue(validar_persona(datos, CAPAS), campo)

    def test_la_edad_es_un_entero_dentro_del_rango(self):
        for edad in ("35", 35.5, True, EDAD_MIN - 1, EDAD_MAX + 1, None):
            datos = persona()
            datos["edad"] = edad
            self.assertTrue(validar_persona(datos, CAPAS), repr(edad))
        for edad in (EDAD_MIN, EDAD_MAX):
            datos = persona()
            datos["edad"] = edad
            self.assertEqual(validar_persona(datos, CAPAS), [], edad)


class TestParejasRepetidas(unittest.TestCase):
    def _personas(self, *pares):
        return [
            Grupo.desde_dict({"nombre": "g", "publico": "p", "marca": None, "avisos": [], "personas": [persona(n, v, r)]}).personas[0]
            for n, v, r in pares
        ]

    def test_detecta_mismos_valores_y_misma_relacion_sin_importar_el_orden(self):
        personas = self._personas(
            ("Ana", ("logro", "poder"), "excliente"),
            ("Beto", ("poder", "logro"), "excliente"),
        )
        self.assertEqual(parejas_repetidas(personas), [("Ana", "Beto")])

    def test_mismos_valores_con_distinta_relacion_no_cuenta(self):
        personas = self._personas(
            ("Ana", ("logro", "poder"), "excliente"),
            ("Beto", ("logro", "poder"), "nueva"),
        )
        self.assertEqual(parejas_repetidas(personas), [])


class TestGenerarGrupo(unittest.TestCase):
    def generar(self, respuestas, **kwargs):
        modelo = ModeloFalso(respuestas)
        grupo = generar_grupo("mamas-medellin", "mamás de Medellín", modelo, marca="Frisby", **kwargs)
        return grupo, modelo

    def test_grupo_valido_se_devuelve_con_todas_sus_personas(self):
        grupo, modelo = self.generar([grupo_variado(6)])
        self.assertEqual(len(grupo.personas), 6)
        self.assertEqual(grupo.avisos, [])
        self.assertEqual(len(modelo.llamadas), 1)
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")

    def test_capa_incompleta_regenera_una_vez_con_correcciones(self):
        malo = grupo_variado(6)
        del malo["personas"][2]["canales"]
        grupo, modelo = self.generar([malo, grupo_variado(6)])
        self.assertEqual(len(grupo.personas), 6)
        self.assertEqual(len(modelo.llamadas), 2)
        self.assertIn("CORRIGE", modelo.llamadas[1]["variables"]["correcciones"])

    def test_capa_incompleta_dos_veces_lanza_error_claro(self):
        malo = grupo_variado(6)
        del malo["personas"][2]["canales"]
        with self.assertRaises(ErrorGrupo) as contexto:
            self.generar([malo, malo])
        self.assertIn("Persona2", str(contexto.exception))

    def test_cantidad_equivocada_de_personas_se_rechaza(self):
        with self.assertRaises(ErrorGrupo):
            self.generar([grupo_variado(5), grupo_variado(5)], n=6)

    def test_duplicados_regeneran_una_vez_y_si_se_arreglan_no_hay_aviso(self):
        repetido = grupo_variado(6)
        repetido["personas"][1]["valores"] = repetido["personas"][0]["valores"]
        repetido["personas"][1]["marca"]["relacion"] = repetido["personas"][0]["marca"]["relacion"]
        grupo, modelo = self.generar([repetido, grupo_variado(6)])
        self.assertEqual(grupo.avisos, [])
        self.assertEqual(len(modelo.llamadas), 2)

    def test_duplicados_que_persisten_se_entregan_con_aviso(self):
        repetido = grupo_variado(6)
        repetido["personas"][1]["valores"] = repetido["personas"][0]["valores"]
        repetido["personas"][1]["marca"]["relacion"] = repetido["personas"][0]["marca"]["relacion"]
        grupo, modelo = self.generar([repetido, copy.deepcopy(repetido)])
        self.assertEqual(len(grupo.avisos), 1)
        self.assertIn("Persona0", grupo.avisos[0])
        self.assertEqual(len(modelo.llamadas), 2)

    def test_si_el_segundo_intento_sale_invalido_se_conserva_el_primero_con_aviso(self):
        repetido = grupo_variado(6)
        repetido["personas"][1]["valores"] = repetido["personas"][0]["valores"]
        repetido["personas"][1]["marca"]["relacion"] = repetido["personas"][0]["marca"]["relacion"]
        roto = grupo_variado(6)
        del roto["personas"][0]["rasgos"]
        grupo, _ = self.generar([repetido, roto])
        self.assertEqual(len(grupo.personas), 6)
        self.assertEqual(len(grupo.avisos), 1)

    def test_el_registro_anota_que_fallo_en_cada_intento(self):
        repetido = grupo_variado(6)
        repetido["personas"][1]["valores"] = repetido["personas"][0]["valores"]
        repetido["personas"][1]["marca"]["relacion"] = repetido["personas"][0]["marca"]["relacion"]
        registro = []
        generar_grupo("g", "p", ModeloFalso([repetido, grupo_variado(6)]), registro=registro)
        self.assertEqual([r["intento"] for r in registro], [1, 2])
        self.assertEqual(registro[0]["repetidas"], [["Persona0", "Persona1"]])
        self.assertEqual(registro[1], {"intento": 2, "problemas": [], "repetidas": []})

    def test_tamano_fuera_de_rango_y_nombre_invalido_se_rechazan(self):
        modelo = ModeloFalso([])
        with self.assertRaises(ErrorGrupo):
            generar_grupo("g", "p", modelo, n=4)
        with self.assertRaises(ErrorGrupo):
            generar_grupo("../fuera", "p", modelo)

    def test_cada_persona_generada_trae_ciudad_barrio_y_edad(self):
        grupo, _ = self.generar([grupo_variado(6)])
        for p in grupo.personas:
            self.assertEqual((p.ciudad, p.barrio, p.edad), ("Medellín", "Belén", 35))

    def test_el_prompt_pide_ciudad_barrio_y_edad(self):
        _, modelo = self.generar([grupo_variado(6)])
        for campo in ('"edad"', '"ciudad"', '"barrio"'):
            self.assertIn(campo, modelo.llamadas[0]["prompt"])

    def test_sin_marca_el_prompt_lo_dice(self):
        modelo = ModeloFalso([grupo_variado(6)])
        generar_grupo("g", "p", modelo)
        self.assertIn("no hay marca", modelo.llamadas[0]["variables"]["marca"])


class TestGuardarYCargar(unittest.TestCase):
    def test_un_grupo_guardado_se_recarga_identico(self):
        grupo, _ = TestGenerarGrupo().generar([grupo_variado(6)])
        with tempfile.TemporaryDirectory() as carpeta:
            guardar_grupo(grupo, Path(carpeta))
            recargado = cargar_grupo("mamas-medellin", Path(carpeta))
        self.assertEqual(recargado, grupo)

    def test_cargar_un_grupo_que_no_existe_da_error_claro(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with self.assertRaises(ErrorGrupo):
                cargar_grupo("no-existe", Path(carpeta))

    def test_un_grupo_guardado_antes_de_ciudad_barrio_y_edad_sigue_cargando(self):
        viejo = grupo_variado(6)
        for p in viejo["personas"]:
            for campo in ("ciudad", "barrio", "edad"):
                del p[campo]
        datos = {"nombre": "grupo-viejo", "publico": "p", "marca": None, "avisos": [], **viejo}
        with tempfile.TemporaryDirectory() as carpeta:
            escribir_json(Path(carpeta) / "grupo-viejo.json", datos)
            grupo = cargar_grupo("grupo-viejo", Path(carpeta))
        self.assertEqual(len(grupo.personas), 6)
        for p in grupo.personas:
            self.assertEqual((p.ciudad, p.barrio, p.edad), (None, None, None))

    def test_los_grupos_fijos_del_banco_siguen_cargando(self):
        rutas = sorted((RAIZ / "casos" / "grupos").glob("*.json"))
        self.assertTrue(rutas)
        for ruta in rutas:
            grupo = cargar_grupo(ruta.stem, ruta.parent)
            self.assertTrue(grupo.personas, ruta.name)


class TestPrompt(unittest.TestCase):
    def test_el_prompt_real_se_rellena_sin_llaves_sueltas(self):
        prompt = leer_texto(RAIZ / "prompts" / "personas.md")
        texto = prompt.format(
            n=6, publico="p", marca="m", relacion_marca="r", capas="{}", correcciones=""
        )
        self.assertIn('"personas"', texto)


if __name__ == "__main__":
    unittest.main()
