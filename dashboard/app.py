"""Dashboard Streamlit alineado con el modelo y las medidas DAX de Power BI."""
from __future__ import annotations

import sys
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from dashboard.datos import (  # noqa: E402
    MESES_ES, devoluciones_retail, opciones, resumen_ejecutivo, stock_diario, ventas_retail,
)
from dashboard.kpis import catalogo_como_filas  # noqa: E402
from dashboard.nlq import CONSULTAS_CURADAS, ErrorConsultaIA, MODELO_LOCAL, modelos_locales, ejecutar_curada, ejecutar_sql_seguro, generar_sql  # noqa: E402
from src.consumo.gold import RUTA_BD, abrir_gold  # noqa: E402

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
    anios_validos = opciones_modelo["anios_retail"]
    anio = columnas[0].selectbox("Año retail", anios_validos,
        index=anios_validos.index(2025) if 2025 in anios_validos else len(anios_validos)-1, key=f"{prefijo}_anio")
    semanas = columnas[1].multiselect("Semana retail", list(range(1, 54)), key=f"{prefijo}_semana")
    tiendas = columnas[2].multiselect("Sucursal / canal", opciones_modelo["tiendas"], key=f"{prefijo}_tienda")
    productos = columnas[3].multiselect("Producto", opciones_modelo["productos"], key=f"{prefijo}_producto")
    categorias = columnas[4].multiselect("Categoría", opciones_modelo["categorias"], key=f"{prefijo}_categoria") if incluir_categoria else []
    return anio, semanas, tiendas, productos, categorias


st.title("DataRetail 360")
st.caption("Ventas, devoluciones e inventario · consulta directa a la base Gold")
try:
    opts = opciones()
except FileNotFoundError as exc:
    st.error(str(exc)); st.stop()

with st.sidebar:
    st.subheader("Fuente de datos")
    st.caption(str(RUTA_BD.resolve()))
    with abrir_gold() as conexion:
        cobertura = conexion.execute("""SELECT MIN(f.fecha), MAX(f.fecha), COUNT(DISTINCT f.fecha)
            FROM hecho_stock_diario i JOIN dim_fecha f USING(clave_fecha)""").fetchone()
    st.write(f"Inventario: {cobertura[0]} a {cobertura[1]}")
    st.caption(f"{cobertura[2]:,} cortes diarios · lectura directa de SQLite".replace(",", "."))
    st.caption("Versión EFT · 15-12-2026 · datos sintéticos")
    if st.button("Actualizar datos"):
        st.rerun()

tabs = st.tabs(["Resumen ejecutivo", "Ventas por producto", "Devoluciones", "Stock diario", "Fichas KPI", "Consulta con IA"])

with tabs[0]:
    f1, f2 = st.columns([2, 1])
    rango = f1.date_input("Período", (opts["fecha_min"], opts["fecha_max"]), min_value=opts["fecha_min"], max_value=opts["fecha_max"], key="resumen_periodo")
    tiendas = f2.multiselect("Sucursal / canal", opts["tiendas"], key="resumen_tienda")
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
        mensual = r["ventas_mensuales"].copy()
        # Las sesiones abiertas pueden conservar la versión anterior del lector.
        if "year_month" in mensual.columns:
            fechas_mensuales = pd.to_datetime(mensual["year_month"], format="%Y-%m")
            mensual["year"] = fechas_mensuales.dt.year
            mensual["month_number"] = fechas_mensuales.dt.month
            mensual["month"] = mensual["month_number"].map(MESES_ES)
        mensual["anio"] = mensual["year"].astype(str)
        fig = px.line(mensual, x="month_number", y="net_amount_clp", color="anio", markers=True,
            category_orders={"anio": sorted(mensual["anio"].unique())},
            color_discrete_sequence=[BLUE, NAVY, ORANGE], custom_data=["anio", "month"])
        fig.update_traces(line_width=3, connectgaps=False,
            hovertemplate="%{customdata[1]} %{customdata[0]}<br>Ventas: $%{y:,.0f}<extra></extra>")
        fig.update_xaxes(tickmode="array", tickvals=list(MESES_ES), ticktext=list(MESES_ES.values()),
            range=[0.75, 12.25])
        st.plotly_chart(figura(fig, "Ventas mensuales por año", "CLP"), width="stretch")
        st.caption("Comparación por año calendario. Los meses sin ventas no se completan con ceros; octubre de 2026 incluye datos hasta el día 30.")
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
                f"<b>Complicación.</b> Los reembolsos suman {clp(r['reembolsos'])}; el último corte tiene {entero(r['sin_stock'])} combinaciones sucursal-producto agotadas. "
                "<b>Decisión.</b> Revise las pestañas de producto y stock para localizar las excepciones antes de priorizar reposición.</div>", unsafe_allow_html=True)

