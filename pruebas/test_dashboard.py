"""Conciliación del dashboard Streamlit con la SQLite Gold."""
import unittest
from contextlib import closing
import sqlite3

from dashboard.datos import (
    RUTA_BD, cargar_modelo, devoluciones_retail, opciones, resumen_ejecutivo, stock_diario, ventas_retail,
)
from dashboard.kpis import catalogo_como_filas
from dashboard.nlq import CONSULTAS_CURADAS, ejecutar_curada, validar_sql


class PruebasDashboardGold(unittest.TestCase):
    def test_comparacion_mensual_separa_anios_y_concilia_con_sqlite(self):
        opts = opciones()
        mensual = resumen_ejecutivo(opts["fecha_min"], opts["fecha_max"])["ventas_mensuales"]
        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            esperado = conexion.execute("""
                SELECT f.anio, f.mes, SUM(v.importe_tras_descuento)
                FROM hecho_ventas v JOIN dim_fecha f USING(clave_fecha)
                GROUP BY f.anio, f.mes ORDER BY f.anio, f.mes
            """).fetchall()
        self.assertEqual(list(mensual[["year", "month_number", "net_amount_clp"]].itertuples(index=False, name=None)), esperado)
        self.assertEqual(mensual.groupby("year").size().to_dict(), {2024: 12, 2025: 12, 2026: 10})
        self.assertEqual(opts["anios_retail"], [2024, 2025, 2026])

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
            "ventas": 35_831_144_875, "transacciones": 24_341, "unidades": 96_651,
            "ticket": 1_472_049, "devoluciones": 2_102, "unidades_devueltas": 2_102,
            "reembolsos": 792_935_350, "ventas_despues_devoluciones": 35_038_209_525,
            "stock": 5_417, "sin_stock": 4,
        }
        for medida, valor in esperados.items():
            self.assertEqual(resumen[medida], valor, medida)
        self.assertEqual(resumen["cobertura"], 100.0)

    def test_ventas_2025_usan_anio_retail_y_fechas_comparables(self):
        ventas = ventas_retail(2025)
        self.assertEqual(ventas["ventas"], 12_864_220_745)
        self.assertEqual(ventas["ventas_aa"], 11_969_555_545)
        self.assertEqual(ventas["unidades"], 34_688)
        self.assertAlmostEqual(ventas["variacion"], 7.4745064396, places=5)

    def test_meta_ventas_quince_por_ciento_y_periodo_parcial(self):
        ventas = ventas_retail(2026)
        with closing(sqlite3.connect(RUTA_BD)) as conexion:
            comparable = conexion.execute("""
                SELECT SUM(v.importe_tras_descuento) FROM hecho_ventas v
                JOIN dim_fecha aa ON aa.clave_fecha=v.clave_fecha
                JOIN dim_fecha actual ON actual.fecha_comparable_aa=aa.fecha
                WHERE actual.anio_retail=2026 AND actual.clave_fecha <=
                    (SELECT MAX(clave_fecha) FROM hecho_ventas)
            """).fetchone()[0]
        self.assertEqual(ventas["ventas_aa"], comparable)
        self.assertEqual(ventas["meta_ventas"], round(comparable * 1.15, 2))
        self.assertAlmostEqual(ventas["cumplimiento_meta"], ventas["ventas"] / ventas["meta_ventas"] * 100)
        self.assertIsNone(ventas_retail(2024)["meta_ventas"])

    def test_devoluciones_2025_concilian_con_gold(self):
        devoluciones = devoluciones_retail(2025)
        self.assertEqual(devoluciones["devoluciones"], 765)
        self.assertEqual(devoluciones["devoluciones_aa"], 681)
        self.assertEqual(devoluciones["unidades"], 765)
        self.assertEqual(devoluciones["reembolsos"], 289_873_865)
        self.assertAlmostEqual(devoluciones["variacion"], 12.3348017621, places=5)

    def test_stock_es_snapshot_diario_y_no_suma_fechas(self):
        self.assertEqual(opciones()["anios_stock"], [2024, 2025, 2026])
        stock = stock_diario(2025)
        self.assertEqual(stock["stock"], 5_738)
        self.assertEqual(stock["stock_aa"], 4_808)
        self.assertAlmostEqual(stock["variacion_interanual"], 19.3427620632, places=5)
        self.assertEqual(stock["variacion_corte"], -15)
        self.assertEqual(stock["sin_stock"], 1)
        self.assertEqual(len(stock["serie"]), 365)
        self.assertAlmostEqual(stock["tasa_quiebre"], 0.2, places=5)

    def test_catalogo_kpi_completo(self):
        filas = catalogo_como_filas()
        self.assertEqual(len(filas), 6)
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

    def test_consultas_curadas_respetan_el_calendario_retail(self):
        _, ventas, _ = ejecutar_curada("¿Cuánto se vendió por año retail?")
        self.assertEqual(int(ventas.set_index("anio_retail").loc[2025, "ventas_clp"]), ventas_retail(2025)["ventas"])
        _, devoluciones, _ = ejecutar_curada("¿Cuántas devoluciones hubo en el año retail 2025?")
        self.assertEqual(int(devoluciones.iloc[0]["devoluciones"]), devoluciones_retail(2025)["devoluciones"])


if __name__ == "__main__":
    unittest.main()
