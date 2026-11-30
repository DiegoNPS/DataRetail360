"""Genera glosarios Markdown y HTML por pestaña desde el modelo documentado y PBIX."""
from collections import defaultdict
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile

from dashboard.kpis import catalogo_como_filas


def generar(raiz):
    raiz = Path(raiz)
    carpeta = raiz / "datos/powerbi"
    modelo = json.loads((carpeta / "modelo_documentado.json").read_text(encoding="utf-8"))
    explicaciones = json.loads((carpeta / "descripciones_medidas.json").read_text(encoding="utf-8"))
    pbix = carpeta / "powerbi_dataretail.pbix"
    medidas = {m["name"]: dict(m, tabla=t["name"]) for t in modelo["tables"] for m in t["measures"]}
    dependencias = {n: set(re.findall(r"\[([^\]]+)\]", m["expression"])) & medidas.keys() for n, m in medidas.items()}
    with ZipFile(pbix) as archivo:
        informe = {n: json.loads(archivo.read(n)) for n in archivo.namelist()
                   if n.startswith("Report/definition/") and n.endswith(".json")}
    base = "Report/definition/pages/"
    paginas = [(p, informe[base+p+"/page.json"]["displayName"])
               for p in informe[base+"pages.json"]["pageOrder"]]
    usos = defaultdict(lambda: defaultdict(list))

    def referencias(nodo):
        encontrados = set()
        if isinstance(nodo, dict):
            if "Measure" in nodo:
                nombre = nodo["Measure"].get("Property")
                if nombre in medidas:
                    encontrados.add(nombre)
            for valor in nodo.values():
                encontrados |= referencias(valor)
        elif isinstance(nodo, list):
            for valor in nodo:
                encontrados |= referencias(valor)
        return encontrados

    tipos = {"cardVisual": "tarjeta", "lineChart": "gráfico de líneas", "barChart": "gráfico de barras",
             "columnChart": "gráfico de columnas", "tableEx": "tabla"}
    for identificador, _ in paginas:
        visuales = [d for n, d in informe.items() if n.startswith(base+identificador+"/visuals/") and n.endswith("visual.json")]
        for doc in sorted(visuales, key=lambda d: (d["position"]["y"], d["position"]["x"])):
            v = doc.get("visual", {})
            titulo = v.get("visualContainerObjects", {}).get("title", [{}])[0].get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "").strip("'")
            if not titulo:
                titulo = " / ".join(p.get("displayName", p.get("queryRef", "")) for r in v.get("query", {}).get("queryState", {}).values() for p in r.get("projections", []))
            for nombre in sorted(referencias(doc)):
                usos[identificador][nombre].append(f"{tipos.get(v.get('visualType'), v.get('visualType'))}: {titulo}")

    def cierre(nombres):
        resultado = set(nombres)
        pendientes = list(nombres)
        while pendientes:
            for auxiliar in dependencias[pendientes.pop()] - resultado:
                resultado.add(auxiliar)
                pendientes.append(auxiliar)
        return resultado

    usados = set().union(*(cierre(usos[p]) for p, _ in paginas))
    md = ["# Glosario de Power BI por pestaña", "", "Revisión: 30-11-2026 · rama `alvaro`.", "",
          f"Informe: `datos/powerbi/powerbi_dataretail.pbix`. Modelo: **{len(medidas)} medidas DAX y {len(modelo['tables'])} tablas**.", "",
          "Las fórmulas proceden de `datos/powerbi/modelo_documentado.json`, exportado del modelo local. Las ubicaciones se leen de los visuales del PBIX guardado, incluidos filtros y ordenaciones.", "",
          "Este documento se entrega aparte del informe. Para conectar y actualizar los datos, consultar [la guía de conexión](../datos/powerbi/CONEXION_GOLD.md).",
          "", "## Cómo interpretar las cifras", "",
          "- Ventas netas CLP y Ventas de productos suman ventas tras descuentos, antes de reembolsos. Ventas después de devoluciones CLP resta los reembolsos fechados en el período.",
          "- Una transacción es un comprobante distinto identificado por sistema de origen e ID; las filas de venta son líneas, no tickets.",
          "- Los porcentajes DAX son razones: 0,0747 se presenta como 7,47%. Las tarjetas muestran los importes completos; la meta conserva dos decimales.",
          "- Año calendario y año retail son filtros diferentes. La comparación mensual del resumen usa año calendario; las páginas semanales usan año retail.",
          "- El inventario es un saldo. Se suman posiciones de producto y tienda en una fecha; no se suman saldos entre fechas.", ""]
    partes = ["<h1>Glosario de Power BI por pestaña</h1>", f"<p>Revisión: 30-11-2026 · rama <code>alvaro</code> · {len(medidas)} medidas · {len(modelo['tables'])} tablas.</p>",
              "<p>Fórmulas exportadas del modelo y ubicaciones obtenidas del informe guardado. Documento separado del PBIX.</p>",
              "<p><a href='../datos/powerbi/CONEXION_GOLD.md'>Guía de conexión a SQLite</a></p>",
              "<nav>" + " · ".join(f"<a href='#pagina-{i}'>{escape(nombre)}</a>" for i, (_, nombre) in enumerate(paginas, 1)) + "</nav>"]

    def ficha(nombre, ubicacion):
        m = medidas[nombre]
        e = explicaciones[nombre]
        deps = ", ".join(sorted(dependencias[nombre])) or "Ninguna medida auxiliar."
        campos = sorted(set(re.findall(r"\b(\w+)\[([^\]]+)\]", m["expression"])))
        campos = ", ".join(f"{t}[{c}]" for t, c in campos if t in {x["name"] for x in modelo["tables"]} and c not in medidas) or "Se obtiene a través de las medidas auxiliares."
        md.extend([f"### {nombre}", "", f"**Tabla:** `{m['tabla']}`. **Estado al exportar:** {m['state']}.", "",
                   f"**Qué hace:** {e['explicacion']}", "", f"**Dónde se utiliza:** {ubicacion}", "",
                   f"**Filtros y precauciones:** {e['detalle']}", "", f"**Depende de:** {deps}", "",
                   f"**Campos de origen:** {campos}", "", f"**Formato:** `{m['formatString']}`", "",
                   "```dax", m["expression"].strip(), "```", ""])
        partes.append(f"<article><h3>{escape(nombre)}</h3><p><b>Tabla:</b> <code>{escape(m['tabla'])}</code> · <b>Estado:</b> {escape(m['state'])}</p>"
            f"<p>{escape(e['explicacion'])}</p><p><b>Uso:</b> {escape(ubicacion)}</p><p><b>Filtros y precauciones:</b> {escape(e['detalle'])}</p>"
            f"<p><b>Depende de:</b> {escape(deps)}</p><p><b>Campos:</b> {escape(campos)}</p><p><b>Formato:</b> <code>{escape(m['formatString'])}</code></p>"
            f"<details><summary>Ver fórmula DAX exacta</summary><pre><code>{escape(m['expression'].strip())}</code></pre></details></article>")

    for numero, (identificador, titulo) in enumerate(paginas, 1):
        directas = usos[identificador]
        auxiliares = cierre(directas) - directas.keys()
        md.extend([f"## {numero}. {titulo}", "", "### Medidas utilizadas en visuales, filtros u ordenaciones", ""])
        partes.append(f"<section id='pagina-{numero}'><h2>{numero}. {escape(titulo)}</h2>")
        for nombre in directas:
            ficha(nombre, "; ".join(dict.fromkeys(directas[nombre])))
        if auxiliares:
            md.extend(["### Medidas auxiliares de esta pestaña", ""])
            partes.append("<h3>Medidas auxiliares</h3>")
            for nombre in sorted(auxiliares):
                consumidores = ", ".join(sorted(n for n in cierre(directas) if nombre in dependencias[n]))
                ficha(nombre, f"Auxiliar de: {consumidores}. No necesita aparecer como tarjeta para participar en el cálculo.")
        partes.append("</section>")

    md.extend(["## Medidas definidas sin uso en el informe actual", "",
               "Se incluyen para que el inventario sea completo. No están asignadas a visuales ni alimentan medidas utilizadas. No se han eliminado como parte de esta documentación.", ""])
    partes.append("<h2>Medidas definidas sin uso en el informe actual</h2>")
    for nombre in sorted(medidas.keys() - usados):
        ficha(nombre, "Sin uso directo ni indirecto en las cuatro pestañas actuales.")

    calendario = next(t for t in modelo["tables"] if t["name"] == "DimDate")["partitions"][0]["expression"]
    texto_calendario = ("La semana 1 contiene el 1 de enero y comienza el lunes anterior o ese mismo día. "
        "30-12-2024 = 2025/S01; 06-01-2025 = 2025/S02; 29-12-2025 = 2026/S01. "
        "2024, 2025 y 2026 tienen 52 semanas retail. Algunos años tienen 53: si la semana no tiene equivalente anterior, FechaComparableAA queda vacía. "
        "El calendario cubre años completos aunque los hechos terminen el 30-10-2026.")
    md.extend(["## Calendario calculado DimDate", "", texto_calendario, "",
        "| Campo | Significado |", "|---|---|",
        "| Date / Year / Month / MonthNumber | Fecha, año y mes calendario; Month se ordena por MonthNumber. |",
        "| YearMonth / YearMonthSort | Período calendario y clave numérica para ordenarlo. |",
        "| AnioRetail / SemanaRetail / EtiquetaSemana | Año comercial, semana y etiqueta S01–S53. |",
        "| InicioSemana / FinSemana | Lunes y domingo de la semana prevista; el corte disponible puede ser anterior al domingo. |",
        "| FechaComparableAA | Mismo número de semana retail y mismo día de la semana en el año anterior. |", "",
        "```dax", calendario.strip(), "```", ""])
    partes.extend(["<h2>Calendario calculado DimDate</h2>", f"<p>{escape(texto_calendario)}</p>",
        f"<details><summary>Ver DAX de la tabla calendario</summary><pre>{escape(calendario.strip())}</pre></details>"])
    md.extend(["## Catálogo de seis KPI", "", "Las fichas completas viven en `dashboard/kpis.py`; su origen es el mismo modelo Gold. La ficha de stock de Streamlit es diaria; la pestaña de Power BI presenta cierres semanales.", "",
        "| ID | KPI | Meta | Alerta | Responsable |", "|---|---|---|---|---|"])
    partes.append("<h2>Catálogo de seis KPI</h2><table><tr><th>ID</th><th>KPI</th><th>Meta</th><th>Alerta</th><th>Responsable</th></tr>")
    for k in catalogo_como_filas():
        valores = [k[c] for c in ("id", "nombre", "meta", "alerta", "dueno")]
        md.append("| " + " | ".join(valores) + " |")
        partes.append("<tr>" + "".join(f"<td>{escape(v)}</td>" for v in valores) + "</tr>")
    partes.append("</table>")
    fuentes = [("FactSales", "vista_detalle_ventas", "Línea de comprobante"), ("FactReturns", "vista_detalle_devoluciones", "Evento de devolución"),
               ("FactInventory", "vista_stock_tiendas", "Fecha × producto × tienda"), ("DimProduct", "dim_producto", "Producto"), ("DimStore", "dim_sucursal_canal", "Sucursal/canal"), ("DimDate", "Tabla calculada DAX", "Día")]
    md.extend(["", "## Fuentes y grano de los datos", "", "| Tabla Power BI | Fuente | Grano |", "|---|---|---|"])
    partes.append("<h2>Fuentes y grano de los datos</h2><table><tr><th>Power BI</th><th>Fuente</th><th>Grano</th></tr>")
    for fila in fuentes:
        md.append("| " + " | ".join(fila) + " |")
        partes.append("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in fila) + "</tr>")
    partes.append("</table>")
    huella = sha256(pbix.read_bytes()).hexdigest()
    md.extend(["", "La fuente persistente es `resultados/dataretail360.sqlite`, de solo lectura para los consumidores. El PBIX importa los datos mediante Python; requiere Actualizar después de reconstruir Gold. Los CSV antiguos de `datos/powerbi/` no alimentan este informe.", "",
               f"SHA-256 del PBIX usado al generar este glosario: `{huella}`.", "",
               "Para regenerar los documentos: actualizar primero `modelo_documentado.json` con una exportación del modelo y ejecutar `python -m src.mantenimiento.generar_glosario_powerbi`. Las descripciones están en `datos/powerbi/descripciones_medidas.json`."])
    partes.append(f"<p>Fuente: SQLite Gold mediante importación Python. Tras ejecutar la ETL se debe actualizar Power BI.</p><p class='huella'>SHA-256 del PBIX de referencia: {huella}</p>")
    docs = raiz / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "GLOSARIO_POWERBI.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    estilos = """body{max-width:1120px;margin:40px auto;padding:0 24px;color:#203045;font:16px/1.6 system-ui,sans-serif}h1,h2{color:#0f2c4c}h2{margin-top:52px;border-bottom:2px solid #0e8c84;padding-bottom:8px}nav{background:#edf6f5;padding:18px;border-radius:8px}a{color:#096e69}article{border:1px solid #dce3e9;border-radius:8px;margin:20px 0;padding:20px}h3{margin-top:0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7f9;padding:18px;font-size:13px}code{font-family:Consolas,monospace}summary{cursor:pointer;color:#096e69;font-weight:600}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #dce3e9;text-align:left;padding:10px;vertical-align:top}th{background:#edf6f5}.huella{overflow-wrap:anywhere;font-size:12px}@media print{body{margin:0;font-size:11px}nav{display:none}article{break-inside:avoid}details{display:block}pre{font-size:10px}}"""
    (docs / "GLOSARIO_POWERBI.html").write_text("<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Glosario de Power BI por pestaña</title><style>"+estilos+"</style><body>"+"\n".join(partes)+"</body></html>", encoding="utf-8")
    print(f"Glosarios generados: {len(medidas)} medidas, {len(paginas)} pestañas; {len(medidas.keys()-usados)} medidas sin uso.")


if __name__ == "__main__":
    generar(Path(__file__).resolve().parents[2])
