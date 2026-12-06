"""Pruebas del agente estratega. Sin red: usan ModeloFalso."""

import json
import string
import unittest

from previa.almacen import RAIZ, leer_texto
from previa.estratega import (
    INTENTOS_DE_PROPUESTA,
    MAX_CARACTERES_DEL_PUBLICO,
    ErrorEstratega,
    Propuesta,
    Zona,
    proponer_panel,
    validar_propuesta,
)
from previa.modelo import ErrorRespuestaModelo, ModeloFalso
from previa.personas import N_MAX, N_MIN
from previa.simulacion import Pieza


def zona(**cambios):
    datos = {"zona": "Belén", "personas": 2, "perfil": "Mamás que trabajan y piden domicilio el fin de semana"}
    datos.update(cambios)
    return datos


def propuesta_json(**cambios):
    """Una propuesta válida para un panel de 6; cada prueba le cambia lo que quiere romper."""
    datos = {
        "ciudad": "Medellín",
        "publico": "Mamás de estrato 3 en Medellín que compran por WhatsApp: dos en Belén, dos en Robledo y dos en Buenos Aires.",
        "marca": "Frisby",
        "zonas": [
            zona(),
            zona(zona="Robledo", perfil="Mamás con hijos pequeños que compran por el grupo de la cuadra"),
            zona(zona="Buenos Aires", perfil="Abuelas que cuidan a los nietos y deciden qué se come en la casa"),
        ],
        "razones": ["La pieza nombra la marca y un precio en pesos que suena a promoción de barrio."],
        "dudas": [],
    }
    datos.update(cambios)
    return datos


PIEZA = Pieza("Combo familiar a $39.900 solo hoy. Responde POLLO.", "whatsapp", visual="foto del pollo asado")


