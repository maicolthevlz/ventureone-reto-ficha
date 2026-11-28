"""Pruebas unitarias sencillas del motor independiente."""
import unittest
from equipo.pipeline_v02 import (
    normalize, deduplicate, rejection_reason, haversine, summarize, build_state_lookup
)

class VentureOneTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("  REMODELÁDA ? "), "remodelada")

    def test_identificadores_vacios(self):
        params = {"deduplicacion": {"claves_sin_id": ["zona", "area_m2", "precio"]}}
        ads = [
            {"id_anuncio": "", "zona": "z", "area_m2": "70", "precio": "200"},
            {"id_anuncio": "", "zona": "z", "area_m2": "80", "precio": "200"},
            {"id_anuncio": "", "zona": "z", "area_m2": "70", "precio": "200"},
        ]
        self.assertEqual(len(deduplicate(ads, params)), 2)

    def test_distancia_identica(self):
        self.assertAlmostEqual(haversine(6.24, -75.56, 6.24, -75.56), 0.0)

    def test_mediana(self):
        self.assertEqual(summarize([4_000_000, 5_000_000, 6_000_000])["mediana"], 5_000_000)

    def test_area_faltante(self):
        params = {
            "comparables": {"rango_precio_m2_valido": [1_000_000, 20_000_000],
                            "tipos_precio": ["pedido", "cierre"]},
            "estados": {"remodelado": ["remodelada"]}
        }
        ad = {"area_m2": "", "precio": "300000000", "estado": "REMODELADA",
              "tipo_precio": "pedido"}
        self.assertEqual(rejection_reason(ad, params, build_state_lookup(params)), "sin_area")

if __name__ == "__main__":
    unittest.main()
