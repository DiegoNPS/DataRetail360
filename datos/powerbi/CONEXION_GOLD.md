# Power BI y Streamlit conectados a Gold

La fuente de ambos consumidores es `resultados/dataretail360.sqlite`. La ETL la reconstruye a partir de `datos/entrada/` y la publica después de validarla.

`src/consumo/gold.py` contiene las cinco consultas y el lector de solo lectura que comparten Streamlit y Power BI. Los CSV de esta carpeta se conservan como referencias históricas; no alimentan ninguno de los dos consumidores conectados.

## Preparar otro equipo

1. Ejecutar `PREPARAR_ENTORNO.cmd` y después `EJECUTAR_COMPLETO.cmd`.
2. Abrir `datos/powerbi/powerbi_dataretail.pbix` en Power BI Desktop.
3. En **Archivo → Opciones y configuración → Opciones → Creación de scripts de Python**, elegir **Otros** e indicar la carpeta `.venv\Scripts` del proyecto. Debe contener `python.exe`.
4. En **Transformar datos → Administrar parámetros**, configurar `RutaProyecto` con la carpeta raíz del checkout; no la carpeta `datos/powerbi` ni el archivo SQLite.
5. Pulsar **Actualizar** y guardar el informe.

El parámetro permite mover el proyecto sin editar cinco rutas. Python se importa desde ese proyecto, y su lector resuelve la base `resultados/dataretail360.sqlite`. La conexión usa `mode=ro` y `PRAGMA query_only=ON`. Una ruta incorrecta produce un error; no crea silenciosamente otra base vacía.

## Actualizar los datos

- Ejecutar la ETL para reconstruir Gold.
- En Power BI, pulsar **Actualizar**: ejecuta de nuevo las consultas Python y guarda una copia importada de Gold en el PBIX. No es DirectQuery ni se actualiza por sí solo al modificar SQLite.
- Streamlit utiliza la misma base y renueva su caché al detectar una nueva versión del archivo, en la siguiente ejecución de la página.

La solución se verifica localmente en Power BI Desktop. Una publicación con actualización programada en Power BI Service requiere configurar su entorno y gateway para Python; no queda habilitada por estos cambios locales.

## Presentación de cifras

Las tarjetas muestran los importes CLP completos, sin abreviar miles o millones,
y las cantidades enteras con separador de miles. Los porcentajes se presentan
con dos decimales. La meta comercial conserva dos decimales porque el factor
1,15 puede producir una fracción de peso; los demás importes se presentan en
pesos completos. Las fechas de inventario se muestran sin hora.
Los ejes de los gráficos usan unidades compactas con dos decimales y sus
detalles y tablas mantienen los formatos de las medidas. Estos ajustes son
de presentación y no modifican las fórmulas ni los datos.

## Fuentes por entidad

| Tabla en Power BI / contrato común | Origen Gold | Clave y tratamiento |
|---|---|---|
| DimProduct | dim_producto | `clave_producto` como product_id; conserva claves sustitutas de las versiones SCD. |
| DimStore | dim_sucursal_canal | `clave_sucursal_canal` como store_id. |
| FactSales | vista_detalle_ventas | Una fila por línea de venta; sale_id combina sistema e id de comprobante para contar tickets. net_amount_clp es importe_tras_descuento, antes de restar devoluciones. |
| FactReturns | vista_detalle_devoluciones | Una fila por devolución; usa fecha_devolucion e importe_devuelto. El campo técnico motivo se adapta a Motivo en Power BI; no se agrega un gráfico de motivos. |
| FactInventory | vista_stock_tiendas | Una fila por fecha, producto y tienda; on_hand_units corresponde a stock_disponible. |

Las relaciones existentes del Power BI se mantienen. Su tabla DimDate sigue siendo calculada. La pestaña **Stock semanal comparativo** usa el último corte disponible de cada semana retail; permite filtrar año, semana, tienda, producto y categoría. Streamlit conserva su comparación diaria y sus presentaciones, usando las mismas entidades de entrada.