class TestValidarPropuesta(unittest.TestCase):
    def assertRechaza(self, datos, en, n=6, **pistas):
        problemas = validar_propuesta(datos, n, **pistas)
        self.assertTrue(problemas, f"debió rechazarse por {en}")
        self.assertIn(en, " ".join(problemas))

    def test_una_propuesta_completa_es_valida(self):
        self.assertEqual(validar_propuesta(propuesta_json(), 6), [])

    def test_sin_marca_y_sin_dudas_tambien_es_valida(self):
        self.assertEqual(validar_propuesta(propuesta_json(marca=None, dudas=[]), 6), [])

    def test_tiene_que_ser_un_objeto(self):
        self.assertRechaza([], "objeto JSON")
        self.assertRechaza("Medellín", "objeto JSON")

    def test_ciudad_y_publico_con_texto(self):
        self.assertRechaza(propuesta_json(ciudad=""), "ciudad")
        self.assertRechaza(propuesta_json(ciudad=None), "ciudad")
        self.assertRechaza(propuesta_json(publico="   "), "publico")
        self.assertRechaza(propuesta_json(publico=3), "publico")

    def test_el_publico_va_en_400_caracteres_como_mucho(self):
        base = propuesta_json()["publico"]
        justo = base + " " * (MAX_CARACTERES_DEL_PUBLICO - len(base) - 1) + "."
        self.assertEqual(validar_propuesta(propuesta_json(publico=justo), 6), [])
        self.assertRechaza(propuesta_json(publico=justo + "."), "401 caracteres")

    def test_el_publico_nombra_cada_zona(self):
        # A `generar_grupo` solo le llega el público: si no nombra las zonas, el panel simulado no es el aprobado.
        self.assertRechaza(propuesta_json(publico="Mamás de estrato 3 en Medellín que compran por WhatsApp."), '"Belén"')
        problemas = validar_propuesta(propuesta_json(publico="Mamás de Medellín: dos en Belén y dos en Robledo."), 6)
        self.assertEqual(problemas, ['publico debe nombrar la zona "Buenos Aires" y cuántas personas salen de ahí'])

    def test_basta_con_nombrar_el_barrio_sin_su_municipio(self):
        zonas = [zona(zona="La Magnolia, Envigado", personas=3), zona(zona="Niquía (Bello)", personas=3)]
        publico = "Hogares del sur y del norte: tres en la magnolia y tres en NIQUIA."
        self.assertEqual(validar_propuesta(propuesta_json(zonas=zonas, publico=publico), 6), [])

    def test_no_se_repiten_zonas(self):
        zonas = [zona(personas=3), zona(zona=" belen ", personas=3)]
        self.assertRechaza(propuesta_json(zonas=zonas), 'la zona 2 repite " belen "')

    def test_la_marca_es_null_o_un_nombre(self):
        self.assertRechaza(propuesta_json(marca=""), "marca")
        self.assertRechaza(propuesta_json(marca="  "), "marca")
        self.assertRechaza(propuesta_json(marca=3), "marca")

    def test_sin_la_clave_marca_se_pide_en_vez_de_suponer_null(self):
        # Antes pasaba la validación y después reventaba armando la Propuesta, sin reintento.
        datos = propuesta_json()
        del datos["marca"]
        self.assertRechaza(datos, "falta marca")

    def test_la_pista_de_ciudad_se_respeta(self):
        self.assertRechaza(propuesta_json(ciudad="Bogotá"), 'la que dio la agencia ("Medellín")', ciudad="Medellín")
        for ampliada in ("Medellín y el Valle de Aburrá", "MEDELLIN", "medellín"):
            self.assertEqual(validar_propuesta(propuesta_json(ciudad=ampliada), 6, ciudad="Medellín"), [], ampliada)
        self.assertEqual(validar_propuesta(propuesta_json(ciudad="Medellín"), 6, ciudad=" medellin "), [])

    def test_la_pista_de_marca_se_respeta(self):
        self.assertRechaza(
            propuesta_json(), 'marca debe ser la que dio la agencia ("Brasa Aburrá")', marca="Brasa Aburrá"
        )
        self.assertRechaza(propuesta_json(marca=None), "la que dio la agencia", marca="Brasa Aburrá")
        self.assertEqual(validar_propuesta(propuesta_json(marca="Brasa Aburrá"), 6, marca="brasa aburra"), [])

    def test_la_pista_se_compara_por_palabras_enteras(self):
        # Un guion o un apóstrofo no deben costar una corrección pagada...
        for marca, escrita in (("coca cola", "Coca-Cola"), ("cocacola", "Coca-Cola"), ("McDonalds", "McDonald's")):
            self.assertEqual(validar_propuesta(propuesta_json(marca=escrita), 6, marca=marca), [], escrita)
        self.assertEqual(validar_propuesta(propuesta_json(marca="Coca-Cola FEMSA"), 6, marca="coca cola"), [])
        # ...y unas letras sueltas no bastan para dar por respetada la pista.
        self.assertRechaza(propuesta_json(marca="Paloma"), "la que dio la agencia", marca="Oma")
        self.assertRechaza(propuesta_json(ciudad="Calima"), "la que dio la agencia", ciudad="Cali")
        self.assertRechaza(propuesta_json(ciudad="Floridablanca"), "la que dio la agencia", ciudad="Florida")

    def test_sin_pistas_vale_cualquier_ciudad_y_marca(self):
        self.assertEqual(validar_propuesta(propuesta_json(ciudad="Bogotá", marca="Otra"), 6), [])

    def test_null_entre_comillas_no_pasa_como_marca(self):
        for falsa in ("null", "None", " Ninguna "):
            self.assertRechaza(propuesta_json(marca=falsa), "null (sin comillas)")

    def test_lo_que_dice_que_no_hay_marca_no_pasa_como_marca(self):
        for falsa in ("Sin marca", "N/A", "No especificada", "Desconocida", "No nombra ninguna", "No aplica"):
            self.assertRechaza(propuesta_json(marca=falsa), "null (sin comillas)")
        # Una marca que solo empieza parecido sí es una marca.
        self.assertEqual(validar_propuesta(propuesta_json(marca="Nova"), 6), [])

    def test_zonas_es_una_lista_no_vacia_de_objetos(self):
        self.assertRechaza(propuesta_json(zonas=[]), "al menos una zona")
        self.assertRechaza(propuesta_json(zonas="Belén"), "al menos una zona")
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6), "Robledo"]), "la zona 2 no es un objeto")

    def test_cada_zona_trae_su_nombre_y_su_perfil(self):
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6, zona="")]), "la zona 1 no trae zona")
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6, perfil=None)]), "la zona 1 no trae perfil")

    def test_personas_es_un_entero_de_1_o_mas(self):
        for malo in (0, -1, "2", 2.0, None):
            self.assertRechaza(propuesta_json(zonas=[zona(personas=malo), zona(personas=4)]), "número entero")

    def test_true_no_cuenta_como_una_persona(self):
        # Con bool como entero, 5 + True sumaría 6 y pasaría.
        self.assertRechaza(propuesta_json(zonas=[zona(personas=5), zona(personas=True)]), "número entero")

    def test_las_personas_suman_exactamente_n(self):
        self.assertRechaza(propuesta_json(zonas=[zona(personas=2), zona(personas=3)]), "suman 5 y deben sumar 6")
        self.assertRechaza(propuesta_json(zonas=[zona(personas=4), zona(personas=3)]), "suman 7 y deben sumar 6")
        self.assertRechaza(propuesta_json(), "suman 6 y deben sumar 7", n=7)
        self.assertEqual(validar_propuesta(propuesta_json(zonas=[zona(personas=7)]), 7), [])

    def test_nse_en_zona_es_opcional_pero_valido(self):
        valida = propuesta_json(zonas=[zona(personas=6, nse=4)])
        self.assertEqual(validar_propuesta(valida, 6), [])
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6, nse=0)]), "estrato entero entre 1 y 6")
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6, nse=7)]), "estrato entero entre 1 y 6")
        self.assertRechaza(propuesta_json(zonas=[zona(personas=6, nse="cuatro")]), "estrato entero entre 1 y 6")

    def test_alerta_formato_es_opcional_pero_valida(self):
        valida = propuesta_json(alerta_formato="El copy es extenso para un Reel.")
        self.assertEqual(validar_propuesta(valida, 6), [])
        valida_null = propuesta_json(alerta_formato=None)
        self.assertEqual(validar_propuesta(valida_null, 6), [])
        self.assertRechaza(propuesta_json(alerta_formato=""), "alerta_formato")

    def test_con_una_zona_rota_no_se_queja_ademas_de_la_suma(self):
        problemas = validar_propuesta(propuesta_json(zonas=[zona(personas="dos"), zona(personas=2)]), 6)
        self.assertFalse(any("suman" in p for p in problemas), problemas)

    def test_de_una_a_cuatro_razones_con_texto(self):
        self.assertRechaza(propuesta_json(razones=[]), "razones")
        self.assertRechaza(propuesta_json(razones=["Una."] * 5), "razones")
        self.assertRechaza(propuesta_json(razones=["Una.", " "]), "razones")
        self.assertRechaza(propuesta_json(razones="Porque sí."), "razones")
        self.assertEqual(validar_propuesta(propuesta_json(razones=["Una."] * 4), 6), [])

    def test_dudas_es_una_lista_de_frases(self):
        self.assertRechaza(propuesta_json(dudas="no sé"), "dudas")
        self.assertRechaza(propuesta_json(dudas=[""]), "dudas")
        self.assertRechaza(propuesta_json(dudas=None), "dudas")
        self.assertEqual(validar_propuesta(propuesta_json(dudas=["No dice la ciudad."]), 6), [])

    def test_la_jerga_no_pasa_en_el_publico_los_perfiles_ni_las_razones(self):
        self.assertRechaza(propuesta_json(publico="El 40% de las mamás de Belén"), "publico trae un porcentaje")
        self.assertRechaza(
            propuesta_json(zonas=[zona(personas=6, perfil="Mamás con alta extroversión")]),
            "el perfil de la zona 1 trae el nombre de un rasgo",
        )
        self.assertRechaza(
            propuesta_json(zonas=[zona(personas=6, perfil="Clientas en cliente_con_queja_abierta")]),
            "el perfil de la zona 1 trae un código interno",
        )
        self.assertRechaza(
            propuesta_json(razones=["Bien.", "Tiene buen puntaje entre mamás."]), "la razón 2 trae un puntaje"
        )

    def test_la_jerga_tampoco_pasa_en_la_ciudad_las_zonas_ni_las_dudas(self):
        # La agencia también lee esto en la propuesta.
        self.assertRechaza(propuesta_json(dudas=["No se sabe si el 30% ya compra."]), "la duda 1 trae un porcentaje")
        self.assertRechaza(propuesta_json(ciudad="Medellín (60% del público)"), "ciudad trae un porcentaje")
        zonas = [zona(zona="Belén 50%", personas=6)]
        publico = "Mamás de Belén 50%: las seis de ahí."
        self.assertRechaza(propuesta_json(zonas=zonas, publico=publico), "el nombre de la zona 1 trae un porcentaje")

    def test_los_conteos_en_palabras_y_los_precios_pasan(self):
        datos = propuesta_json(razones=["Dos de las seis viven en el norte y el combo cuesta $39.900."])
        self.assertEqual(validar_propuesta(datos, 6), [])


