"""Conciliación del dashboard Streamlit con Power BI y sus medidas DAX."""
import unittest

from dashboard.datos import (
    cargar_modelo, devoluciones_retail, opciones, resumen_ejecutivo, stock_mensual, ventas_retail,
)
from dashboard.kpis import catalogo_como_filas
from dashboard.nlq import CONSULTAS_CURADAS, ejecutar_curada, validar_sql


class PruebasDashboardPowerBI(unittest.TestCase):
    def test_modelo_no_tiene_claves_huerfanas_ni_granos_duplicados(self):
        modelo = cargar_modelo()
        productos = set(modelo["DimProduct"].product_id)
        tiendas = set(modelo["DimStore"].store_id)
        for nombre in ("FactSales", "FactReturns", "FactInventory"):
            self.assertTrue(set(modelo[nombre].product_id).issubset(productos))
            self.assertTrue(set(modelo[nombre].store_id).issubset(tiendas))
        self.assertFalse(modelo["FactSales"].sale_id.duplicated().any())
        self.assertFalse(modelo["FactReturns"].return_id.duplicated().any())
        self.assertFalse(modelo["FactInventory"].duplicated(["snapshot_date", "store_id", "product_id"]).any())

    def test_resumen_ejecutivo_concilia_con_power_bi(self):
        opts = opciones()
        resumen = resumen_ejecutivo(opts["fecha_min"], opts["fecha_max"])
        esperados = {
            "ventas": 1_428_048_550, "transacciones": 9_979, "unidades": 30_071,
            "ticket": 143_105, "devoluciones": 571, "unidades_devueltas": 1_157,
            "reembolsos": 55_177_010, "ventas_despues_devoluciones": 1_372_871_540,
            "stock": 12_180, "sin_stock": 20,
        }
        for medida, valor in esperados.items():
            self.assertEqual(resumen[medida], valor, medida)
        self.assertEqual(resumen["cobertura"], 100.0)

    def test_ventas_2025_usan_anio_retail_y_fechas_comparables(self):
        ventas = ventas_retail(2025)
        self.assertEqual(ventas["ventas"], 749_394_200)
        self.assertEqual(ventas["ventas_aa"], 662_437_450)
        self.assertEqual(ventas["unidades"], 15_729)
        self.assertAlmostEqual(ventas["variacion"], 13.1267865, places=5)

    def test_devoluciones_2025_concilian_con_power_bi(self):
        devoluciones = devoluciones_retail(2025)
        self.assertEqual(devoluciones["devoluciones"], 297)
        self.assertEqual(devoluciones["devoluciones_aa"], 262)
        self.assertEqual(devoluciones["unidades"], 598)
        self.assertEqual(devoluciones["reembolsos"], 28_312_650)
        self.assertAlmostEqual(devoluciones["variacion"], 13.3587786, places=5)

    def test_stock_es_saldo_del_ultimo_corte_y_no_suma_meses(self):
        stock = stock_mensual(2025)
        self.assertEqual(stock["stock"], 12_180)
        self.assertEqual(stock["stock_aa"], 13_544)
        self.assertEqual(stock["variacion_mensual"], -435)
        self.assertEqual(stock["sin_stock"], 20)
        self.assertAlmostEqual(stock["variacion_interanual"], -10.0708801, places=5)

    def test_catalogo_kpi_completo(self):
        filas = catalogo_como_filas()
        self.assertEqual(len(filas), 5)
        obligatorios = {"nombre", "formula", "fuente", "meta", "alerta", "dueno", "utilidad"}
        for fila in filas:
            self.assertTrue(obligatorios.issubset(fila))
            self.assertTrue(all(fila[campo] for campo in obligatorios))

    def test_sql_seguro_rechaza_escritura_y_tablas_no_aprobadas(self):
        for sql in ("DROP TABLE FactSales", "SELECT * FROM sqlite_master",
                    "SELECT * FROM FactSales; DELETE FROM FactSales", "PRAGMA table_info(FactSales)"):
            self.assertFalse(validar_sql(sql).valido, sql)
        self.assertTrue(validar_sql("SELECT SUM(net_amount_clp) FROM FactSales").valido)

    def test_consultas_curadas_se_ejecutan(self):
        for pregunta in CONSULTAS_CURADAS:
            _, resultado, validacion = ejecutar_curada(pregunta)
            self.assertTrue(validacion.valido, pregunta)
            self.assertFalse(resultado.empty, pregunta)


if __name__ == "__main__":
    unittest.main()
