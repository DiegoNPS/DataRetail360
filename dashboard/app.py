"""Dashboard Streamlit alineado con el modelo y las medidas DAX de Power BI."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from dashboard.datos import (  # noqa: E402
    MESES_ES, devoluciones_retail, opciones, resumen_ejecutivo, stock_mensual, ventas_retail,
)
from dashboard.kpis import catalogo_como_filas  # noqa: E402
from dashboard.nlq import CONSULTAS_CURADAS, ejecutar_curada, ejecutar_sql_seguro, generar_sql  # noqa: E402

NAVY, TEAL, BLUE, ORANGE, GOLD, GRAY = "#0F2C4C", "#0E8C84", "#1F77B4", "#FF7F0E", "#C8860D", "#9AA7B2"
st.set_page_config(page_title="DataRetail 360", page_icon="📊", layout="wide")
st.markdown("""
<style>
.block-container{padding-top:1.2rem;padding-bottom:2rem} h1,h2,h3{color:#0F2C4C}
[data-testid="stMetric"]{background:#F5F7F9;border-left:5px solid #0E8C84;padding:.75rem 1rem;border-radius:.45rem;min-height:126px}
[data-testid="stMetricLabel"]{font-weight:700;color:#0F2C4C}[data-testid="stMetricValue"]{color:#0F2C4C!important}
[data-testid="stMetricDelta"]{color:#52606D!important}[data-testid="stMetricDelta"] svg{display:none}
.story{background:#EDF6F5;border-left:5px solid #0E8C84;padding:1rem 1.2rem;border-radius:.4rem;color:#0F2C4C}
@media(max-width:900px){[data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.75rem}
[data-testid="stColumn"],[data-testid="column"]{min-width:240px!important;flex:1 1 240px!important;width:auto!important}}
</style>""", unsafe_allow_html=True)


def clp(valor):
    if valor is None or pd.isna(valor):
        return "Sin base"
    valor = float(valor)
    if abs(valor) >= 1_000_000_000:
        return f"${valor/1_000_000_000:,.2f} mil MM".replace(",", "X").replace(".", ",").replace("X", ".")
    if abs(valor) >= 1_000_000:
        return f"${valor/1_000_000:,.1f} mill.".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"${valor:,.0f}".replace(",", ".")


def entero(valor):
    return "Sin datos" if valor is None or pd.isna(valor) else f"{int(valor):,}".replace(",", ".")


def pct(valor):
    return "Sin base comparable" if valor is None or pd.isna(valor) else f"{valor:,.1f}%".replace(",", "X").replace(".", ",").replace("X", ".")


def figura(fig, titulo, eje_y=""):
    fig.update_layout(title=dict(text=titulo, font=dict(size=18, color=NAVY)), template="plotly_white",
                      colorway=[BLUE, NAVY, TEAL, ORANGE, GOLD], margin=dict(l=20, r=20, t=65, b=25),
                      legend_title_text="", hoverlabel=dict(namelength=-1))
    fig.update_xaxes(showgrid=False, title_text="")
    fig.update_yaxes(gridcolor="#E6EAED", rangemode="tozero", title_text=eje_y)
    return fig


def filtros_retail(prefijo, opciones_modelo, incluir_categoria=True):
    columnas = st.columns(5 if incluir_categoria else 4)
    anios_validos = [a for a in opciones_modelo["anios_retail"] if a in (2024, 2025)]
    anio = columnas[0].selectbox("Año retail", anios_validos, index=anios_validos.index(2025), key=f"{prefijo}_anio")
    semanas = columnas[1].multiselect("Semana retail", list(range(1, 54)), key=f"{prefijo}_semana")
    tiendas = columnas[2].multiselect("Tienda", opciones_modelo["tiendas"], key=f"{prefijo}_tienda")
    productos = columnas[3].multiselect("Producto", opciones_modelo["productos"], key=f"{prefijo}_producto")
    categorias = columnas[4].multiselect("Categoría", opciones_modelo["categorias"], key=f"{prefijo}_categoria") if incluir_categoria else []
    return anio, semanas, tiendas, productos, categorias


st.title("DataRetail 360")
st.caption("Ventas, devoluciones e inventario · medidas conciliadas con Power BI")
try:
    opts = opciones()
except FileNotFoundError as exc:
    st.error(str(exc)); st.stop()

tabs = st.tabs(["Resumen ejecutivo", "Ventas por producto", "Devoluciones", "Stock mensual", "Fichas KPI", "Consulta con IA"])

with tabs[0]:
    f1, f2 = st.columns([2, 1])
    rango = f1.date_input("Período", (opts["fecha_min"], opts["fecha_max"]), min_value=opts["fecha_min"], max_value=opts["fecha_max"], key="resumen_periodo")
    tiendas = f2.multiselect("Tienda", opts["tiendas"], key="resumen_tienda")
    if not isinstance(rango, (tuple, list)) or len(rango) != 2:
        st.info("Seleccione una fecha inicial y una fecha final."); st.stop()
    r = resumen_ejecutivo(rango[0], rango[1], tiendas)
    c = st.columns(6)
    c[0].metric("Ventas netas (CLP)", clp(r["ventas"]))
    c[1].metric("Transacciones", entero(r["transacciones"]))
    c[2].metric("Participación en unidades", pct(r["participacion"]))
    c[3].metric("Ticket promedio (CLP)", clp(r["ticket"]))
    c[4].metric("Producto líder en unidades", r["producto_lider"])
    c[5].metric("Unidades identificadas", pct(r["cobertura"]))
    izquierda, derecha = st.columns([1.2, 1])
    with izquierda:
        fig = px.line(r["ventas_mensuales"], x="year_month", y="net_amount_clp", markers=True)
        fig.update_traces(line_color=BLUE, line_width=3, hovertemplate="%{x}<br>Ventas: $%{y:,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Ventas mensuales", "CLP"), width="stretch")
    with derecha:
        top = r["unidades_producto"].head(12).sort_values("quantity")
        fig = px.bar(top, x="quantity", y="producto", orientation="h", text_auto=True)
        fig.update_traces(marker_color=BLUE, hovertemplate="%{y}<br>Unidades: %{x:,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Unidades vendidas por producto"), width="stretch")
    c = st.columns(7)
    c[0].metric("Devoluciones", entero(r["devoluciones"]))
    c[1].metric("Unidades devueltas", entero(r["unidades_devueltas"]))
    c[2].metric("Reembolsos (CLP)", clp(r["reembolsos"]))
    c[3].metric("Ventas después de devoluciones", clp(r["ventas_despues_devoluciones"]))
    c[4].metric("Stock disponible", entero(r["stock"]))
    c[5].metric("Posiciones sin stock", entero(r["sin_stock"]), f"{pct(r['tasa_quiebre'])} del corte")
    c[6].metric("Último corte de inventario", r["fecha_stock"].strftime("%d-%m-%Y") if pd.notna(r["fecha_stock"]) else "Sin corte")
    st.markdown(f"<div class='story'><b>Situación.</b> El período registra {clp(r['ventas'])} en ventas y {entero(r['transacciones'])} transacciones. "
                f"<b>Complicación.</b> Los reembolsos suman {clp(r['reembolsos'])}; el último corte tiene {entero(r['sin_stock'])} combinaciones tienda-producto agotadas. "
                "<b>Decisión.</b> Revise las pestañas de producto y stock para localizar las excepciones antes de priorizar reposición.</div>", unsafe_allow_html=True)

with tabs[1]:
    anio, semanas, tiendas, productos, categorias = filtros_retail("ventas", opts, True)
    v = ventas_retail(anio, semanas, tiendas, productos, categorias)
    c = st.columns(4)
    c[0].metric("Ventas (CLP)", clp(v["ventas"]))
    c[1].metric("Ventas año anterior (CLP)", clp(v["ventas_aa"]))
    c[2].metric("Variación interanual", pct(v["variacion"]))
    c[3].metric("Unidades vendidas", entero(v["unidades"]))
    izquierda, derecha = st.columns([1, 1.5])
    with izquierda:
        top = v["productos"].head(10).sort_values("ventas")
        fig = px.bar(top, x="ventas", y="producto", orientation="h")
        fig.update_traces(marker_color=BLUE, hovertemplate="%{y}<br>Ventas: $%{x:,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Ventas por producto"), width="stretch")
    with derecha:
        fig = go.Figure()
        fig.add_scatter(x=v["semanal"].etiqueta_semana, y=v["semanal"].actual, name="Año seleccionado", line=dict(color=BLUE, width=3))
        fig.add_scatter(x=v["semanal"].etiqueta_semana, y=v["semanal"].anterior, name="Año anterior", line=dict(color=NAVY, width=3))
        st.plotly_chart(figura(fig, "Ventas por semana retail", "CLP"), width="stretch")
    st.subheader("Detalle de ventas por producto")
    tabla = v["productos"].rename(columns={"sku": "SKU", "producto": "Producto", "category": "Categoría", "ventas": "Ventas (CLP)", "ventas_aa": "Año anterior (CLP)", "variacion_pct": "Variación interanual (%)", "unidades": "Unidades"})
    st.dataframe(tabla.drop(columns=["product_id"]), width="stretch", hide_index=True)
    st.caption("Semana 1 comienza el primer lunes de enero. La comparación usa la misma semana y día del año retail anterior; sin base comparable, el indicador queda vacío.")

with tabs[2]:
    anio, semanas, tiendas, productos, _ = filtros_retail("devol", opts, False)
    d = devoluciones_retail(anio, semanas, tiendas, productos)
    c = st.columns(4)
    c[0].metric("Devoluciones", entero(d["devoluciones"]))
    c[1].metric("Unidades devueltas", entero(d["unidades"]))
    c[2].metric("Reembolsos (CLP)", clp(d["reembolsos"]))
    c[3].metric("Variación interanual", pct(d["variacion"]))
    izquierda, derecha = st.columns(2)
    with izquierda:
        top = d["productos"].head(10).sort_values("quantity")
        fig = px.bar(top, x="quantity", y="producto", orientation="h")
        fig.update_traces(marker_color=ORANGE, hovertemplate="%{y}<br>Unidades: %{x:,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Unidades devueltas por producto"), width="stretch")
    with derecha:
        fig = go.Figure()
        fig.add_scatter(x=d["semanal"].etiqueta_semana, y=d["semanal"].actual, name="Año seleccionado", line=dict(color=BLUE, width=3))
        fig.add_scatter(x=d["semanal"].etiqueta_semana, y=d["semanal"].anterior, name="Año anterior", line=dict(color=NAVY, width=3))
        st.plotly_chart(figura(fig, "Devoluciones por semana retail", "Eventos"), width="stretch")
    st.subheader("Detalle de devoluciones")
    tabla = d["detalle"].rename(columns={"return_id": "ID devolución", "sale_id": "ID venta", "return_date": "Fecha devolución", "tienda": "Tienda", "producto": "Producto", "quantity": "Unidades", "refund_clp": "Reembolso (CLP)"})
    st.dataframe(tabla, width="stretch", hide_index=True)

with tabs[3]:
    filtros = st.columns(5)
    anio = filtros[0].selectbox("Año calendario", opts["anios_stock"], index=opts["anios_stock"].index(2025), key="stock_anio")
    meses = filtros[1].multiselect("Mes", list(range(1, 13)), format_func=lambda m: MESES_ES[m], key="stock_mes")
    tiendas = filtros[2].multiselect("Tienda", opts["tiendas"], key="stock_tienda")
    productos = filtros[3].multiselect("Producto", opts["productos"], key="stock_producto")
    categorias = filtros[4].multiselect("Categoría", opts["categorias"], key="stock_categoria")
    s = stock_mensual(anio, meses, tiendas, productos, categorias)
    c = st.columns(4)
    c[0].metric("Stock al último corte", entero(s["stock"]), s["fecha_corte"].strftime("%d-%m-%Y") if pd.notna(s["fecha_corte"]) else None)
    c[1].metric("Stock mismo mes año anterior", entero(s["stock_aa"]))
    c[2].metric("Variación interanual", pct(s["variacion_interanual"]))
    c[3].metric("Variación vs. mes anterior", entero(s["variacion_mensual"]))
    izquierda, derecha = st.columns([1.5, 1])
    with izquierda:
        fig = go.Figure()
        fig.add_scatter(x=s["serie"].mes, y=s["serie"].stock, name="Año seleccionado", line=dict(color=BLUE, width=3))
        fig.add_scatter(x=s["serie"].mes, y=s["serie"].stock_aa, name="Año anterior", line=dict(color=NAVY, width=3))
        st.plotly_chart(figura(fig, "Stock al cierre mensual", "Unidades"), width="stretch")
    with derecha:
        fig = px.bar(s["serie"], x="mes", y="variacion_mensual")
        fig.update_traces(marker_color=BLUE, hovertemplate="%{x}<br>Cambio: %{y:+,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Cambio frente al mes anterior", "Unidades"), width="stretch")
    st.subheader("Detalle mensual del stock")
    tabla = s["serie"].rename(columns={"mes": "Mes", "fecha_corte": "Fecha de corte", "stock": "Stock cierre", "stock_aa": "Stock año anterior", "variacion_interanual": "Variación interanual (%)", "variacion_mensual": "Variación mensual", "sin_stock": "Productos/tienda sin stock"})
    st.dataframe(tabla.drop(columns=["mes_numero"]), width="stretch", hide_index=True)
    st.caption("El total muestra el último corte seleccionado, sin sumar meses. La variación es una diferencia entre saldos y no desglosa compras, ventas, transferencias ni ajustes.")

with tabs[4]:
    st.subheader("Fichas de KPI")
    st.dataframe(pd.DataFrame(catalogo_como_filas()), width="stretch", hide_index=True)
    st.info("Los umbrales son reglas de gestión del caso académico y requieren aprobación de los responsables antes de producción.")

with tabs[5]:
    st.subheader("Consulta en lenguaje natural y validación")
    modo = st.radio("Modo", ["Preguntas curadas (verificable)", "Generación con OpenAI API"], horizontal=True)
    if modo.startswith("Preguntas"):
        pregunta = st.selectbox("Pregunta de negocio", list(CONSULTAS_CURADAS))
        if st.button("Ejecutar consulta validada", type="primary"):
            sql, resultado, validacion = ejecutar_curada(pregunta)
            st.code(sql.strip(), language="sql")
            (st.success if validacion.valido else st.error)(f"{validacion.nivel}: {' '.join(validacion.mensajes)}")
            st.dataframe(resultado, width="stretch", hide_index=True)
    else:
        pregunta = st.text_input("Pregunta", placeholder="Ej.: ¿Qué productos vendieron más en el año retail 2025?")
        if st.button("Generar, validar y ejecutar", type="primary", disabled=not pregunta):
            try:
                propuesta = generar_sql(pregunta)
                st.write(propuesta.explicacion); st.code(propuesta.sql, language="sql")
                resultado, validacion = ejecutar_sql_seguro(propuesta.sql)
                (st.success if validacion.valido else st.error)(f"Validación {validacion.nivel}: {' '.join(validacion.mensajes)}")
                if propuesta.supuestos:
                    st.warning("Supuestos declarados: " + "; ".join(propuesta.supuestos))
                if validacion.valido:
                    st.dataframe(resultado, width="stretch", hide_index=True)
            except Exception as exc:
                st.error(f"No fue posible completar la consulta: {exc}")
        st.warning("La validación estructural no garantiza una interpretación correcta. Revise SQL, calendario, grano y filtros antes de decidir.")

st.divider()
st.caption("Fuente: modelo Power BI DataRetail · calendario retail para ventas/devoluciones · calendario mensual para inventario")