with tabs[1]:
    anio, semanas, tiendas, productos, categorias = filtros_retail("ventas", opts, True)
    v = ventas_retail(anio, semanas, tiendas, productos, categorias)
    c = st.columns(4)
    c[0].metric("Ventas (CLP)", clp(v["ventas"]))
    c[1].metric("Ventas año anterior (CLP)", clp(v["ventas_aa"]))
    c[2].metric("Variación interanual", pct(v["variacion"]))
    c[3].metric("Unidades vendidas", entero(v["unidades"]))
    meta, cumplimiento = st.columns(2)
    meta.metric("Meta de ventas (+15% vs. año anterior)", clp(v["meta_ventas"]))
    cumplimiento.metric("Cumplimiento de la meta", pct(v["cumplimiento_meta"]))
    st.caption("Meta = ventas en fechas retail comparables del año anterior × 1,15. "
               "Un año en curso se compara hasta el último día de ventas cargado. "
               "Sin base anterior positiva, la meta queda sin base comparable.")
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
    st.caption("La semana 1 contiene el 1 de enero y comienza el lunes anterior o ese mismo día. La comparación usa la misma semana y día del año retail anterior; sin base comparable, el indicador queda vacío.")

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
    tiendas = filtros[2].multiselect("Sucursal / canal", opts["tiendas"], key="stock_tienda")
    productos = filtros[3].multiselect("Producto", opts["productos"], key="stock_producto")
    categorias = filtros[4].multiselect("Categoría", opts["categorias"], key="stock_categoria")
    s = stock_diario(anio, meses, tiendas, productos, categorias)
    c = st.columns(4)
    c[0].metric("Stock al último corte", entero(s["stock"]), s["fecha_corte"].strftime("%d-%m-%Y") if pd.notna(s["fecha_corte"]) else None)
    c[1].metric("Stock misma fecha año anterior", entero(s["stock_aa"]))
    c[2].metric("Variación interanual", pct(s["variacion_interanual"]))
    c[3].metric("Variación vs. corte anterior", entero(s["variacion_corte"]))
    if pd.notna(s["fecha_anterior"]):
        st.caption(f"Variación = {entero(s['stock'])} ({s['fecha_corte']:%d-%m-%Y}) − "
                   f"{entero(s['stock_anterior'])} ({s['fecha_anterior']:%d-%m-%Y}) = "
                   f"{entero(s['variacion_corte'])} unidades. Se usa el corte inmediatamente anterior, "
                   "aunque esté fuera del mes seleccionado.")
    izquierda, derecha = st.columns([1.5, 1])
    with izquierda:
        fig = go.Figure()
        fig.add_scatter(x=s["serie"].fecha_corte, y=s["serie"].stock, name="Stock disponible", line=dict(color=BLUE, width=3))
        st.plotly_chart(figura(fig, "Stock por corte diario", "Unidades"), width="stretch")
    with derecha:
        fig = px.bar(s["serie"], x="fecha_corte", y="variacion_corte")
        fig.update_traces(marker_color=BLUE, hovertemplate="%{x}<br>Cambio: %{y:+,.0f}<extra></extra>")
        st.plotly_chart(figura(fig, "Cambio frente al corte anterior", "Unidades"), width="stretch")
    st.subheader("Detalle diario del stock")
    tabla = s["serie"].rename(columns={"fecha_corte": "Fecha de corte", "stock": "Stock disponible", "stock_aa": "Stock año anterior", "variacion_interanual": "Variación interanual (%)", "variacion_corte": "Variación vs. corte anterior", "sin_stock": "Productos/tienda sin stock"})
    st.dataframe(tabla, width="stretch", hide_index=True)
    st.subheader("Productos y sucursales sin stock al último corte")
    st.caption(f"Corte: {s['fecha_corte']:%d-%m-%Y}" if pd.notna(s["fecha_corte"]) else "Sin corte disponible")
    st.dataframe(s["quiebres"].rename(columns={"sku": "Código", "producto": "Producto",
        "tienda": "Sucursal / canal", "on_hand_units": "Stock disponible"}),
        width="stretch", hide_index=True)
    st.caption("Cada punto es un snapshot diario de la base Gold. El total muestra el último corte seleccionado, sin sumar fechas. Si no existe historia anual comparable, el indicador queda sin base.")

with tabs[4]:
    st.subheader("Fichas de KPI")
    st.dataframe(pd.DataFrame(catalogo_como_filas()), width="stretch", hide_index=True)
    st.info("Los umbrales son reglas de gestión del caso académico y requieren aprobación de los responsables antes de producción.")

