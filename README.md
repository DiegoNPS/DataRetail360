# DataRetail360 — ETL Bronze, Silver y Gold

ETL reproducible de retail: CSV Bronze → entidades Parquet Silver → modelo
dimensional SQLite Gold. La ETL no regenera ni modifica los CSV oficiales.

## Aviso para abrir el Power BI en otro equipo

El PBIX lee la **SQLite Gold**, mediante el entorno Python del proyecto.
Después de clonar, ejecutar `PREPARAR_ENTORNO.cmd` y `EJECUTAR_COMPLETO.cmd`,
seleccionar `.venv\Scripts` como entorno Python en Power BI y ajustar el parámetro
`RutaProyecto`. La base y el entorno se generan localmente; no vienen en Git.

Consulta la **[guía para conectar Power BI](CONEXION_POWERBI.md)** antes de
actualizar el informe. El **[glosario separado por pestaña](docs/GLOSARIO_POWERBI.md)**
documenta las 39 medidas DAX, su uso y las fórmulas actuales.

## Preparación

1. Extraer todo el ZIP en una ruta corta, por ejemplo `C:\ETL`.
2. Entrar en la carpeta `DataRetail360` extraída.
3. Tener Python 3.12 o posterior instalado (probado con 3.12 y 3.14).
4. Ejecutar `PREPARAR_ENTORNO.cmd`. La primera preparación requiere Internet para instalar las dependencias de `requirements.txt` y crear el entorno local `.venv`.

## Ejecución

- **Carga completa:** ejecutar `EJECUTAR_COMPLETO.cmd`.
- **Demostración por etapas:** ejecutar `ABRIR_DEMOSTRACION.cmd`, seleccionar el kernel **Python - DataRetail360** y ejecutar las celdas del notebook en orden con Shift+Enter.
- **Dashboard ejecutivo:** después de una carga completa, ejecutar `EJECUTAR_DASHBOARD.cmd`.
- **Reiniciar la prueba:** cerrar la sesión del notebook y ejecutar `LIMPIAR_RESULTADOS.cmd`. Conserva entradas y código. No es necesario limpiar para repetir una carga.

## Orden real de ejecución

1. **Bronze:** valida los ocho CSV y compara filas/SHA-256 con el manifiesto de referencia. Una edición válida se carga con advertencia y auditoría; una ruptura de columnas se rechaza.
2. **Silver:** normaliza y valida maestros, cambios, ventas, devoluciones y stock.
3. Guarda ocho Parquet con claves de negocio más
   `auditoria_silver.json` y `manifiesto_silver.json`.
4. Descarta la copia en memoria y vuelve a leer Silver desde disco.
5. **Gold:** construye cuatro dimensiones, aplica SCD 1/2/3, resuelve tres
   hechos y exige correspondencia uno a uno con Silver.
6. Carga una SQLite temporal, crea siete vistas, valida y recién entonces
   reemplaza la base final.

## Resultados que se generan

- Ejecución completa: `resultados/dataretail360.sqlite` y `resultados/silver/`.
- Demostración manual: `resultados/demostracion.sqlite` y `resultados/silver_demostracion/`.
- Cada Silver contiene ocho Parquet de entidades limpias, una auditoría y un
  manifiesto. No contiene `dim_*`, `hecho_*` ni claves sustitutas Gold.
- SQLite contiene cuatro dimensiones, tres hechos, siete vistas y siete tablas de
  auditoría.
- Logs, rechazos y resúmenes se guardan en `resultados/` con nombres fijos.

La ejecución reconstruye la base; no es incremental. Las salidas anteriores se reemplazan tras las validaciones correspondientes, sin acumular carpetas por corrida. Los CSV originales se conservan. La base final anterior se conserva si la nueva carga falla antes de publicarse.

## Control de cambios de fuentes y clientes

- `manifiesto.json` es la línea base de la entrega, no un bloqueo permanente. `etl_fuentes` guarda filas y SHA-256 esperados/observados, el estado `SIN_CAMBIOS` o `MODIFICADA` y el detalle de la diferencia.
- Si un archivo cambia antes de iniciar la ETL, la consola y el log emiten un aviso; el contrato de columnas y las reglas de calidad siguen siendo obligatorios.
- Si un archivo cambia mientras la ETL está en curso, la publicación se detiene para evitar una base construida con versiones mezcladas.
- Un correo modificado respecto de la última Gold publicada se aplica como SCD tipo 1. `etl_cambios_cliente` conserva cliente, valor anterior, valor nuevo, ejecución y fecha de detección. También audita altas y bajas, y su historial sobrevive a las reconstrucciones completas.
- La primera carga establece la línea base y no registra falsamente a todos los clientes como altas.

## Contenido

| Carpeta o archivo | Función |
|---|---|
| `src/extraccion/` | Lectura y verificación Bronze |
| `src/silver/` | Pipeline, módulos por entidad y persistencia Silver |
| `src/gold/` | Pipeline, dimensiones, hechos y conciliación Gold |
| `src/carga/gold/` | Creación y carga de SQLite, validaciones y métricas |
| `sql/` | Creación de dimensiones, hechos, auditoría y vistas |
| `datos/entrada/` | Ocho CSV sintéticos y su manifiesto |
| `notebooks/demostracion_etl.ipynb` | Ejecución manual de las etapas |
| `notebooks/analisis_calidad_datos.ipynb` | Perfil reproducible de las fuentes |
| `pruebas/` | Controles de capas, equivalencia Gold, recuperación y cambios Bronze/cliente |
| `dashboard/` | Dashboard Streamlit, fichas KPI y consulta de lenguaje natural segura |
| `material_clases/` | Copia sin modificaciones de las referencias entregadas para EP5 |
| `requirements.txt` | Dependencias Python |
| Archivos `.cmd` | Preparación y accesos de ejecución |