La tabla de posiciones con quiebre utiliza SKU, producto y tienda, junto con las
medidas existentes `Productos tienda sin stock` y `Stock cierre semanal`. Su filtro
visual conserva posiciones cuyo conteo es 1: cada combinación producto–tienda
representa una única posición en el corte. En 2026, sin filtros adicionales, el
último corte del 30/10/2026 contiene cuatro filas con cero unidades. El conteo no
acumula todos los quiebres del año. No se crearon medidas para esta tabla.

Las medidas vigentes de stock y sus nombres están en `dax/stock_semanal.json`.
`Stock misma semana año anterior` compara la semana retail y el día del corte:
una semana incompleta hasta el viernes se compara con el viernes equivalente.
`Stock cierre semana anterior` busca el último corte de la semana precedente,
y `Variación semanal del stock` resta ese saldo al actual. Los totales muestran
el último saldo del contexto, sin sumar semanas. Cuando no existe la fecha
comparable o el corte anterior, la comparación queda vacía.

## Ventas mensuales comparativas

El gráfico **Ventas mensuales por año** del Resumen Ejecutivo usa `Month` en el
eje horizontal (ordenado por `MonthNumber`) y `Year` como leyenda: una línea por
año calendario, 2024, 2025 y 2026. La medida `Ventas mensuales comparativas`
está documentada en `dax/ventas_mensuales_comparativas.dax` y conserva vacíos
los meses sin ventas. La línea de 2026 termina en octubre; ese mes contiene
datos hasta el día 30. Los filtros de período y tienda siguen aplicándose.
Esta comparación mensual usa años calendario; las páginas semanales usan año retail.

## Meta comercial de ventas retail

La meta de ventas es **115% de las ventas en fechas retail comparables del año
anterior** (+15%). La pestaña Ventas por producto muestra el objetivo en CLP y
el cumplimiento: ventas actuales / meta. Al seleccionar un año en curso, las
fechas comparadas terminan en el último día de ventas cargado globalmente, sin
incluir meses futuros del año anterior. Los filtros de semana, producto, tienda
y categoría se respetan. Sin base anterior positiva, la meta no se calcula.
Las fórmulas DAX están en `dax/meta_ventas_retail.json` y Streamlit usa el mismo
objetivo en `dashboard/kpis.py`. El sexto KPI documentado es Ticket promedio,
ya calculado en el resumen, con meta y alerta pendientes de definir.

## Definición de semanas retail

La semana 1 contiene el 1 de enero y empieza el lunes anterior o ese mismo día.
El 30-12-2024 pertenece a 2025/S01; el 06-01-2025 a 2025/S02; el 29-12-2025 a 2026/S01.
2024, 2025 y 2026 tienen 52 semanas retail cada uno. Otros años pueden tener 53;
si esa semana no existe en el año anterior, la fecha comparable queda vacía.
El año comparable conserva semana y día de la semana, no el mismo día calendario.
Gold guarda estos atributos en `dim_fecha`; Streamlit usa
`src/comun/calendario_retail.py` y Power BI su equivalente en
`dax/calendario_retail.dax`. El calendario dimensional cubre años calendario
completos; esto no significa que existan hechos después del corte de octubre.

## Cobertura de stock diario

Gold contiene 1.034 cierres diarios continuos desde el 1 de enero de 2024 hasta el 30 de octubre de 2026: 517.000 posiciones para 100 productos en 5 tiendas físicas. Power BI los presenta en 148 semanas retail: 52 de 2024, 52 de 2025 y 44 de 2026. La semana 44 de 2026 está incompleta y su último corte es el viernes 30 de octubre. Streamlit ofrece el detalle diario. No se suman saldos entre fechas para calcular stock total. Los datos son sintéticos, generados en Bronze con ventas, retornos y reposiciones coherentes; después se procesan por Silver y Gold.
