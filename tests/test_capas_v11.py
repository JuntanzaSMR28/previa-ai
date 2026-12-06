"""Pruebas unitarias para Motor v1.1: Capa 1 (citas reales y emisor) y Capa 2 (3 ejes estructurados)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from previa.modelo import ModeloFalso
from previa.personas import formatear_citas_reales, generar_grupo
from previa.puente import responder
from previa.simulacion import Pieza, Reaccion, texto_visual, validar_reaccion
from test_personas import grupo_variado


class TestCapa1CitasYEmisor(unittest.TestCase):
    def test_formatear_citas_reales_limpia_y_respeta_limite(self):
        citas = ["  Primera cita  ", "", "   ", "Segunda cita", "Tercera cita"]
        bloque = formatear_citas_reales(citas, limite=2)
        self.assertIn("Primera cita", bloque)
        self.assertIn("Segunda cita", bloque)
        self.assertNotIn("Tercera cita", bloque)

    def test_generar_grupo_inyecta_citas_reales_en_prompt(self):
        modelo = ModeloFalso([grupo_variado()])
        grupo = generar_grupo(
            "test-citas",
            "compradores de café en Medellín",
            modelo,
            marca="Café Local",
            citas_reales=["El domicilio siempre se demora los domingos", "El sabor es buenísimo"],
        )
        self.assertEqual(len(grupo.personas), 6)
        self.assertIn(
            "El domicilio siempre se demora los domingos",
            modelo.llamadas[0]["variables"]["relacion_marca"],
        )

    def test_texto_visual_incluye_emisor_y_visual(self):
        self.assertEqual(texto_visual(None), "")
        solo_emisor = texto_visual(None, "Cuenta oficial @marca")
        self.assertIn("EMISOR", solo_emisor)
        self.assertIn("Cuenta oficial @marca", solo_emisor)
        ambos = texto_visual("Foto del producto", "Cuenta oficial @marca")
        self.assertIn("EMISOR", ambos)
        self.assertIn("IMAGEN", ambos)

    def test_pieza_acepta_emisor_opcional(self):
        pieza = Pieza("Hola", "instagram", emisor="Anuncio patrocinado de tienda nueva")
        self.assertEqual(pieza.emisor, "Anuncio patrocinado de tienda nueva")

    def test_puente_rechaza_citas_reales_no_lista(self):
        res = responder(
            {"pieza": "Hola", "canal": "instagram", "publico": "gente", "citas_reales": "no es lista"}
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["codigo"], "entrada")


class TestCapa2EjesEstructurados(unittest.TestCase):
    def _reaccion_base(self) -> dict:
        return {
            "exposicion": "Estoy viendo Instagram en la noche.",
            "se_detuvo": True,
            "por_que": "Me llamó la atención el descuento.",
            "lectura": {
                "bueno_o_malo": "Me sirve si el envío es gratis.",
                "le_cree": "Sí, suena real.",
                "la_entienden": "Sí, hablan claro.",
                "decide_con_calma": "Sí, sin afán.",
                "encaja_con_lo_que_valora": "Sí, ahorro.",
                "le_gusta_como_se_ve_y_suena": "Se ve limpio.",
                "que_dirian_los_suyos": "Bien.",
                "que_trae_con_la_marca": "No la conozco.",
            },
            "consecuencia": "desconfia",
            "testimonio": "Me llamó la atención el anuncio porque busco algo así. Igual me quedé dudando del envío.",
        }

    def test_reaccion_retrocompatible_sin_ejes_nuevos(self):
        datos = self._reaccion_base()
        self.assertEqual(validar_reaccion(datos), [])
        reaccion = Reaccion.desde_json(datos, persona="Ana")
        self.assertIsNone(reaccion.emocion_dominante)
        self.assertIsNone(reaccion.punto_confuso)
        self.assertIsNone(reaccion.objecion_principal)

    def test_reaccion_con_tres_ejes_estructurados(self):
        datos = {
            **self._reaccion_base(),
            "emocion_dominante": "desconfianza",
            "punto_confuso": "No dice cuánto vale el domicilio",
            "objecion_principal": "Temor a cobros ocultos al finalizar",
        }
        self.assertEqual(validar_reaccion(datos), [])
        reaccion = Reaccion.desde_json(datos, persona="Ana")
        self.assertEqual(reaccion.emocion_dominante, "desconfianza")
        self.assertEqual(reaccion.punto_confuso, "No dice cuánto vale el domicilio")
        self.assertEqual(reaccion.objecion_principal, "Temor a cobros ocultos al finalizar")

    def test_validar_reaccion_rechaza_eje_no_texto(self):
        datos = {**self._reaccion_base(), "emocion_dominante": 123}
        problemas = validar_reaccion(datos)
        self.assertTrue(any("emocion_dominante" in p for p in problemas))


class TestBenchmarkJsonValido(unittest.TestCase):
    def test_casos_2026_json_tiene_seis_casos_completos(self):
        ruta = Path(__file__).resolve().parents[1] / "benchmarks" / "casos_2026.json"
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        self.assertEqual(len(datos["casos"]), 6)
        for caso in datos["casos"]:
            self.assertTrue(caso["pieza"].strip())
            self.assertTrue(caso["emisor_explicito"].strip())
            self.assertGreaterEqual(len(caso["citas_reales_previas"]), 6)


if __name__ == "__main__":
    unittest.main()
