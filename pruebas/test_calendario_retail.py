import unittest
import pandas as pd
from src.comun.calendario_retail import calendario_retail, inicio_anio_retail


class PruebasCalendarioRetail(unittest.TestCase):
    def test_limites_y_comparables(self):
        calendario = calendario_retail("2023-01-01", "2026-12-31").set_index("fecha")
        esperados = {"2024-01-01": (2024, 1), "2024-12-29": (2024, 52),
                     "2024-12-30": (2025, 1), "2025-01-01": (2025, 1),
                     "2025-01-06": (2025, 2), "2025-12-28": (2025, 52),
                     "2025-12-29": (2026, 1), "2026-01-05": (2026, 2)}
        for fecha, esperado in esperados.items():
            fila = calendario.loc[pd.Timestamp(fecha)]
            self.assertEqual((fila.anio_retail, fila.semana_retail), esperado, fecha)
        self.assertEqual(calendario.loc[pd.Timestamp("2025-01-06"), "fecha_comparable_aa"], pd.Timestamp("2024-01-08"))
        self.assertTrue(pd.isna(calendario.loc[pd.Timestamp("2023-12-25"), "fecha_comparable_aa"]))
        for anio in (2024, 2025, 2026):
            self.assertEqual((inicio_anio_retail(anio+1)-inicio_anio_retail(anio)).days // 7, 52)
        validos = calendario.dropna(subset=["fecha_comparable_aa"])
        self.assertTrue((validos.index.day_of_week == validos.fecha_comparable_aa.dt.day_of_week).all())
        self.assertTrue(calendario.semana_retail.between(1, 53).all())
