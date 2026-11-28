"""Pruebas de integración del código del equipo.

Se pueden ejecutar con:
    python -m unittest discover -s equipo -p "test_*.py" -v
"""
import json
import unittest
from pathlib import Path

from equipo import pipeline_v02
from equipo.app_demo import cargar_fichas, renderizar
from validacion.validar import main as validar_referencia


class TestMotorCompleto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pipeline_v02.main()

    def test_11_fichas_generadas(self):
        archivos = sorted(pipeline_v02.OUT_JSON.glob("INM-??.json"))
        self.assertEqual(len(archivos), 11)
        self.assertEqual(
            [p.stem for p in archivos],
            [f"INM-{i:02d}" for i in range(1, 12)]
        )

    def test_coincide_con_calculo_manual(self):
        self.assertEqual(validar_referencia(str(pipeline_v02.OUT_JSON)), 0)

    def test_calidad_y_origen_de_datos(self):
        fichas = cargar_fichas()
        self.assertEqual(len(fichas), 11)
        for ficha in fichas:
            with self.subTest(id=ficha["id_inmueble"]):
                mercado = ficha["mercado"]
                self.assertEqual(
                    mercado["precio_m2"]["n"],
                    len(mercado["comparables"]),
                )
                self.assertTrue(
                    ficha["metadatos"]["fuentes"],
                    "Las fuentes deben documentarse",
                )
                for anuncio in mercado["comparables"]:
                    self.assertTrue(anuncio["origen"])
                    self.assertGreater(anuncio["precio_m2"], 0)

    def test_cinco_csv_ademas_de_las_fichas(self):
        nombres = {
            "fichas.csv",
            "comparables.csv",
            "contexto_mercado.csv",
            "equipamientos.csv",
            "calidad_zonas.csv",
            "anuncios_validos.csv",
        }
        self.assertEqual(
            {p.name for p in pipeline_v02.OUT_BI.glob("*.csv")},
            nombres
        )

    def test_demo_html_y_descarga_enlaces(self):
        fichas = cargar_fichas()
        pagina = renderizar(fichas, "INM-04")
        self.assertIn("INM-04", pagina)
        self.assertIn("Descargar JSON", pagina)
        self.assertIn("/descargar/INM-04.json", pagina)
        self.assertIn("Mediana COP/m²", pagina)

    def test_html_escapa_texto_de_fuente(self):
        fichas = cargar_fichas()
        fichas[0]["inmueble"]["barrio"] = "<script>alert(1)</script>"
        pagina = renderizar(fichas, fichas[0]["id_inmueble"])
        self.assertNotIn("<script>alert(1)</script>", pagina)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", pagina)


if __name__ == "__main__":
    unittest.main()
