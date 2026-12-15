"""Modelo analítico equivalente a las medidas DAX de Power BI."""
from __future__ import annotations

from datetime import date
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import pandas as pd

from src.consumo.gold import RUTA_BD, abrir_gold, leer_tabla
from src.comun.calendario_retail import calendario_retail
from dashboard.kpis import CRECIMIENTO_META_VENTAS


RAIZ = Path(__file__).resolve().parents[1]
MESES_ES = {1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
            7: "jul", 8: "ago", 9: "sept", 10: "oct", 11: "nov", 12: "dic"}


def _calendario(fecha_min: pd.Timestamp, fecha_max: pd.Timestamp) -> pd.DataFrame:
    inicio = pd.Timestamp(fecha_min.year, 1, 1)
    fin = pd.Timestamp(fecha_max.year, 12, 31)
    calendario = calendario_retail(inicio, fin)
    calendario["year"] = calendario.fecha.dt.year
    calendario["month_number"] = calendario.fecha.dt.month
    calendario["month"] = calendario.month_number.map(MESES_ES)
    calendario["year_month"] = calendario.fecha.dt.strftime("%Y-%m")
    calendario["year_month_sort"] = calendario.year * 100 + calendario.month_number
    return calendario


def cargar_modelo() -> dict[str, pd.DataFrame]:
    if not RUTA_BD.exists():
        raise FileNotFoundError(
            f"No existe la base Gold {RUTA_BD}. Ejecute EJECUTAR_COMPLETO.cmd antes de abrir el dashboard."
        )
    return _cargar_modelo_desde_gold(RUTA_BD.stat().st_mtime_ns)


@lru_cache(maxsize=2)
def _cargar_modelo_desde_gold(version_bd: int) -> dict[str, pd.DataFrame]:
    """Lee únicamente la SQLite Gold; la versión invalida la caché tras una recarga ETL."""
    del version_bd
    with closing(abrir_gold(RUTA_BD)) as conexion:
        productos = leer_tabla("DimProduct", conexion=conexion).rename(columns={"name": "producto"})
        tiendas = leer_tabla("DimStore", conexion=conexion).rename(columns={"name": "tienda"})
        ventas = leer_tabla("FactSales", conexion=conexion)
        devoluciones = leer_tabla("FactReturns", conexion=conexion)
        inventario = leer_tabla("FactInventory", conexion=conexion)
    fecha_min = min(ventas.sale_date.min(), devoluciones.return_date.min(), inventario.snapshot_date.min())
    fecha_max = max(ventas.sale_date.max(), devoluciones.return_date.max(), inventario.snapshot_date.max())
    calendario = _calendario(fecha_min, fecha_max)
    atributos_fecha = calendario.set_index("fecha")
    ventas = ventas.merge(productos, on="product_id", how="left", validate="many_to_one")
    ventas = ventas.merge(tiendas, on="store_id", how="left", validate="many_to_one")
    ventas = ventas.join(atributos_fecha, on="sale_date", validate="many_to_one")
    devoluciones = devoluciones.merge(productos, on="product_id", how="left", validate="many_to_one")
    devoluciones = devoluciones.merge(tiendas, on="store_id", how="left", validate="many_to_one")
    devoluciones = devoluciones.join(atributos_fecha, on="return_date", validate="many_to_one")
    inventario = inventario.merge(productos, on="product_id", how="left", validate="many_to_one")
    inventario = inventario.merge(tiendas, on="store_id", how="left", validate="many_to_one")
    inventario = inventario.join(atributos_fecha, on="snapshot_date", validate="many_to_one")
    return {"DimProduct": productos, "DimStore": tiendas, "DimDate": calendario,
            "FactSales": ventas, "FactReturns": devoluciones, "FactInventory": inventario}


def opciones() -> dict:
    modelo = cargar_modelo()
    calendario = modelo["DimDate"]
    fechas_min = [modelo["FactSales"].sale_date.min(), modelo["FactReturns"].return_date.min(), modelo["FactInventory"].snapshot_date.min()]
    fechas_max = [modelo["FactSales"].sale_date.max(), modelo["FactReturns"].return_date.max(), modelo["FactInventory"].snapshot_date.max()]
    return {
        "fecha_min": min(fechas_min).date(), "fecha_max": max(fechas_max).date(),
        "anios_retail": sorted(set().union(*(set(modelo[nombre].anio_retail.unique())
            for nombre in ("FactSales", "FactReturns", "FactInventory")))),
        "anios_stock": sorted(modelo["FactInventory"].year.unique().tolist()),
        "tiendas": modelo["DimStore"].tienda.sort_values().tolist(),
        "productos": modelo["DimProduct"].query("product_id != 0").producto.sort_values().tolist(),
        "categorias": modelo["DimProduct"].query("product_id != 0").category.sort_values().unique().tolist(),
    }


