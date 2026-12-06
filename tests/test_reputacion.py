"""Pruebas del tracker de reputación y memoria viva de marcas en redes sociales."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from previa.modelo import ModeloFalso
from previa.puente import atender, responder_reputacion
from previa.reputacion import (
    DIAS_DE_VIGENCIA,
    ExpedienteMarca,
    MencionRedSocial,
    cargar_cache,
    crear_expediente_sin_huella,
    formatear_relacion_marca,
    guardar_cache,
    obtener_reputacion_marca,
    slug_marca,
)


class TestSlugMarca(unittest.TestCase):
    def test_convierte_a_minusculas_y_reemplaza_espacios_y_tildes(self):
        self.assertEqual(slug_marca("Brasa Aburrá"), "brasa-aburra")
        self.assertEqual(slug_marca("Frisby Pereira"), "frisby-pereira")
        self.assertEqual(slug_marca("Crepes & Waffles"), "crepes-waffles")

    def test_maneja_caracteres_raros_y_limpia_guiones(self):
        self.assertEqual(slug_marca("McDonald's"), "mcdonald-s")
        self.assertEqual(slug_marca("---Pollo---"), "pollo")
        self.assertEqual(slug_marca("¿Quién dijo miedo?!"), "quien-dijo-miedo")

    def test_marca_vacia_o_solo_simbolos_da_fallback(self):
        self.assertEqual(slug_marca(""), "marca-desconocida")
        self.assertEqual(slug_marca("   "), "marca-desconocida")
        self.assertEqual(slug_marca("???###"), "marca-desconocida")


class TestMencionRedSocial(unittest.TestCase):
    def test_serializacion_bidireccional(self):
        mencion = MencionRedSocial(
            plataforma="tiktok",
            resumen="Video viral sobre demoras en domicilio",
            sentimiento="negativo",
        )
        datos = mencion.a_dict()
        self.assertEqual(datos["plataforma"], "tiktok")
        self.assertEqual(datos["sentimiento"], "negativo")
        reconstruida = MencionRedSocial.de_dict(datos)
        self.assertEqual(reconstruida.plataforma, mencion.plataforma)
        self.assertEqual(reconstruida.resumen, mencion.resumen)
        self.assertEqual(reconstruida.sentimiento, mencion.sentimiento)


class TestExpedienteMarca(unittest.TestCase):
    def setUp(self):
        self.ahora = datetime.now()
        self.expediente = ExpedienteMarca(
            marca="Brasa Aburrá",
            ciudad="Medellín",
            fecha_sondeo=self.ahora.isoformat(timespec="seconds"),
            vigente_hasta=(self.ahora + timedelta(days=7)).isoformat(timespec="seconds"),
            reconocimiento="alto",
            temperatura="friccion_latente",
            dolores_recurrentes=["Demora en domicilios fines de semana", "Costos ocultos de empaques"],
            virtudes_reconocidas=["Sabor de costillas", "Buena atención en mesa"],
            menciones_clave=[
                MencionRedSocial("tiktok", "Quejas de retrasos", "negativo"),
                MencionRedSocial("google_reviews", "Excelente comida", "positivo"),
            ],
            resumen_ejecutivo="Marca tradicional con alta lealtad pero fricciones operativas en delivery.",
            origen="muestra_demo",
        )

    def test_esta_vigente_calcula_correctamente_el_ttl(self):
        self.assertTrue(self.expediente.esta_vigente(self.ahora))
        # 3 días después sigue vigente
        self.assertTrue(self.expediente.esta_vigente(self.ahora + timedelta(days=3)))
        # 8 días después está vencido
        self.assertFalse(self.expediente.esta_vigente(self.ahora + timedelta(days=8)))

    def test_esta_vigente_con_fecha_invalida_retorna_false(self):
        exp_corrupto = ExpedienteMarca.de_dict({**self.expediente.a_dict(), "vigente_hasta": "fecha-invalida"})
        self.assertFalse(exp_corrupto.esta_vigente())

    def test_serializacion_completa_a_dict_y_de_dict(self):
        datos = self.expediente.a_dict()
        self.assertEqual(datos["marca"], "Brasa Aburrá")
        self.assertEqual(len(datos["menciones_clave"]), 2)
        reconstruido = ExpedienteMarca.de_dict(datos)
        self.assertEqual(reconstruido.marca, self.expediente.marca)
        self.assertEqual(reconstruido.temperatura, self.expediente.temperatura)
        self.assertEqual(len(reconstruido.menciones_clave), 2)
        self.assertEqual(reconstruido.menciones_clave[0].plataforma, "tiktok")


class TestCacheYAlmacenamiento(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.carpeta = Path(self.temporal.name)

    def test_guardar_y_cargar_cache_valido(self):
        exp = ExpedienteMarca(
            marca="Arepas Doña Luz",
            ciudad="Envigado",
            fecha_sondeo=datetime.now().isoformat(),
            vigente_hasta=(datetime.now() + timedelta(days=7)).isoformat(),
            reconocimiento="medio",
            temperatura="favorable",
            dolores_recurrentes=["Poco espacio para parquear"],
            virtudes_reconocidas=["Arepa de chocolo fresca"],
            origen="muestra_demo",
        )
        ruta = guardar_cache(exp, self.carpeta)
        self.assertTrue(ruta.exists())
        self.assertEqual(ruta.name, "arepas-dona-luz.json")

        cargado = cargar_cache("arepas-dona-luz", self.carpeta)
        self.assertIsNotNone(cargado)
        self.assertEqual(cargado.marca, "Arepas Doña Luz")
        self.assertEqual(cargado.origen, "cache_local")

    def test_cargar_cache_vencido_devuelve_none(self):
        exp_vencido = ExpedienteMarca(
            marca="Café Antiguo",
            ciudad="Medellín",
            fecha_sondeo=(datetime.now() - timedelta(days=20)).isoformat(),
            vigente_hasta=(datetime.now() - timedelta(days=10)).isoformat(),
            reconocimiento="medio",
            temperatura="neutra",
        )
        guardar_cache(exp_vencido, self.carpeta)
        cargado = cargar_cache("cafe-antiguo", self.carpeta)
        self.assertIsNone(cargado)

    def test_cargar_cache_inexistente_devuelve_none(self):
        self.assertIsNone(cargar_cache("no-existe", self.carpeta))


class TestColdStartYFormatoRelacion(unittest.TestCase):
    def test_crear_expediente_sin_huella_genera_postura_esceptica(self):
        exp = crear_expediente_sin_huella("NuevaStartUp", "Cali")
        self.assertEqual(exp.reconocimiento, "desconocido")
        self.assertEqual(exp.temperatura, "neutra")
        self.assertEqual(exp.origen, "sin_huella")
        self.assertTrue(any("Desconfianza" in d for d in exp.dolores_recurrentes))
        self.assertIn("NuevaStartUp", exp.resumen_ejecutivo)

    def test_formatear_relacion_marca_sin_expediente_o_desconocido(self):
        texto_none = formatear_relacion_marca(None)
        self.assertIn("La marca es nueva o poco conocida", texto_none)

        exp_nuevo = crear_expediente_sin_huella("XBrand", "Medellín")
        texto_nuevo = formatear_relacion_marca(exp_nuevo)
        self.assertIn("La marca es nueva o poco conocida", texto_nuevo)

    def test_formatear_relacion_marca_con_dolores_reales(self):
        exp = ExpedienteMarca(
            marca="Pizzas Ya",
            ciudad="Bogotá",
            fecha_sondeo=datetime.now().isoformat(),
            vigente_hasta=(datetime.now() + timedelta(days=7)).isoformat(),
            reconocimiento="alto",
            temperatura="friccion_latente",
            dolores_recurrentes=["La masa llega fría", "Cobro indebido de propina"],
            virtudes_reconocidas=["Buen tamaño", "Queso abundante"],
        )
        directiva = formatear_relacion_marca(exp)
        self.assertIn("La masa llega fría", directiva)
        self.assertIn("Buen tamaño", directiva)
        self.assertIn("cliente_con_queja_abierta", directiva)


class TestObtenerReputacionMarca(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.carpeta = Path(self.temporal.name)

    def test_marca_vacia_devuelve_sin_huella(self):
        exp = obtener_reputacion_marca("", "Medellín", carpeta=self.carpeta)
        self.assertEqual(exp.origen, "sin_huella")
        self.assertEqual(exp.reconocimiento, "desconocido")

    def test_marca_inexistente_en_mock_devuelve_sin_huella_sin_contaminar_cache(self):
        exp = obtener_reputacion_marca("Marca Inventada XYZ 99", "Medellín", modo="mock", carpeta=self.carpeta)
        self.assertEqual(exp.origen, "sin_huella")
        # En mock no debe guardar en caché para no contaminar futuras corridas reales
        self.assertFalse((self.carpeta / "marca-inventada-xyz-99.json").exists())

    def test_marca_con_fixture_en_mock_carga_muestra_demo(self):
        # Crear fixture simulado
        fixture = ExpedienteMarca(
            marca="Brasa Demo",
            ciudad="Medellín",
            fecha_sondeo=datetime.now().isoformat(),
            vigente_hasta=(datetime.now() + timedelta(days=DIAS_DE_VIGENCIA)).isoformat(),
            reconocimiento="alto",
            temperatura="friccion_latente",
            dolores_recurrentes=["Demora en delivery"],
            virtudes_reconocidas=["Sabor"],
            origen="muestra_demo",
        )
        guardar_cache(fixture, self.carpeta)

        exp = obtener_reputacion_marca("Brasa Demo", "Medellín", modo="mock", carpeta=self.carpeta)
        self.assertEqual(exp.origen, "cache_local")
        self.assertEqual(exp.marca, "Brasa Demo")

    def test_modelo_real_sondea_y_guarda_expediente(self):
        respuesta_llm = {
            "reconocimiento": "alto",
            "temperatura": "favorable",
            "dolores_recurrentes": ["Filas largas al mediodía"],
            "virtudes_reconocidas": ["Calidad premium", "Ingredientes locales"],
            "menciones_clave": [
                {"plataforma": "tiktok", "resumen": "Video de cata recomendada", "sentimiento": "positivo"}
            ],
            "resumen_ejecutivo": "Excelente aceptación de mercado.",
        }
        modelo = ModeloFalso([respuesta_llm])
        exp = obtener_reputacion_marca(
            "Hamburguesas Gourmet",
            "Medellín",
            modo="real",
            modelo=modelo,
            carpeta=self.carpeta,
        )
        self.assertEqual(exp.origen, "memoria_modelo")
        self.assertEqual(exp.temperatura, "favorable")
        self.assertEqual(exp.dolores_recurrentes, ["Filas largas al mediodía"])
        self.assertTrue((self.carpeta / "hamburguesas-gourmet.json").exists())

    def test_modelo_que_falla_hace_fallback_resiliente(self):
        class ModeloRoto:
            def json(self, *args, **kwargs):
                raise RuntimeError("Error de API externa")

        exp = obtener_reputacion_marca(
            "Marca Con Falla",
            "Medellín",
            modo="real",
            modelo=ModeloRoto(),
            carpeta=self.carpeta,
        )
        self.assertEqual(exp.origen, "sin_huella")
        self.assertEqual(exp.reconocimiento, "desconocido")


class TestPuenteReputacion(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.carpeta = Path(self.temporal.name)

    def test_responder_reputacion_exige_marca(self):
        res = responder_reputacion({})
        self.assertFalse(res["ok"])
        self.assertEqual(res["codigo"], "entrada")

    def test_responder_reputacion_con_marca_valida(self):
        res = responder_reputacion(
            {"marca": "Marca Test", "ciudad": "Medellín"},
            carpeta_marcas=self.carpeta,
        )
        self.assertTrue(res["ok"])
        self.assertIn("expediente", res)
        self.assertEqual(res["expediente"]["marca"], "Marca Test")
        self.assertEqual(res["expediente"]["origen"], "sin_huella")

    def test_atender_accion_obtener_reputacion(self):
        res = atender(
            {"accion": "obtener_reputacion", "marca": "Pizzería Nápoles"},
            carpeta_marcas=self.carpeta,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["expediente"]["marca"], "Pizzería Nápoles")
