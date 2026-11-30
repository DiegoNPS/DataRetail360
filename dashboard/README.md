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
lectura. Los CSV, el PBIX y el glosario DAX se conservan como trazabilidad, pero no
son la fuente de ejecución de Streamlit.

## Alcance funcional

- **Resumen ejecutivo:** ventas, transacciones, ticket, cobertura, producto líder,
  devoluciones, reembolsos y stock del último corte.
- **Ventas por producto:** año/semana retail, comparación interanual equivalente,
  ranking y detalle por SKU.
- **Devoluciones:** eventos, unidades, reembolsos, comparación semanal y detalle.
- **Stock diario:** saldo al último snapshot, comparación con la misma fecha del
  año anterior, variación frente al corte anterior y posiciones sucursal-producto
  sin stock. La Gold incluye ventanas diarias comparables de diciembre de 2024 y 2025.
- **Fichas KPI:** cinco definiciones completas y responsables.
- **Consulta con IA:** cuatro consultas verificables y Text-to-SQL opcional.

## Reglas semánticas

- El año retail comienza el primer lunes de enero y las semanas van de lunes a domingo.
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

Las preguntas curadas concilian con pruebas automáticas. El modo OpenAI devuelve
una salida estructurada (`sql`, explicación y supuestos), y además exige:

- una sola sentencia `SELECT` o `WITH`;
- lista cerrada de seis tablas;
- rechazo de escritura y administración;
- conexión directa a Gold con `mode=ro` y `query_only=ON`;
- máximo de 200 filas en pantalla;
- revisión humana de calendario, grano, filtros y significado.

Para activar el modo generativo defina `OPENAI_API_KEY`; `OPENAI_MODEL` es opcional.
Sin clave, la demostración curada sigue siendo completamente funcional.

## Correspondencia con la pauta

| Criterio | Evidencia |
|---|---|
| KPI documentados | pestaña **Fichas KPI** y `dashboard/kpis.py` |
| Wireframe y principios visuales | `docs/WIREFRAME_EP5.svg` y aplicación |
| Dashboard funcional | `dashboard/app.py` y `resultados/dataretail360.sqlite` |
| Storytelling | bloque situación–complicación–decisión del resumen |
| IA generativa y validación | pestaña **Consulta con IA**, `dashboard/nlq.py` y pruebas |