def _filtrar_dimensiones(df, tiendas=(), productos=(), categorias=()):
    resultado = df
    if tiendas:
        resultado = resultado[resultado.tienda.isin(tiendas)]
    if productos:
        resultado = resultado[resultado.producto.isin(productos)]
    if categorias:
        resultado = resultado[resultado.category.isin(categorias)]
    return resultado


def _redondeo_par(numerador: int, denominador: int) -> int | None:
    if denominador == 0:
        return None
    entero, resto = divmod(int(numerador), int(denominador))
    return entero + int(resto * 2 > denominador or (resto * 2 == denominador and entero % 2 == 1))


def resumen_ejecutivo(fecha_inicio: date, fecha_fin: date, tiendas=()) -> dict:
    modelo = cargar_modelo()
    inicio, fin = pd.Timestamp(fecha_inicio), pd.Timestamp(fecha_fin)
    ventas = _filtrar_dimensiones(modelo["FactSales"], tiendas=tiendas)
    ventas = ventas[ventas.sale_date.between(inicio, fin)]
    devoluciones = _filtrar_dimensiones(modelo["FactReturns"], tiendas=tiendas)
    devoluciones = devoluciones[devoluciones.return_date.between(inicio, fin)]
    inventario = _filtrar_dimensiones(modelo["FactInventory"], tiendas=tiendas)
    inventario = inventario[inventario.snapshot_date.between(inicio, fin)]
    venta = int(ventas.net_amount_clp.sum())
    transacciones = int(ventas.sale_id.nunique())
    unidades = int(ventas.quantity.sum())
    sin_identificar = int(ventas.loc[ventas.product_id.eq(0), "quantity"].sum())
    productos = ventas[ventas.product_id.ne(0)].groupby(
        ["product_id", "producto"], as_index=False
    ).quantity.sum().sort_values(["quantity", "product_id"], ascending=[False, True])
    fecha_stock = inventario.snapshot_date.max() if not inventario.empty else pd.NaT
    corte = inventario[inventario.snapshot_date.eq(fecha_stock)] if pd.notna(fecha_stock) else inventario.iloc[0:0]
    stock = int(corte.on_hand_units.sum()) if pd.notna(fecha_stock) else None
    posiciones = len(corte)
    sin_stock = int(corte.on_hand_units.eq(0).sum()) if pd.notna(fecha_stock) else None
    return {
        "ventas": venta, "transacciones": transacciones, "unidades": unidades,
        "ticket": _redondeo_par(venta, transacciones), "participacion": 100.0 if unidades else None,
        "cobertura": ((unidades - sin_identificar) / unidades * 100) if unidades else None,
        "producto_lider": productos.iloc[0].producto if not productos.empty else "Sin productos para este período",
        "devoluciones": int(devoluciones.return_id.nunique()), "unidades_devueltas": int(devoluciones.quantity.sum()),
        "reembolsos": int(devoluciones.refund_clp.sum()),
        "ventas_despues_devoluciones": venta - int(devoluciones.refund_clp.sum()),
        "fecha_stock": fecha_stock, "stock": stock, "sin_stock": sin_stock,
        "tasa_quiebre": (sin_stock / posiciones * 100) if posiciones else None,
        "ventas_mensuales": ventas.groupby(
            ["year", "month_number", "month"], as_index=False
        ).net_amount_clp.sum().sort_values(["year", "month_number"]),
        "unidades_producto": productos,
    }


def _fechas_retail(anio: int, semanas=()) -> pd.DataFrame:
    calendario = cargar_modelo()["DimDate"]
    fechas = calendario[calendario.anio_retail.eq(anio)]
    return fechas[fechas.semana_retail.isin(semanas)] if semanas else fechas


