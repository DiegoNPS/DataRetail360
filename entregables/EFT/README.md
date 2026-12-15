# Entrega documental EFT — 15/12/2026

- [Informe final PDF](Informe_EFT_DataRetail360.pdf): 25 páginas.
- [Informe editable Word](Informe_EFT_DataRetail360.docx): formato del Word de referencia.
- [Auditoría de formato](validacion_informe.json): estructura, índice y hashes de ambos archivos.
- [Auditoría técnica](evidencias/validacion_tecnica.json): integridad, referencias, fuentes y conciliación Gold.
- [Consultas reales de IA](evidencias/ia_local_real.json): cuatro resultados contrastados con SQLite.
- [Primera revisión de IA](evidencias/ia_local_primera_revision.json): conserva el supuesto erróneo original.

La [revisión crítica](../../docs/REVISION_CRITICA_IA_LOCAL.md) explica el error:
una cifra correcta no valida todos los supuestos. Los datos son sintéticos.
La auditoría se puede regenerar con `python -m src.mantenimiento.auditar_eft`;
la generación real requiere preparar Ollama y ejecutar
`python -m src.mantenimiento.validar_ia_local`. Los JSON son evidencia de una
ejecución, no resultados prefijados que utilice el dashboard.

La base, los Parquet y el entorno se generan después de clonar. Los pesos del
modelo se descargan por separado y no se publican. Power BI se encuentra en
`datos/powerbi/powerbi_dataretail.pbix`; su configuración se explica en
[CONEXION_POWERBI.md](../../CONEXION_POWERBI.md).

Los guiones de noviembre en [antecedentes](../antecedentes/) se conservan por
trazabilidad y describen una versión previa, incluido el análisis mensual de
inventario. Para la versión vigente se utiliza este informe: stock diario en
Streamlit y semanal retail en Power BI. La presentación digital y defensa
individual todavía deben prepararse.
