# Cómo conectar Power BI a la base del proyecto

El informe está en **`datos/powerbi/powerbi_dataretail.pbix`**. Sus cinco entidades
importadas leen **`resultados/dataretail360.sqlite`** mediante Python; DimDate se
construye como calendario y completa las seis tablas del modelo BI. Streamlit
consulta esa misma base por separado. No se necesita un servidor SQL ni un
controlador ODBC para esta conexión.

**Al descargar el repositorio, primero hay que generar la base y configurar dos
rutas en Power BI.** El PBIX contiene datos importados para visualizar el informe,
pero actualizarlo en otro equipo requiere el proyecto completo y su entorno.
`resultados/`, la SQLite y `.venv/` no se suben a Git: se crean localmente.
Los CSV de `datos/powerbi/` son referencias históricas, no la fuente del informe.

La ruta `RutaProyecto` guardada puede ser de ejemplo o del equipo de origen.
Configurar las dos rutas de los pasos siguientes antes de actualizarla en otro equipo. Las
copias de trabajo con rutas personales pueden guardarse en `resultados/`, fuera
de Git; no se deben reemplazar los archivos compartidos con configuraciones privadas.

## 1. Descargar y preparar

Requisitos: Windows, Power BI Desktop y Python 3.12 o posterior. La primera
preparación necesita Internet para instalar las dependencias.

```powershell
git clone --branch alvaro https://github.com/DiegoNPS/DataRetail360.git C:\DataRetail360
cd C:\DataRetail360
.\PREPARAR_ENTORNO.cmd
.\EJECUTAR_COMPLETO.cmd
```

También se puede descargar el ZIP de la rama **alvaro** y extraerlo en una ruta
corta. Los comandos se ejecutan dentro de la carpeta que contiene `src/`,
`datos/` y `README.md`.

`EJECUTAR_COMPLETO.cmd` valida los CSV Bronze, guarda los Parquet Silver y publica
Gold solo después de superar los controles. No hace falta ejecutar los generadores
de datos: las fuentes sintéticas actualizadas ya vienen en `datos/entrada/`.

Resultado esperado de esta entrega:

| Dato | Valor |
|---|---:|
| Período de hechos | 01-01-2024 a 30-10-2026 |
| Productos | 100 |
| Tiendas físicas / canales digitales | 5 / 2 |
| Filas de clientes en Bronze | 500 |
| Clientes distintos aceptados / versiones SCD | 400 / 1.200 |
| Líneas de venta | 48.418 |
| Devoluciones | 2.102 |
| Posiciones diarias de stock | 517.000 |
| Ventas tras descuentos, antes de reembolsos | $35.831.144.875 |
| Ventas después de reembolsos | $35.038.209.525 |

## 2. Indicar el entorno Python a Power BI

1. Abrir `datos/powerbi/powerbi_dataretail.pbix`.
2. Ir a **Archivo → Opciones y configuración → Opciones → Creación de scripts de Python**.
3. Elegir **Otros** e indicar **`C:\DataRetail360\.venv\Scripts`**.
4. Aceptar. Esa carpeta debe contener `python.exe`.

Si se extrajo el proyecto en otra ubicación, reemplazar el ejemplo por la ruta
real. Usar el entorno preparado por el proyecto: incluye `pandas` y `matplotlib`,
que Power BI requiere para ejecutar las consultas.

## 3. Configurar RutaProyecto

1. Ir a **Transformar datos → Administrar parámetros**.
2. Cambiar **`RutaProyecto`** a **`C:\DataRetail360`**, o a la carpeta real del proyecto.
3. Pulsar **Cerrar y aplicar** y luego **Actualizar**.
4. Si aparece un aviso de ejecución Python, revisar las consultas y aprobar su
   ejecución local. Las consultas llaman a `src/consumo/gold.py`, que abre SQLite
   en modo de solo lectura.
5. Guardar el PBIX después de la actualización.

Las dos rutas cumplen funciones diferentes:

| Configuración | Ejemplo | Qué señala |
|---|---|---|
| Directorio Python de Power BI | `C:\DataRetail360\.venv\Scripts` | Intérprete y dependencias |
| Parámetro RutaProyecto | `C:\DataRetail360` | Raíz del código y de los datos |
| Base resuelta por el lector | `C:\DataRetail360\resultados\dataretail360.sqlite` | SQLite generada por la ETL |

No colocar la ruta del archivo `.sqlite`, ni la carpeta `datos/powerbi`, en
`RutaProyecto`. Al mover el proyecto, volver a configurar ambas rutas.

## 4. Actualizaciones posteriores y Streamlit

1. Modificar las fuentes de `datos/entrada/` según sus contratos.
2. Ejecutar `EJECUTAR_COMPLETO.cmd`.
3. En Power BI, pulsar **Actualizar** y guardar.
4. Para Streamlit, ejecutar `EJECUTAR_DASHBOARD.cmd` y abrir la URL que indique la
   consola. Si ya está abierto, recargar la página para leer la nueva versión de Gold.

Power BI usa **Importación**, no DirectQuery: cambiar la SQLite no refresca por
sí solo las tarjetas del PBIX. Streamlit no construye ni alimenta el Power BI;
ambos leen el mismo contrato de datos. El stock de Power BI es semanal retail y
el de Streamlit mantiene el detalle diario.

Publicar el PBIX en Power BI Service no configura automáticamente su actualización
programada; esa instalación requiere un entorno/gateway compatible con Python y
acceso a los archivos del proyecto.

## Problemas frecuentes

| Error o síntoma | Revisión |
|---|---|
| No existe la base Gold | Ejecutar `EJECUTAR_COMPLETO.cmd` y comprobar que creó `resultados/dataretail360.sqlite`. |
| No module named pandas o matplotlib | Ejecutar `PREPARAR_ENTORNO.cmd` y seleccionar `.venv\Scripts` en las opciones Python de Power BI. |
| No module named src | Corregir `RutaProyecto` para que apunte a la carpeta que contiene `src/`. |
| El informe muestra datos anteriores | Confirmar que se abrió este PBIX, ejecutar la ETL y pulsar Actualizar. Revisar el corte 30-10-2026 y los 100 productos. |
| Streamlit conserva un error después de cambiar código | Reiniciar su proceso y recargar la página; una sesión abierta puede conservar módulos anteriores. |
| Falta base para una comparación interanual | Revisar que existan fechas equivalentes y hechos del año anterior. Una comparación vacía no se completa con datos inventados. |

## Documentos separados

- [Glosario por pestaña — Markdown](docs/GLOSARIO_POWERBI.md).
- [Glosario por pestaña — HTML](docs/GLOSARIO_POWERBI.html): descargar y abrir para consultar las fórmulas desplegables.
- [Detalle técnico de la conexión, calendario y medidas](datos/powerbi/CONEXION_GOLD.md).
- [Modelo documentado con las fórmulas exportadas](datos/powerbi/modelo_documentado.json).

Las fuentes incluidas son sintéticas. La configuración opcional de consultas con
IA en Streamlit es independiente de la conexión de Power BI a SQLite.