def _base_retail(nombre_hecho: str, columna_fecha: str, anio: int, semanas=(), tiendas=(), productos=(), categorias=()):
    modelo = cargar_modelo()
    fechas = _fechas_retail(anio, semanas)
    if nombre_hecho == "FactSales":
        # Un año en curso se compara solo hasta el último día cargado globalmente.
        fechas = fechas[fechas.fecha.le(modelo["FactSales"].sale_date.max())]
    actual = _filtrar_dimensiones(modelo[nombre_hecho], tiendas, productos, categorias)
    actual = actual[actual[columna_fecha].isin(fechas.fecha)]
    fechas_aa = fechas.fecha_comparable_aa.dropna()
    comparable_completo = len(fechas_aa) == len(fechas)
    hay_base_global = modelo[nombre_hecho][columna_fecha].isin(fechas_aa).any()
    anterior = _filtrar_dimensiones(modelo[nombre_hecho], tiendas, productos, categorias)
    anterior = anterior[anterior[columna_fecha].isin(fechas_aa)] if comparable_completo and hay_base_global else None
    mapa = fechas.dropna(subset=["fecha_comparable_aa"]).set_index("fecha_comparable_aa")[["semana_retail", "etiqueta_semana"]]
    return actual, anterior, mapa


def ventas_retail(anio: int, semanas=(), tiendas=(), productos=(), categorias=()) -> dict:
    actual, anterior, mapa = _base_retail("FactSales", "sale_date", anio, semanas, tiendas, productos, categorias)
    venta = int(actual.net_amount_clp.sum())
    venta_aa = int(anterior.net_amount_clp.sum()) if anterior is not None else None
    variacion = ((venta - venta_aa) / venta_aa * 100) if venta_aa else None
    meta = round(venta_aa * (1 + CRECIMIENTO_META_VENTAS), 2) if venta_aa else None
    semanal = actual.groupby(["semana_retail", "etiqueta_semana"], as_index=False).net_amount_clp.sum().rename(columns={"net_amount_clp": "actual"})
    if anterior is not None:
        equivalencias = mapa.rename(columns={"semana_retail": "semana_retail_actual", "etiqueta_semana": "etiqueta_semana_actual"})
        aa = anterior.merge(equivalencias, left_on="sale_date", right_index=True, how="inner", validate="many_to_one")
        aa = aa.groupby(["semana_retail_actual", "etiqueta_semana_actual"], as_index=False).net_amount_clp.sum()
        aa = aa.rename(columns={"semana_retail_actual": "semana_retail", "etiqueta_semana_actual": "etiqueta_semana", "net_amount_clp": "anterior"})
        semanal = semanal.merge(aa, on=["semana_retail", "etiqueta_semana"], how="outer")
    else:
        semanal["anterior"] = pd.NA
    actual_producto = actual.groupby(["product_id", "sku", "producto", "category"], as_index=False).agg(
        ventas=("net_amount_clp", "sum"), unidades=("quantity", "sum"))
    if anterior is not None:
        aa_producto = anterior.groupby("product_id", as_index=False).net_amount_clp.sum().rename(columns={"net_amount_clp": "ventas_aa"})
        actual_producto = actual_producto.merge(aa_producto, on="product_id", how="left")
    else:
        actual_producto["ventas_aa"] = pd.NA
    actual_producto["variacion_pct"] = (actual_producto.ventas - actual_producto.ventas_aa) / actual_producto.ventas_aa * 100
    actual_producto = actual_producto.sort_values(["ventas", "product_id"], ascending=[False, True])
    return {"ventas": venta, "ventas_aa": venta_aa, "variacion": variacion,
            "meta_ventas": meta, "cumplimiento_meta": venta / meta * 100 if meta else None,
            "brecha_meta": venta - meta if meta else None,
            "unidades": int(actual.quantity.sum()), "semanal": semanal.sort_values("semana_retail"),
            "productos": actual_producto}


def devoluciones_retail(anio: int, semanas=(), tiendas=(), productos=()) -> dict:
    actual, anterior, mapa = _base_retail("FactReturns", "return_date", anio, semanas, tiendas, productos, ())
    cantidad = int(actual.return_id.nunique())
    cantidad_aa = int(anterior.return_id.nunique()) if anterior is not None else None
    variacion = ((cantidad - cantidad_aa) / cantidad_aa * 100) if cantidad_aa else None
    semanal = actual.groupby(["semana_retail", "etiqueta_semana"], as_index=False).return_id.nunique().rename(columns={"return_id": "actual"})
    if anterior is not None:
        equivalencias = mapa.rename(columns={"semana_retail": "semana_retail_actual", "etiqueta_semana": "etiqueta_semana_actual"})
        aa = anterior.merge(equivalencias, left_on="return_date", right_index=True, how="inner", validate="many_to_one")
        aa = aa.groupby(["semana_retail_actual", "etiqueta_semana_actual"], as_index=False).return_id.nunique()
        aa = aa.rename(columns={"semana_retail_actual": "semana_retail", "etiqueta_semana_actual": "etiqueta_semana", "return_id": "anterior"})
        semanal = semanal.merge(aa, on=["semana_retail", "etiqueta_semana"], how="outer")
    else:
        semanal["anterior"] = pd.NA
    por_producto = actual.groupby(["product_id", "producto"], as_index=False).quantity.sum().sort_values(
        ["quantity", "product_id"], ascending=[False, True])
    detalle = actual[["return_id", "sale_id", "return_date", "tienda", "producto", "quantity", "refund_clp"]].sort_values("return_date")
    return {"devoluciones": cantidad, "devoluciones_aa": cantidad_aa, "variacion": variacion,
            "unidades": int(actual.quantity.sum()), "reembolsos": int(actual.refund_clp.sum()),
            "semanal": semanal.sort_values("semana_retail"), "productos": por_producto, "detalle": detalle}