class TestProponerPanel(unittest.TestCase):
    def test_una_propuesta_valida_sale_a_la_primera(self):
        modelo = ModeloFalso([propuesta_json()])
        propuesta = proponer_panel(PIEZA, modelo)
        self.assertEqual(len(modelo.llamadas), 1)
        self.assertEqual(propuesta.ciudad, "Medellín")
        self.assertEqual(propuesta.marca, "Frisby")
        self.assertEqual(propuesta.zonas[0], Zona(zona="Belén", personas=2, perfil=zona()["perfil"]))
        self.assertEqual(sum(z.personas for z in propuesta.zonas), 6)
        self.assertEqual(modelo.llamadas[0]["variables"]["correcciones"], "")

    def test_usa_el_modelo_principal(self):
        modelo = ModeloFalso([propuesta_json()])
        proponer_panel(PIEZA, modelo)
        self.assertEqual(modelo.llamadas[0]["rol"], "principal")

    def test_le_pasa_la_pieza_el_canal_legible_la_imagen_las_pistas_y_el_tamano(self):
        modelo = ModeloFalso([propuesta_json(zonas=[zona(personas=7)], marca="Brasa Aburrá")])
        proponer_panel(PIEZA, modelo, marca="Brasa Aburrá", ciudad="Medellín", n=7)
        variables = modelo.llamadas[0]["variables"]
        self.assertEqual(variables["pieza"], PIEZA.texto)
        self.assertEqual(variables["canal"], "WhatsApp")
        self.assertIn("foto del pollo asado", variables["visual"])
        self.assertIn("Brasa Aburrá", variables["marca"])
        self.assertIn("Medellín", variables["ciudad"])
        self.assertEqual(variables["n"], 7)

    def test_sin_pistas_no_se_inventa_ni_marca_ni_ciudad_ni_imagen(self):
        modelo = ModeloFalso([propuesta_json(marca=None)])
        proponer_panel(Pieza("Combo familiar hoy", "instagram"), modelo)
        variables = modelo.llamadas[0]["variables"]
        self.assertEqual(variables["canal"], "Instagram")
        self.assertEqual(variables["visual"], "")
        self.assertIn("no la dieron", variables["marca"])
        self.assertIn("no la dieron", variables["ciudad"])

    def test_pasa_formato_y_enfoque_nse_al_modelo(self):
        pieza = Pieza("Combo hoy", "instagram", formato="reels_ad", es_pauta=True)
        modelo = ModeloFalso([propuesta_json()])
        proponer_panel(pieza, modelo, enfoque_nse="estrato 4")
        variables = modelo.llamadas[0]["variables"]
        self.assertIn("Reels Ad", variables["formato"])
        self.assertIn("estrato 4", variables["enfoque_nse"])

    def test_una_propuesta_mala_se_corrige_una_vez(self):
        mala = propuesta_json(zonas=[zona(personas=2), zona(personas=3)])
        modelo = ModeloFalso([mala, propuesta_json()])
        propuesta = proponer_panel(PIEZA, modelo)
        self.assertEqual(len(modelo.llamadas), INTENTOS_DE_PROPUESTA)
        correcciones = modelo.llamadas[1]["variables"]["correcciones"]
        self.assertIn("CORRIGE ESTO respecto a tu intento anterior:", correcciones)
        self.assertIn("suman 5 y deben sumar 6", correcciones)
        self.assertEqual(sum(z.personas for z in propuesta.zonas), 6)

    def test_dos_propuestas_malas_dan_un_error_con_los_problemas(self):
        mala = propuesta_json(ciudad="", razones=[])
        modelo = ModeloFalso([mala, mala])
        with self.assertRaises(ErrorEstratega) as contexto:
            proponer_panel(PIEZA, modelo)
        self.assertEqual(len(modelo.llamadas), 2)
        self.assertIn("falta ciudad", str(contexto.exception))
        self.assertIn("razones", str(contexto.exception))

    def test_una_respuesta_sin_la_clave_marca_se_corrige(self):
        sin_marca = propuesta_json()
        del sin_marca["marca"]
        modelo = ModeloFalso([sin_marca, propuesta_json(marca=None)])
        propuesta = proponer_panel(PIEZA, modelo)
        self.assertIsNone(propuesta.marca)
        self.assertIn("falta marca", modelo.llamadas[1]["variables"]["correcciones"])

    def test_si_ignora_la_ciudad_de_la_agencia_se_corrige(self):
        modelo = ModeloFalso([propuesta_json(ciudad="Bogotá"), propuesta_json()])
        propuesta = proponer_panel(PIEZA, modelo, ciudad="Medellín")
        self.assertEqual(propuesta.ciudad, "Medellín")
        correcciones = modelo.llamadas[1]["variables"]["correcciones"]
        self.assertIn('ciudad debe ser la que dio la agencia ("Medellín"), no "Bogotá"', correcciones)

    def test_si_ignora_la_marca_de_la_agencia_se_corrige(self):
        modelo = ModeloFalso([propuesta_json(marca=None), propuesta_json(marca="Brasa Aburrá")])
        propuesta = proponer_panel(PIEZA, modelo, marca="Brasa Aburrá")
        self.assertEqual(propuesta.marca, "Brasa Aburrá")
        correcciones = modelo.llamadas[1]["variables"]["correcciones"]
        self.assertIn('marca debe ser la que dio la agencia ("Brasa Aburrá")', correcciones)

    def test_si_ignora_las_pistas_dos_veces_es_un_error(self):
        mala = propuesta_json(ciudad="Bogotá")
        with self.assertRaises(ErrorEstratega) as contexto:
            proponer_panel(PIEZA, ModeloFalso([mala, mala]), ciudad="Medellín")
        self.assertIn("la que dio la agencia", str(contexto.exception))

    def test_la_jerga_tambien_se_corrige(self):
        modelo = ModeloFalso([propuesta_json(publico="El 40% de las mamás"), propuesta_json()])
        proponer_panel(PIEZA, modelo)
        self.assertIn("porcentaje", modelo.llamadas[1]["variables"]["correcciones"])

    def test_un_json_roto_dos_veces_es_del_modelo(self):
        with self.assertRaises(ErrorRespuestaModelo):
            proponer_panel(PIEZA, ModeloFalso(["no es json", "tampoco"]))

    def test_un_tamano_fuera_de_rango_falla_antes_de_llamar_al_modelo(self):
        for n in (N_MIN - 1, N_MAX + 1, 0, True, "6"):
            modelo = ModeloFalso([propuesta_json()])
            with self.assertRaises(ErrorEstratega, msg=repr(n)):
                proponer_panel(PIEZA, modelo, n=n)
            self.assertEqual(modelo.llamadas, [], repr(n))

    def test_los_extremos_del_tamano_sirven(self):
        for n in (N_MIN, N_MAX):
            propuesta = proponer_panel(PIEZA, ModeloFalso([propuesta_json(zonas=[zona(personas=n)])]), n=n)
            self.assertEqual(propuesta.zonas[0].personas, n)

    def test_lo_que_sobra_en_la_respuesta_no_se_cuela_en_la_propuesta(self):
        datos = propuesta_json(zonas=[zona(personas=6, estrato=3)], confianza="alta")
        propuesta = proponer_panel(PIEZA, ModeloFalso([datos]))
        self.assertEqual(set(propuesta.a_dict()), {"ciudad", "publico", "marca", "zonas", "razones", "dudas"})
        self.assertEqual(set(propuesta.a_dict()["zonas"][0]), {"zona", "personas", "perfil"})


