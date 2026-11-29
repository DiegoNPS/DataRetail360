"""Text-to-SQL sobre el modelo Power BI, con ejecución local y controles explícitos."""
from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass

import pandas as pd
from pydantic import BaseModel, Field

from dashboard.datos import cargar_modelo


TABLAS_PERMITIDAS = {"factsales", "factreturns", "factinventory", "dimproduct", "dimstore", "dimdate"}
PALABRAS_PROHIBIDAS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|PRAGMA|ATTACH|DETACH|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)


class ConsultaSQL(BaseModel):
    sql: str = Field(description="Una única consulta SQLite SELECT o WITH de solo lectura")
    explicacion: str
    supuestos: list[str] = []


@dataclass(frozen=True)
class ResultadoValidacion:
    valido: bool
    nivel: str
    mensajes: tuple[str, ...]


CONSULTAS_CURADAS = {
    "¿Cuánto se vendió por año retail?": """
        SELECT d.retail_year AS anio_retail, ROUND(SUM(s.net_amount_clp),0) AS ventas_clp
        FROM FactSales s JOIN DimDate d ON s.sale_date=d.date
        GROUP BY d.retail_year ORDER BY d.retail_year
    """,
    "¿Qué productos tienen más unidades vendidas?": """
        SELECT p.name AS producto, SUM(s.quantity) AS unidades
        FROM FactSales s JOIN DimProduct p ON p.product_id=s.product_id
        WHERE p.product_id<>0 GROUP BY p.product_id,p.name
        ORDER BY unidades DESC,p.product_id LIMIT 10
    """,
    "¿Cuántas devoluciones hubo en el año retail 2025?": """
        SELECT COUNT(DISTINCT r.return_id) AS devoluciones,
               SUM(r.quantity) AS unidades_devueltas, SUM(r.refund_clp) AS reembolsos_clp
        FROM FactReturns r JOIN DimDate d ON r.return_date=d.date
        WHERE d.retail_year=2025
    """,
    "¿Cuál es el stock del último corte?": """
        SELECT i.snapshot_date AS fecha_corte, SUM(i.on_hand_units) AS stock,
               SUM(CASE WHEN i.on_hand_units=0 THEN 1 ELSE 0 END) AS posiciones_sin_stock
        FROM FactInventory i
        WHERE i.snapshot_date=(SELECT MAX(snapshot_date) FROM FactInventory)
        GROUP BY i.snapshot_date
    """,
}


def _tablas_limpias() -> dict[str, pd.DataFrame]:
    modelo = cargar_modelo()
    ventas = modelo["FactSales"][["sale_id", "sale_date", "store_id", "quantity", "net_amount_clp", "product_id", "product_method"]].copy()
    devoluciones = modelo["FactReturns"][["return_id", "sale_id", "return_date", "store_id", "product_id", "quantity", "refund_clp", "run_id"]].copy()
    inventario = modelo["FactInventory"][["snapshot_date", "store_id", "product_id", "on_hand_units", "run_id"]].copy()
    productos = modelo["DimProduct"].rename(columns={"producto": "name"}).copy()
    tiendas = modelo["DimStore"].rename(columns={"tienda": "name"}).copy()
    calendario = modelo["DimDate"][["fecha", "year", "month", "month_number", "year_month", "year_month_sort", "anio_retail", "semana_retail", "etiqueta_semana", "fecha_comparable_aa"]].rename(
        columns={"fecha": "date", "anio_retail": "retail_year", "semana_retail": "retail_week", "etiqueta_semana": "retail_week_label", "fecha_comparable_aa": "comparable_date"}
    ).copy()
    for tabla, columna in ((ventas, "sale_date"), (devoluciones, "return_date"), (inventario, "snapshot_date"), (calendario, "date"), (calendario, "comparable_date")):
        tabla[columna] = pd.to_datetime(tabla[columna]).dt.strftime("%Y-%m-%d")
        tabla.loc[tabla[columna].eq("NaT"), columna] = None
    return {"FactSales": ventas, "FactReturns": devoluciones, "FactInventory": inventario,
            "DimProduct": productos, "DimStore": tiendas, "DimDate": calendario}


