# Preparación técnica EFT

Estado de trabajo: 15-12-2026. Caso DataRetail360, IDY1102.

## Alcance y decisiones

Objetivo: disponer de ventas, devoluciones e inventario coherentes para comparar
períodos, identificar productos/sucursales y priorizar revisión o reposición.
No se demuestra impacto causal ni rentabilidad del negocio con datos sintéticos.

Plan Kimball consolidado: seleccionar los procesos de ventas, devoluciones y
stock; declarar sus tres granos; definir dimensiones conformadas; seleccionar
medidas y reglas; implementar ETL; conciliar Gold; exponer KPI y visualizaciones;
validar consultas generativas con referencias antes de comunicar resultados.
Es una síntesis de la solución actual, no un cronograma histórico inventado.

Se mantiene Python/Pandas para ETL, Parquet para Silver y SQLite dimensional
para Gold. Es un piloto local por lotes con capas Medallion; no se presenta como
un Lakehouse transaccional distribuido ni como una carga incremental/CDC.
Power BI soporta la visualización y DAX; Streamlit/Plotly permite la demostración
Python y el flujo NLQ controlado sobre el mismo contrato Gold. Fabric o Looker
requerirían adaptar el despliegue; no son necesarios para ejecutar el piloto local.

## Evidencia para el encargo

| Criterio | Evidencia disponible | Pendiente de cierre |
|---|---|---|
| Planificación y arquitectura | este documento, ARQUITECTURA_CAPAS.md e informe final | Explicarlas en la defensa. |
| Modelo, SCD, ETL y almacenamiento | MODELO_EFT.md, SQL, auditoría y capítulos 7–11 del informe | Demostración y defensa individual. |
| KPI, wireframe y dashboard | seis fichas, WIREFRAME_EP5.svg, Streamlit, PBIX y figuras del informe | Presentación digital y ensayo. |
| IA y revisión crítica | Ollama, cuatro consultas reales y error semántico documentado en el informe | Explicarlos y reproducir una consulta en la defensa. |
| Documentación y defensa | Informe de 25 páginas en Word/PDF y evidencias conservadas | Presentación digital y defensa individual. |

La pauta pondera encargo 30% y presentación/defensa individual 70%. Superar pruebas
técnicas no acredita por sí solo la entrega del informe ni el dominio individual.

## Secuencia de verificación

1. `python -m unittest discover -s pruebas -v`.
2. `python -m src.mantenimiento.auditar_eft`.
3. Abrir Streamlit y verificar ruta/cobertura en el lateral: 2024–30/10/2026.
4. Ejecutar una pregunta curada y contrastarla con la auditoría.
5. En IA local gratuita (Ollama), preparar el modelo y ejecutar la misma
   pregunta. Revisar SQL, resultado, período, grano, unidad y supuestos.
6. Descargar la evidencia sin clave. Solo marcar revisión de negocio si fue realizada.
7. Registrar un error semántico y su corrección. El ejemplo de sumar todos los
   snapshots está rotulado como caso didáctico; no fingir que lo generó un modelo.

Último corte de referencia: 30/10/2026, 5.417 unidades, cuatro posiciones sin stock.
La auditoría se obtiene de la base; no se inyectan estas cifras en los cálculos.

## Uso responsable y límites

La IA se ejecuta en 127.0.0.1 con Ollama. Recibe pregunta y metadatos del esquema,
no filas ni correos de clientes. No hay API key, facturación ni envío a un proveedor
remoto. Evitar información personal en preguntas. SQLite se abre en modo de solo
lectura y la ejecución se limita en tiempo y filas. No hay autenticación multiusuario
ni autorización institucional por roles; debe describirse como limitación del piloto.
Los principios y la normativa mencionados por la pauta deben desarrollarse con
fuentes oficiales vigentes al redactar el informe, sin afirmar certificación legal.

Las metas KPI son propuestas académicas, no umbrales aprobados por una empresa.
Ticket promedio propone mantener el comparable anterior y alerta bajo 90%; requiere
base positiva. El stock mayor no garantiza por sí solo mejor gestión ni menor costo.

## Informe final

Usar como plantilla visual exacta el Word `Informe_Final_TechNova_Retail_Formato_Duoc.docx`:
preservar portada, tipografía, tablas, encabezados/pies, imágenes de identidad y
distribución. Reemplazar contenido de TechNova por DataRetail360 e IDY1102; no
trasladar cifras, asignatura, conclusiones ni afirmaciones técnicas del otro caso.
El informe final está en `entregables/EFT/`, en Word editable y PDF, con la portada
confirmada: Álvaro Cabezas, Martín Pavez y Diego Peña; José Luis Zúñiga; sección
003D. Se verificaron sus 25 páginas, el índice y la conservación de fuentes,
encabezado, logotipo, 43 secciones y 16 tablas. Este documento técnico complementa
el informe; la plantilla original no fue modificada.

## Referencias técnicas consultadas

- API local Ollama: https://docs.ollama.com/api/generate
- Salidas estructuradas: https://docs.ollama.com/capabilities/structured-outputs
- Modelo y licencia: https://ollama.com/library/qwen2.5-coder:1.5b
