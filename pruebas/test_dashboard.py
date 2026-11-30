"""Conciliación del dashboard Streamlit con la SQLite Gold."""
import unittest

from dashboard.datos import (
    RUTA_BD, cargar_modelo, devoluciones_retail, opciones, resumen_ejecutivo, stock_diario, ventas_retail,
)
from dashboard.kpis import catalogo_como_filas
from dashboard.nlq import CONSULTAS_CURADAS, ejecutar_curada, validar_sql


class PruebasDashboardGold(unittest.TestCase):
    def test_fuente_es_la_base_gold_persistente(self):
        self.assertTrue(RUTA_BD.exists())

    def test_modelo_no_tiene_claves_huerfanas_ni_granos_duplicados(self):
        modelo = cargar_modelo()
        productos = set(modelo["DimProduct"].product_id)
        tiendas = set(modelo["DimStore"].store_id)
        for nombre in ("FactSales", "FactReturns", "FactInventory"):
            self.assertTrue(set(modelo[nombre].product_id).issubset(productos))
            self.assertTrue(set(modelo[nombre].store_id).issubset(tiendas))
        self.assertFalse(modelo["FactSales"].line_id.duplicated().any())
        self.assertFalse(modelo["FactReturns"].return_id.duplicated().any())
        self.assertFalse(modelo["FactInventory"].duplicated(["snapshot_date", "store_id", "product_id"]).any())

    def test_resumen_ejecutivo_concilia_con_gold(self):
        opts = opciones()
        resumen = resumen_ejecutivo(opts["fecha_min"], opts["fecha_max"])
        esperados = {
            "ventas": 87_941_401_985, "transacciones": 49_999, "unidades": 250_811,
            "ticket": 1_758_863, "devoluciones": 4_612, "unidades_devueltas": 4_612,
            "reembolsos": 1_633_663_690, "ventas_despues_devoluciones": 86_307_738_295,
            "stock": 976_552, "sin_stock": 429,
        }
        for medida, valor in esperados.items():
            self.assertEqual(resumen[medida], valor, medida)
        self.assertEqual(resumen["cobertura"], 100.0)

    def test_ventas_2025_usan_anio_retail_y_fechas_comparables(self):
        ventas = ventas_retail(2025)
        self.assertEqual(ventas["ventas"], 43_524_144_205)
        self.assertEqual(ventas["ventas_aa"], 43_547_652_765)
        self.assertEqual(ventas["unidades"], 124_269)
        self.assertAlmostEqual(ventas["variacion"], -0.0539835296, places=5)

    def test_devoluciones_2025_concilian_con_gold(self):
        devoluciones = devoluciones_retail(2025)
        self.assertEqual(devoluciones["devoluciones"], 2_192)
        self.assertEqual(devoluciones["devoluciones_aa"], 2_367)
        self.assertEqual(devoluciones["unidades"], 2_192)
        self.assertEqual(devoluciones["reembolsos"], 777_558_410)
        self.assertAlmostEqual(devoluciones["variacion"], -7.3933248838, places=5)

    def test_stock_es_snapshot_diario_y_no_suma_fechas(self):
        self.assertEqual(opciones()["anios_stock"], [2024, 2025])
        stock = stock_diario(2025)
        self.assertEqual(stock["stock"], 976_552)
        self.assertEqual(stock["stock_aa"], 949_345)
        self.assertAlmostEqual(stock["variacion_interanual"], 2.8658706793, places=5)
        self.assertEqual(stock["variacion_corte"], 79_124)
        self.assertEqual(stock["sin_stock"], 429)
        self.assertEqual(len(stock["serie"]), 30)
        self.assertAlmostEqual(stock["tasa_quiebre"], 2.145, places=5)

    def test_catalogo_kpi_completo(self):
        filas = catalogo_como_filas()
        self.assertEqual(len(filas), 5)
        obligatorios = {"nombre", "formula", "fuente", "meta", "alerta", "dueno", "utilidad"}
        for fila in filas:
            self.assertTrue(obligatorios.issubset(fila))
            self.assertTrue(all(fila[campo] for campo in obligatorios))

    def test_sql_seguro_rechaza_escritura_y_tablas_no_aprobadas(self):
        for sql in ("DROP TABLE hecho_ventas", "SELECT * FROM sqlite_master",
                    "SELECT * FROM hecho_ventas; DELETE FROM hecho_ventas", "PRAGMA table_info(hecho_ventas)"):
            self.assertFalse(validar_sql(sql).valido, sql)
        self.assertTrue(validar_sql("SELECT SUM(importe_tras_descuento) FROM hecho_ventas").valido)

    def test_consultas_curadas_se_ejecutan(self):
        for pregunta in CONSULTAS_CURADAS:
            _, resultado, validacion = ejecutar_curada(pregunta)
            self.assertTrue(validacion.valido, pregunta)
            self.assertFalse(resultado.empty, pregunta)


if __name__ == "__main__":
    unittest.main()