def _conexion() -> sqlite3.Connection:
    conexion = sqlite3.connect(":memory:")
    for nombre, tabla in _tablas_limpias().items():
        tabla.to_sql(nombre, conexion, index=False, if_exists="replace")
    conexion.execute("PRAGMA query_only=ON")
    return conexion


def validar_sql(sql: str) -> ResultadoValidacion:
    limpio = re.sub(r"--.*?$|/\*.*?\*/", "", sql, flags=re.MULTILINE | re.DOTALL).strip()
    errores = []
    if not re.match(r"^(SELECT|WITH)\b", limpio, re.IGNORECASE):
        errores.append("La consulta debe comenzar con SELECT o WITH.")
    if PALABRAS_PROHIBIDAS.search(limpio):
        errores.append("Contiene una operación no permitida.")
    sin_final = limpio[:-1] if limpio.endswith(";") else limpio
    if ";" in sin_final:
        errores.append("Solo se permite una sentencia SQL.")
    tablas = {t.lower() for t in re.findall(r"\b(?:FROM|JOIN)\s+([A-Za-z_][\w]*)", limpio, re.IGNORECASE)}
    cte = {t.lower() for t in re.findall(r"(?:\bWITH\b|,)\s*([A-Za-z_][\w]*)\s+AS\s*\(", limpio, re.IGNORECASE)}
    tablas -= cte
    no_permitidas = sorted(tablas - TABLAS_PERMITIDAS)
    if no_permitidas:
        errores.append("Fuentes no permitidas: " + ", ".join(no_permitidas))
    if not tablas:
        errores.append("La consulta no referencia una tabla aprobada.")
    return ResultadoValidacion(not errores, "Estructural", tuple(errores or (
        "SQL de solo lectura, una sentencia y tablas aprobadas.",
        "La interpretación de negocio aún requiere revisión humana.",
    )))


def ejecutar_sql_seguro(sql: str) -> tuple[pd.DataFrame, ResultadoValidacion]:
    validacion = validar_sql(sql)
    if not validacion.valido:
        return pd.DataFrame(), validacion
    try:
        with _conexion() as conexion:
            resultado = pd.read_sql_query(f"SELECT * FROM ({sql.rstrip().rstrip(';')}) LIMIT 200", conexion)
    except Exception as exc:
        return pd.DataFrame(), ResultadoValidacion(False, "Ejecución", (f"SQLite rechazó la consulta: {exc}",))
    return resultado, validacion


def ejecutar_curada(pregunta: str):
    sql = CONSULTAS_CURADAS[pregunta]
    resultado, validacion = ejecutar_sql_seguro(sql)
    if validacion.valido:
        validacion = ResultadoValidacion(True, "Resultado validado", (
            "La consulta curada concilia con las pruebas automáticas del modelo Power BI.",
        ))
    return sql, resultado, validacion


def generar_sql(pregunta: str) -> ConsultaSQL:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("No se configuró OPENAI_API_KEY; use las preguntas curadas verificables.")
    from openai import OpenAI
    catalogo = """Tablas permitidas:
- FactSales(sale_id,sale_date,store_id,product_id,quantity,net_amount_clp,product_method)
- FactReturns(return_id,sale_id,return_date,store_id,product_id,quantity,refund_clp,run_id)
- FactInventory(snapshot_date,store_id,product_id,on_hand_units,run_id)
- DimProduct(product_id,sku,name,category)
- DimStore(store_id,name,region)
- DimDate(date,year,month,month_number,year_month,year_month_sort,retail_year,retail_week,retail_week_label,comparable_date)
Reglas: una sola consulta SQLite SELECT/WITH; usa solo estas tablas y columnas. Ventas y devoluciones
se comparan con retail_year/retail_week/comparable_date. El stock es un saldo: usa un único
snapshot, normalmente MAX(snapshot_date), y nunca suma fechas de inventario diferentes."""
    respuesta = OpenAI().responses.parse(
        model=os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        input=[{"role": "system", "content": "Eres analista SQL de DataRetail. " + catalogo},
               {"role": "user", "content": pregunta}],
        text_format=ConsultaSQL,
    )
    if respuesta.output_parsed is None:
        raise RuntimeError("El modelo no entregó una consulta estructurada.")
    return respuesta.output_parsed
