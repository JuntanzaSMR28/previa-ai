"""Pruebas del almacén de simulaciones. Usan una carpeta temporal, nunca la real."""

import tempfile
import unittest
from pathlib import Path

from previa.almacen import ErrorAlmacen, cargar_simulacion, guardar_simulacion, listar_simulaciones


class TestSimulaciones(unittest.TestCase):
    def setUp(self):
        self._temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporal.cleanup)
        self.carpeta = Path(self._temporal.name) / "simulaciones"  # todavía no existe

    def test_guarda_y_recarga_con_tildes(self):
        ruta = guardar_simulacion({"id": "20260929-101500-mamas", "texto": "Ñandú con tílde"}, self.carpeta)
        self.assertEqual(ruta.name, "20260929-101500-mamas.json")
        self.assertIn("Ñandú con tílde", ruta.read_text(encoding="utf-8"))
        self.assertEqual(cargar_simulacion("20260929-101500-mamas", self.carpeta)["texto"], "Ñandú con tílde")

    def test_no_pisa_una_corrida_con_el_mismo_id_y_deja_el_id_definitivo_en_los_datos(self):
        primera = {"id": "20260929-101500-mamas"}
        segunda = {"id": "20260929-101500-mamas"}
        tercera = {"id": "20260929-101500-mamas"}
        rutas = [guardar_simulacion(d, self.carpeta) for d in (primera, segunda, tercera)]
        self.assertEqual([r.stem for r in rutas], ["20260929-101500-mamas", "20260929-101500-mamas-2", "20260929-101500-mamas-3"])
        self.assertEqual(segunda["id"], "20260929-101500-mamas-2")
        self.assertEqual(cargar_simulacion("20260929-101500-mamas-2", self.carpeta)["id"], "20260929-101500-mamas-2")

    def test_los_ids_no_pueden_salirse_de_la_carpeta(self):
        for malo in ("../secreto", "a/b", "A", "", "-x", "x.json"):
            with self.assertRaises(ErrorAlmacen, msg=malo):
                cargar_simulacion(malo, self.carpeta)
            with self.assertRaises(ErrorAlmacen, msg=malo):
                guardar_simulacion({"id": malo}, self.carpeta)

    def test_cargar_una_que_no_existe_da_error_claro(self):
        with self.assertRaises(ErrorAlmacen) as contexto:
            cargar_simulacion("20260101-000000-nada", self.carpeta)
        self.assertIn("No existe la simulación", str(contexto.exception))

    def test_lista_del_mas_viejo_al_mas_nuevo_y_una_carpeta_inexistente_no_da_error(self):
        self.assertEqual(listar_simulaciones(self.carpeta), [])
        for id_ in ("20260930-090000-b", "20260929-101500-a", "20260929-101500-a"):
            guardar_simulacion({"id": id_}, self.carpeta)
        self.assertEqual(
            listar_simulaciones(self.carpeta),
            ["20260929-101500-a", "20260929-101500-a-2", "20260930-090000-b"],
        )


if __name__ == "__main__":
    unittest.main()
