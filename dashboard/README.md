# Dashboard EP5 — DataRetail 360

Implementación del encargo práctico alineada con el Power BI entregado. No incluye
informe ni presentación.

## Ejecutar

1. Ejecute `PREPARAR_ENTORNO.cmd` si aún no existe `.venv`.
2. Ejecute `EJECUTAR_DASHBOARD.cmd`.
3. Abra la dirección local que muestra Streamlit.

Alternativa desde PowerShell:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard\app.py
```

El dashboard consulta directamente `resultados/dataretail360.sqlite` en modo de solo
lectura. Comparte las consultas de `src/consumo/gold.py` con el Power BI conectado.
Los CSV históricos y el PBIX no son la fuente de ejecución de Streamlit. Para
configurar la actualización del PBIX, véase `datos/powerbi/CONEXION_GOLD.md`.

## Alcance funcional

- **Resumen ejecutivo:** ventas, transacciones, ticket, cobertura, producto líder,
  devoluciones, reembolsos y stock del último corte. Ventas mensuales con enero a
  diciembre en el eje horizontal y una línea por año calendario; 2026 termina
  en octubre, con datos hasta el día 30. Los filtros de período y tienda se conservan.
- **Ventas por producto:** año/semana retail, comparación interanual equivalente,
  ranking y detalle por SKU.
- **Devoluciones:** eventos, unidades, reembolsos, comparación semanal y detalle.
- **Stock diario:** saldo al último snapshot, comparación con la misma fecha del
  año anterior, variación frente al corte anterior y posiciones sucursal-producto
  sin stock. Gold incluye cierres diarios continuos del 01-01-2024 al 30-10-2026.
- **Fichas KPI:** seis definiciones y responsables. Ventas retail tiene como meta
  crecer 15% frente al período comparable anterior; la pestaña de ventas muestra
  el importe objetivo y su cumplimiento. Ticket promedio es el sexto KPI y su
  meta académica propuesta es mantener o superar el ticket comparable anterior;
  los umbrales requieren aprobación antes de uso productivo.
- **Consulta con IA:** cuatro consultas verificables y Text-to-SQL local gratuito.

## Reglas semánticas

- El año retail comienza el lunes de la semana que contiene el 1 de enero y las semanas van de lunes a domingo.
- El año anterior usa la misma semana retail y el mismo día; si no hay equivalencia,
  el indicador queda sin base comparable.
- El inventario tiene grano `fecha de corte × sucursal × producto`. Es semi-aditivo:
  se muestra el último corte seleccionado y nunca se suman saldos de fechas distintas.
- Los filtros vacíos significan “todos”.

## Diseño y accesibilidad

La jerarquía sigue filtros → KPI → comparación/tendencia → detalle → decisión. Se
usan navy, teal, azul, naranja, dorado y gris, con contraste alto y texto además del
color. No se emplea rojo-verde ni color como única señal. El resumen contiene el
relato situación–complicación–decisión sin atribuir causalidad no demostrada.

## Consulta en lenguaje natural

Las preguntas curadas concilian con pruebas automáticas. El modo Ollama local devuelve
una salida estructurada (`sql`, explicación y supuestos), y además exige:

- una sola sentencia `SELECT` o `WITH`;
- catálogo de tablas y vistas aprobadas leído desde la SQLite real;
- rechazo de escritura y administración;
- conexión directa a Gold con `mode=ro` y `query_only=ON`;
- máximo de 200 filas en pantalla;
- espera local de 90 s y límite SQL de 5 s;
- revisión humana de calendario, grano, filtros y significado.

Para activar el modo generativo ejecute `PREPARAR_IA_LOCAL.cmd` y seleccione
**Consulta con IA → IA local gratuita (Ollama)**. El modelo inicial es
`qwen2.5-coder:1.5b`, adecuado para demostraciones de SQL en un equipo de 16 GB RAM.
La primera descarga requiere Internet y espacio para Ollama y el modelo. Después,
la inferencia se realiza en CPU/GPU local, sin API key ni pago por consulta.
En otro equipo hay que preparar Ollama; los pesos no se incluyen en el ZIP.

La pantalla muestra las etapas de generación y ejecución, conserva el resultado
al interactuar y permite descargar evidencia JSON. La revisión de negocio debe
confirmarse después de contrastar SQL, grano, fechas y filtros.
El servidor local recibe la pregunta y metadatos del esquema, no las filas de clientes.
No incluya información personal en preguntas. El modelo pequeño puede equivocarse:
revise cada respuesta contra SQL de referencia antes de comunicarla.

## Correspondencia con la pauta

| Criterio | Evidencia |
|---|---|
| KPI documentados | pestaña **Fichas KPI** y `dashboard/kpis.py` |
| Wireframe y principios visuales | `docs/WIREFRAME_EP5.svg` y aplicación |
| Dashboard funcional | `dashboard/app.py` y `resultados/dataretail360.sqlite` |
| Storytelling | bloque situación–complicación–decisión del resumen |
| IA generativa y validación | pestaña **Consulta con IA**, `dashboard/nlq.py` y pruebas |