with tabs[5]:
    st.subheader("Consulta en lenguaje natural y validación")
    modo = st.radio("Modo", ["Preguntas curadas (verificable)", "IA local gratuita (Ollama)"], horizontal=True)
    if modo.startswith("Preguntas"):
        pregunta = st.selectbox("Pregunta de negocio", list(CONSULTAS_CURADAS))
        if st.button("Ejecutar consulta validada", type="primary"):
            sql, resultado, validacion = ejecutar_curada(pregunta)
            st.code(sql.strip(), language="sql")
            (st.success if validacion.valido else st.error)(f"{validacion.nivel}: {' '.join(validacion.mensajes)}")
            st.dataframe(resultado, width="stretch", hide_index=True)
    else:
        st.session_state.pop('openai_api_key', None)
        try:
            disponibles = modelos_locales()
            disponible = bool(disponibles)
        except ErrorConsultaIA as exc:
            disponibles, disponible = [], False
            st.info(str(exc))
        modelo = st.selectbox('Modelo local', disponibles or [MODELO_LOCAL], key='modelo_ollama')
        st.caption("Generación en este equipo, sin API key ni cobro por consulta. Primera respuesta: puede cargar el modelo en memoria. Espera máxima de red local: 90 s; SQL: 5 s.")
        if not disponible:
            st.info('Instale/inicie Ollama y descargue el modelo con PREPARAR_IA_LOCAL.cmd.')
        with st.form("consulta_generativa"):
            pregunta = st.text_input("Pregunta", key="pregunta_ia", placeholder="Ej.: ¿Cuál es el stock del último corte?")
            enviar = st.form_submit_button("Generar, validar y ejecutar", type="primary", disabled=not disponible)
        if enviar and pregunta.strip():
            st.session_state.pop("resultado_ia", None)
            st.session_state["revision_negocio_ia"] = False
            inicio = time.monotonic()
            try:
                with st.status("1/2 · Generando SQL con el modelo local…", expanded=True) as estado:
                    propuesta = generar_sql(pregunta.strip(), model=modelo)
                    st.write("2/2 · Validando y ejecutando SQL sobre Gold…")
                    resultado, validacion = ejecutar_sql_seguro(propuesta.sql)
                    estado.update(label="Consulta finalizada" if validacion.valido else "SQL rechazado por los controles",
                        state="complete" if validacion.valido else "error", expanded=False)
                st.session_state["resultado_ia"] = {
                    "origen": "Ollama local real", "fecha_utc": datetime.now(timezone.utc).isoformat(),
                    "modelo": modelo.strip(), "pregunta": pregunta.strip(), "sql": propuesta.sql,
                    "explicacion": propuesta.explicacion, "supuestos": propuesta.supuestos,
                    "duracion_segundos": round(time.monotonic() - inicio, 2),
                    "validacion_estructural": validacion.valido, "mensajes": list(validacion.mensajes),
                    "resultado": json.loads(resultado.to_json(orient="records", date_format="iso")),
                    "base": str(RUTA_BD.resolve()), "version_bd_mtime_ns": RUTA_BD.stat().st_mtime_ns,
                }
            except ErrorConsultaIA as exc:
                st.error(f"{exc.codigo}: {exc}")
            except Exception:
                st.error("ERROR_LOCAL: no se completó la consulta. Compruebe la base Gold y las dependencias del entorno.")
        elif enviar:
            st.info("Escriba una pregunta antes de enviar.")
        evidencia = st.session_state.get("resultado_ia")
        if evidencia and evidencia.get('origen') != 'Ollama local real':
            evidencia = None
        if evidencia:
            st.write(evidencia["explicacion"])
            st.code(evidencia["sql"], language="sql")
            (st.success if evidencia["validacion_estructural"] else st.error)(" ".join(evidencia["mensajes"]))
            if evidencia["supuestos"]:
                st.warning("Supuestos: " + "; ".join(evidencia["supuestos"]))
            if 'stock' in evidencia['sql'].lower():
                st.info('Regla confirmada de Gold: disponible = físico − reservado y puede ser cero, nunca negativo. Revise cualquier supuesto del modelo que contradiga esta regla.')
            if evidencia["validacion_estructural"]:
                st.dataframe(pd.DataFrame(evidencia["resultado"]), width="stretch", hide_index=True)
            st.caption(f"Duración de generación y SQL: {evidencia['duracion_segundos']} s. Máximo 200 filas.")
            revisada = st.checkbox("Contrasté el resultado con SQL de referencia y revisé fechas, grano, filtros y supuestos.", key="revision_negocio_ia")
            exportable = dict(evidencia, validacion_negocio_confirmada_por_usuario=revisada)
            st.download_button("Descargar evidencia de la consulta", json.dumps(exportable, ensure_ascii=False, indent=2),
                file_name="evidencia_consulta_ia.json", mime="application/json")
        st.warning("La validación estructural no garantiza una interpretación correcta. Revise SQL, calendario, grano y filtros antes de decidir.")

st.divider()
st.caption("Fuente: resultados/dataretail360.sqlite · capa Gold · calendario retail para ventas/devoluciones · snapshots diarios para inventario")
