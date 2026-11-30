"""Contrato de lectura común para Streamlit y Power BI, sin exportar CSV."""
from contextlib import closing
from pathlib import Path
import sqlite3

import pandas as pd

RUTA_BD = Path(__file__).resolve().parents[2] / "resultados" / "dataretail360.sqlite"
CONSULTAS = {
    "DimProduct": """
        SELECT clave_producto AS product_id, codigo_producto AS sku,
               nombre_producto AS name, categoria AS category
        FROM dim_producto ORDER BY clave_producto
    """,
    "DimStore": """
        SELECT clave_sucursal_canal AS store_id, nombre_sucursal AS name,
               region, canal
        FROM dim_sucursal_canal ORDER BY clave_sucursal_canal
    """,
    "FactSales": """
        SELECT clave_venta AS line_id,
               sistema_origen || '-' || id_comprobante AS sale_id,
               fecha AS sale_date, clave_sucursal_canal AS store_id,
               clave_producto AS product_id, cantidad AS quantity,
               importe_tras_descuento AS net_amount_clp,
               'catalogo' AS product_method, id_ejecucion AS run_id
        FROM vista_detalle_ventas
    """,
    "FactReturns": """
        SELECT id_devolucion AS return_id,
               sistema_origen || '-' || id_comprobante AS sale_id,
               fecha_devolucion AS return_date,
               clave_sucursal_canal AS store_id,
               clave_producto AS product_id,
               cantidad_devuelta AS quantity,
               importe_devuelto AS refund_clp, motivo,
               id_ejecucion AS run_id
        FROM vista_detalle_devoluciones
    """,
    "FactInventory": """
        SELECT fecha_stock AS snapshot_date,
               clave_sucursal_canal AS store_id,
               clave_producto AS product_id,
               stock_disponible AS on_hand_units,
               id_ejecucion AS run_id
        FROM vista_stock_tiendas
    """,
}
FECHAS = {"FactSales": ["sale_date"], "FactReturns": ["return_date"],
          "FactInventory": ["snapshot_date"]}


def abrir_gold(ruta=RUTA_BD):
    """Abre una base existente y prohíbe escritura; nunca crea una base vacía."""
    ruta = Path(ruta).resolve()
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe la base Gold {ruta}. Ejecute EJECUTAR_COMPLETO.cmd.")
    conexion = sqlite3.connect(ruta.as_uri() + "?mode=ro", uri=True)
    conexion.execute("PRAGMA query_only=ON")
    return conexion


def leer_tabla(nombre, ruta=RUTA_BD, *, conexion=None):
    """Lee una entidad del contrato con sus fechas tipadas y claves Gold."""
    if nombre not in CONSULTAS:
        raise ValueError(f"Entidad no admitida: {nombre}")
    if conexion is not None:
        return pd.read_sql_query(CONSULTAS[nombre], conexion, parse_dates=FECHAS.get(nombre))
    with closing(abrir_gold(ruta)) as conexion_local:
        return pd.read_sql_query(CONSULTAS[nombre], conexion_local, parse_dates=FECHAS.get(nombre))


def consulta_m(nombre, columnas):
    """Genera la consulta Power Query que ejecuta este lector sobre SQLite."""
    if nombre not in CONSULTAS:
        raise ValueError(f"Entidad no admitida: {nombre}")
    # RutaProyecto es el único parámetro que cambia al mover el checkout.
    script = (
        "import sys\n"
        "sys.path.insert(0, "
    )
    cola = (
        ")\nfrom src.consumo.gold import leer_tabla\n"
        f"resultado = leer_tabla({nombre!r})\n"
    )
    def literal(texto):
        return '"' + texto.replace('"', '""').replace('\r', '').replace('\n', '#(lf)') + '"'
    selecciones = ", ".join(literal(c) for c in columnas)
    tipos = {"int64": "Int64.Type", "datetime": "type date", "string": "type text"}
    transformaciones = ", ".join("{" + literal(c) + ", " + tipos[t] + "}" for c, t in columnas.items())
    renombrar = '\n    Renombrada = Table.RenameColumns(Tabla, {{"motivo", "Motivo"}}),' if nombre == 'FactReturns' else ''
    entrada = 'Renombrada' if nombre == 'FactReturns' else 'Tabla'
    return (
        'let\n'
        '    RutaPython = Text.FromBinary(Json.FromValue(RutaProyecto), TextEncoding.Utf8),\n'
        f'    Script = {literal(script)} & RutaPython & {literal(cola)},\n'
        '    Origen = Python.Execute(Script),\n'
        '    Tabla = Origen{[Name="resultado"]}[Value],'
        f'{renombrar}\n'
        f'    Seleccion = Table.SelectColumns({entrada}, {{{selecciones}}}),\n'
        f'    Tipos = Table.TransformColumnTypes(Seleccion, {{{transformaciones}}})\n'
        'in\n    Tipos'
    )