## Verificación

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s pruebas -v
```

El dataset pequeño validado produce 48.418 líneas de venta, 2.102 devoluciones,
517.000 snapshots de stock y venta neta sintética de $35.038.209.525 CLP. Son cifras de control del
conjunto incluido, no constantes usadas por el ETL.

## Hecho de stock de tiendas

`hecho_stock_diario` es un snapshot periódico con grano fecha-producto-tienda.
La fuente contiene 1.034 cierres diarios continuos del 01-01-2024 al 30-10-2026,
para 100 productos en 5 tiendas físicas. Incluye también 2 canales digitales
y 500 filas de clientes en Bronze: 100 copias normalizadas y 400 identidades
aceptadas, representadas por 1.200 versiones SCD en Gold.
Registra stock físico, reservado, disponible, en tránsito,
costo unitario y valor del stock. Estas medidas pueden sumarse entre productos
o tiendas para una misma fecha, pero no entre fechas diferentes. La vista
`vista_stock_tiendas` agrega los atributos descriptivos y clasifica cada posición
como `AGOTADO`, `CRITICO`, `BAJO` o `DISPONIBLE`. Las métricas operativas del
resumen usan únicamente el último cierre para no sumar inventario entre días. La comparación
interanual busca la misma fecha calendario del año anterior sobre la base Gold.

## Regenerar el dataset pequeño

```powershell
.\.venv\Scripts\python.exe -m src.mantenimiento.generar_dataset_retail
.\.venv\Scripts\python.exe -m src.ejecutar_etl
```

El generador reemplaza las ocho fuentes Bronze y actualiza su manifiesto con
semilla 360 y corte al 30-10-2026. Conserva una copia inicial en
`resultados/fuentes_antes_dataset_pequeno.zip`. Selecciona maestros existentes y
simula unas 20 transacciones por día con estacionalidad, descuentos y retornos
posteriores a la venta. No hay motivos disponibles: usa «No informado».
Los cierres físicos resultan del saldo previo más recepciones y retornos menos
ventas; las reservas no superan el saldo físico. El stock digital no se simula.
El balance global queda en el manifiesto. Después, la ETL habitual valida Bronze,
persiste Silver y reconstruye Gold; no se editan las capas derivadas a mano.
La ETL por sí sola sigue sin regenerar fuentes. Power BI debe actualizarse al
terminar. Las validaciones de correos conservan sus casos de prueba independientes.

El catálogo usa nombres comerciales ficticios, como «Robot de cocina Chef Pro
Serie 141» o «Smartphone Orion 128 GB Serie 158», alineados con la subcategoría
vigente. `src/mantenimiento/renombrar_productos.py` actualiza el maestro, las
correcciones SCD 1 y las huellas del manifiesto sin modificar códigos ni importes.

## Dashboard EP5

El panel reproduce las áreas del Power BI entregado: resumen ejecutivo,
ventas por producto, devoluciones y stock diario. Power BI y Streamlit consultan
la misma base persistente `resultados/dataretail360.sqlite` mediante el lector
compartido `src/consumo/gold.py`; los CSV antiguos de `datos/powerbi/`
se conservan solo como referencia. La configuración de Power BI Desktop y el
parámetro `RutaProyecto` se explican en `datos/powerbi/CONEXION_GOLD.md`.
Respeta el año retail desde el lunes de la semana que contiene el 1 de enero, la comparación por semana y día equivalentes, y el stock semi-aditivo al último
corte. Incluye seis KPI documentados, filtros de sucursal, producto, categoría,
semana y mes, relato situación–complicación–decisión y una paleta accesible.

El módulo de consulta ofrece cuatro preguntas curadas y un modo generativo local
gratuito con Ollama y Qwen2.5-Coder. No utiliza API key. Las consultas se restringen al modelo aprobado y se
ejecutan sobre la misma SQLite Gold en modo de solo lectura; su interpretación debe
revisarse. Las instrucciones están en `dashboard/README.md` y el wireframe en
`docs/WIREFRAME_EP5.svg`.

## Consolidación EFT

La versión técnica EFT se documenta en `docs/EFT_PREPARACION.md` y su modelo en
`docs/MODELO_EFT.md`. La auditoría reproducible se ejecuta con
`python -m src.mantenimiento.auditar_eft`. Ejecutar `PREPARAR_IA_LOCAL.cmd` una vez
para instalar/iniciar Ollama y descargar el modelo ligero (aprox. 986 MB).
La IA usa exclusivamente el servidor local, con espera de 90 s y límite SQL de 5 s.
La pantalla distingue servidor no disponible, modelo faltante y tiempo de espera.
Las respuestas reales pueden descargarse como evidencia; no hay claves ni cuotas de API.
Las pruebas con respuestas simuladas se identifican como tales y no sustituyen
la evidencia generativa real requerida por la EFT.

### Informe y evidencias finales

El [informe final EFT](entregables/EFT/Informe_EFT_DataRetail360.pdf) y su
[versión editable](entregables/EFT/Informe_EFT_DataRetail360.docx) integran la
planificación, el modelo, las SCD, el pipeline, los KPI, el dashboard y la revisión
crítica de IA, con la portada de IDY1102, sección 003D.

Las evidencias conservadas están en [entregables/EFT](entregables/EFT/README.md).
Los JSON incluyen cuatro consultas generativas reales conciliadas y la primera
respuesta cuyo supuesto de stock negativo fue rechazado. La base binaria, los
Parquet, entornos, claves y pesos del modelo siguen fuera de Git; se generan o
preparan localmente. La presentación digital y defensa individual siguen pendientes.
