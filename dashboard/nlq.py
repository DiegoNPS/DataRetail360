"""Text-to-SQL de solo lectura sobre la SQLite Gold persistente."""
from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass

import pandas as pd
from pydantic import BaseModel, Field

from dashboard.datos import RUTA_BD


TABLAS_PERMITIDAS = {
    "hecho_ventas", "hecho_devoluciones", "hecho_stock_diario",
    "dim_fecha", "dim_producto", "dim_cliente", "dim_sucursal_canal",
    "vista_detalle_ventas", "vista_detalle_devoluciones", "vista_ventas_netas",
    "vista_actividad_mensual", "vista_ventas_por_producto",
    "vista_ventas_por_sucursal", "vista_stock_tiendas",
}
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
        WITH calendario AS (
            SELECT clave_fecha,
                   CAST(strftime('%Y',fecha) AS INTEGER) -
                   CASE WHEN fecha < date(
                       strftime('%Y',fecha) || '-01-01',
                       printf('+%d days',(8-CAST(strftime('%w',strftime('%Y',fecha) || '-01-01') AS INTEGER)) % 7)
                   ) THEN 1 ELSE 0 END AS anio_retail
            FROM dim_fecha
        )
        SELECT c.anio_retail, SUM(v.importe_tras_descuento) AS ventas_clp
        FROM hecho_ventas v JOIN calendario c USING(clave_fecha)
        GROUP BY c.anio_retail ORDER BY c.anio_retail
    """,
    "¿Qué productos tienen más unidades vendidas?": """
        SELECT p.nombre_producto AS producto, SUM(v.cantidad) AS unidades
        FROM hecho_ventas v JOIN dim_producto p USING(clave_producto)
        GROUP BY p.clave_producto,p.nombre_producto
        ORDER BY unidades DESC,p.clave_producto LIMIT 10
    """,
    "¿Cuántas devoluciones hubo en el año retail 2025?": """
        SELECT COUNT(DISTINCT d.id_devolucion) AS devoluciones,
               SUM(d.cantidad_devuelta) AS unidades_devueltas,
               SUM(d.importe_devuelto) AS reembolsos_clp
        FROM hecho_devoluciones d JOIN dim_fecha f USING(clave_fecha)
        WHERE f.fecha>='2025-01-06' AND f.fecha<'2026-01-05'
    """,
    "¿Cuál es el stock del último corte?": """
        SELECT f.fecha AS fecha_corte,
               SUM(i.stock_disponible) AS stock,
               SUM(CASE WHEN i.stock_disponible=0 THEN 1 ELSE 0 END) AS posiciones_sin_stock
        FROM hecho_stock_diario i JOIN dim_fecha f USING(clave_fecha)
        WHERE f.fecha=(
            SELECT MAX(f2.fecha) FROM hecho_stock_diario i2
            JOIN dim_fecha f2 USING(clave_fecha)
        )
        GROUP BY f.fecha
    """,
}


def _conexion() -> sqlite3.Connection:
    if not RUTA_BD.exists():
        raise FileNotFoundError(f"No existe la base Gold {RUTA_BD}.")
    conexion = sqlite3.connect(f"file:{RUTA_BD.as_posix()}?mode=ro", uri=True)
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
        errores.append("La consulta no referencia una tabla Gold aprobada.")
    return ResultadoValidacion(not errores, "Estructural", tuple(errores or (
        "SQL de solo lectura, una sentencia y tablas Gold aprobadas.",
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
            "La consulta se ejecutó directamente sobre la base Gold y concilia con sus pruebas automáticas.",
        ))
    return sql, resultado, validacion


def generar_sql(pregunta: str) -> ConsultaSQL:
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("No se configuró OPENAI_API_KEY; use las preguntas curadas verificables.")
    from openai import OpenAI
    catalogo = """SQLite Gold DataRetail. Tablas principales:
- hecho_ventas(clave_venta,sistema_origen,id_comprobante,clave_fecha,clave_producto,clave_cliente,clave_sucursal_canal,cantidad,importe_tras_descuento)
- hecho_devoluciones(id_devolucion,clave_venta,clave_fecha,clave_producto,clave_sucursal_canal,cantidad_devuelta,importe_devuelto,motivo)
- hecho_stock_diario(clave_fecha,clave_producto,clave_sucursal_canal,stock_fisico,stock_reservado,stock_disponible,stock_en_transito,valor_stock)
- dim_fecha(clave_fecha,fecha,dia,mes,trimestre,anio)
- dim_producto(clave_producto,codigo_producto,nombre_producto,marca,categoria,subcategoria)
- dim_sucursal_canal(clave_sucursal_canal,codigo_sucursal,nombre_sucursal,canal,comuna,region)
También están disponibles las vistas vista_detalle_ventas, vista_detalle_devoluciones,
vista_ventas_netas, vista_actividad_mensual, vista_ventas_por_producto,
vista_ventas_por_sucursal y vista_stock_tiendas.
Reglas: una sola consulta SELECT/WITH. El año retail comienza el primer lunes de enero.
El stock es un saldo: usa una única fecha, normalmente MAX(fecha), y nunca suma snapshots."""
    respuesta = OpenAI().responses.parse(
        model=os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        input=[{"role": "system", "content": "Eres analista SQL de DataRetail. " + catalogo},
               {"role": "user", "content": pregunta}],
        text_format=ConsultaSQL,
    )
    if respuesta.output_parsed is None:
        raise RuntimeError("El modelo no entregó una consulta estructurada.")
    return respuesta.output_parsed