def stock_diario(anio: int, meses=(), tiendas=(), productos=(), categorias=()) -> dict:
    inventario = _filtrar_dimensiones(cargar_modelo()["FactInventory"], tiendas, productos, categorias)
    meses_seleccionados = list(meses) if meses else list(range(1, 13))
    seleccion = inventario[inventario.year.eq(anio) & inventario.month_number.isin(meses_seleccionados)]
    fecha_corte = seleccion.snapshot_date.max() if not seleccion.empty else pd.NaT

    # Agregar una vez evita recorrer cientos de miles de filas por cada punto.
    saldos = inventario.groupby("snapshot_date").on_hand_units.sum().sort_index()
    quiebres_por_fecha = inventario.assign(agotado=inventario.on_hand_units.eq(0)).groupby("snapshot_date").agotado.sum()

    def saldo(fecha):
        if pd.isna(fecha):
            return None
        return int(saldos.loc[fecha]) if fecha in saldos.index else None

    actual = saldo(fecha_corte)
    fecha_aa = pd.Timestamp(fecha_corte) - pd.DateOffset(years=1) if pd.notna(fecha_corte) else pd.NaT
    fechas_previas = inventario.loc[inventario.snapshot_date.lt(fecha_corte), "snapshot_date"] if pd.notna(fecha_corte) else pd.Series(dtype="datetime64[ns]")
    fecha_anterior = fechas_previas.max() if not fechas_previas.empty else pd.NaT
    aa, anterior = saldo(fecha_aa), saldo(fecha_anterior)
    filas = []
    fechas = sorted(seleccion.snapshot_date.dropna().unique())
    saldos_anteriores = saldos.shift(1)
    for fecha in fechas:
        fecha = pd.Timestamp(fecha)
        valor = saldo(fecha)
        valor_aa = saldo(fecha - pd.DateOffset(years=1))
        valor_anterior = saldos_anteriores.loc[fecha]
        filas.append({"fecha_corte": fecha,
                      "stock": valor, "stock_aa": valor_aa,
                      "variacion_interanual": ((valor - valor_aa) / valor_aa * 100) if valor_aa else None,
                      "variacion_corte": int(valor - valor_anterior) if pd.notna(valor_anterior) else None,
                      "sin_stock": int(quiebres_por_fecha.loc[fecha])})
    serie = pd.DataFrame(filas, columns=[
        "fecha_corte", "stock", "stock_aa", "variacion_interanual", "variacion_corte", "sin_stock"
    ])
    corte_actual = inventario[inventario.snapshot_date.eq(fecha_corte)] if pd.notna(fecha_corte) else inventario.iloc[0:0]
    posiciones = len(corte_actual)
    sin_stock = int(corte_actual.on_hand_units.eq(0).sum()) if posiciones else None
    quiebres = corte_actual.loc[corte_actual.on_hand_units.eq(0),
        ["sku", "producto", "tienda", "on_hand_units"]].copy()
    return {"fecha_corte": fecha_corte, "stock": actual, "stock_aa": aa,
            "fecha_anterior": fecha_anterior, "stock_anterior": anterior, "quiebres": quiebres,
            "variacion_interanual": ((actual - aa) / aa * 100) if actual is not None and aa else None,
            "variacion_corte": actual - anterior if actual is not None and anterior is not None else None,
            "sin_stock": sin_stock, "tasa_quiebre": (sin_stock / posiciones * 100) if posiciones else None,
            "serie": serie}


# Compatibilidad para consumidores anteriores; la serie ahora conserva cada snapshot diario.
stock_mensual = stock_diario