class TestPropuesta(unittest.TestCase):
    def test_ida_y_vuelta_por_diccionario_y_json(self):
        propuesta = Propuesta.desde_dict(propuesta_json(dudas=["No dice la ciudad."]))
        datos = propuesta.a_dict()
        self.assertIsInstance(datos["zonas"][0], dict)
        self.assertEqual(datos, propuesta_json(dudas=["No dice la ciudad."]))
        self.assertEqual(Propuesta.desde_dict(json.loads(json.dumps(datos))), propuesta)

    def test_las_zonas_quedan_como_zonas(self):
        propuesta = Propuesta.desde_dict(propuesta_json())
        self.assertTrue(all(isinstance(z, Zona) for z in propuesta.zonas))

    def test_lo_que_sale_de_a_dict_pasa_la_validacion(self):
        self.assertEqual(validar_propuesta(Propuesta.desde_dict(propuesta_json()).a_dict(), 6), [])


class TestPromptDelEstratega(unittest.TestCase):
    def setUp(self):
        self.prompt = leer_texto(RAIZ / "prompts" / "estratega.md")

    def test_solo_admite_las_variables_del_estratega(self):
        campos = {campo for _, campo, _, _ in string.Formatter().parse(self.prompt) if campo}
        self.assertEqual(
            campos,
            {"pieza", "canal", "formato", "visual", "marca", "ciudad", "enfoque_nse", "n", "correcciones"},
        )

    def test_el_prompt_real_se_rellena_sin_llaves_sueltas(self):
        texto = self.prompt.format(
            pieza="p {con llaves}",
            canal="WhatsApp",
            formato="directo_outbound",
            visual="",
            marca="m",
            ciudad="c",
            enfoque_nse="todos",
            n=6,
            correcciones="",
        )
        self.assertIn('"zonas"', texto)
        self.assertIn("p {con llaves}", texto)

    def test_no_inventar_historia_con_la_marca_cubre_tambien_las_razones(self):
        instruccion = next(linea for linea in self.prompt.splitlines() if "No inventes historia con la marca" in linea)
        for donde in ("público", "perfiles", "razones"):
            self.assertIn(donde, instruccion)

    def test_pide_cada_campo_que_revisa_el_validador(self):
        for campo in ("ciudad", "publico", "marca", "zonas", "zona", "personas", "perfil", "razones", "dudas", "alerta_formato"):
            self.assertIn(f'"{campo}"', self.prompt)


if __name__ == "__main__":
    unittest.main()
