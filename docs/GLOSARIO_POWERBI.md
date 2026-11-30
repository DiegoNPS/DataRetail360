# Glosario de Power BI por pestaña

Revisión: 30-11-2026 · rama `alvaro`.

Informe: `datos/powerbi/powerbi_dataretail.pbix`. Modelo: **39 medidas DAX y 6 tablas**.

Las fórmulas proceden de `datos/powerbi/modelo_documentado.json`, exportado del modelo local. Las ubicaciones se leen de los visuales del PBIX guardado, incluidos filtros y ordenaciones.

Este documento se entrega aparte del informe. Para conectar y actualizar los datos, consultar [la guía de conexión](../datos/powerbi/CONEXION_GOLD.md).

## Cómo interpretar las cifras

- Ventas netas CLP y Ventas de productos suman ventas tras descuentos, antes de reembolsos. Ventas después de devoluciones CLP resta los reembolsos fechados en el período.
- Una transacción es un comprobante distinto identificado por sistema de origen e ID; las filas de venta son líneas, no tickets.
- Los porcentajes DAX son razones: 0,0747 se presenta como 7,47%. Las tarjetas muestran los importes completos; la meta conserva dos decimales.
- Año calendario y año retail son filtros diferentes. La comparación mensual del resumen usa año calendario; las páginas semanales usan año retail.
- El inventario es un saldo. Se suman posiciones de producto y tienda en una fecha; no se suman saldos entre fechas.

## 1. Resumen Ejecutivo

### Medidas utilizadas en visuales, filtros u ordenaciones

### Ventas netas CLP

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Suma el importe neto de las ventas en pesos chilenos. Devuelve cero si no hay valores.

**Dónde se utiliza:** tarjeta: Ventas netas (CLP)

**Filtros y precauciones:** El nombre “netas” proviene del campo net_amount_clp; esta medida no resta los reembolsos de FactReturns.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[net_amount_clp]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
COALESCE(SUM(FactSales[net_amount_clp]), 0)
```

### Transacciones

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta los identificadores distintos de comprobante y devuelve cero sin ventas.

**Dónde se utiliza:** tarjeta: Transacciones

**Filtros y precauciones:** sale_id combina sistema_origen e id_comprobante. Varias líneas de un mismo ticket se cuentan como una transacción.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[sale_id]

**Formato:** `#,0;-#,0;0`

```dax
COALESCE(DISTINCTCOUNT(FactSales[sale_id]), 0)
```

### Participación de unidades

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Divide las unidades del contexto actual por las unidades de todos los productos.

**Dónde se utiliza:** tarjeta: Participación en unidades; gráfico de barras: Unidades vendidas por producto

**Filtros y precauciones:** En la tarjeta general puede mostrar 100 %. En cada producto representa su participación en unidades dentro del período y las tiendas seleccionadas.

**Depende de:** Unidades de todos los productos, Unidades vendidas

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
DIVIDE([Unidades vendidas], [Unidades de todos los productos])
```

### Ticket promedio CLP

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Divide las ventas por las transacciones y calcula un importe entero.

**Dónde se utiliza:** tarjeta: Ticket promedio (CLP)

**Filtros y precauciones:** Sin transacciones devuelve vacío. La fórmula resuelve los empates de media unidad hacia el entero par; no es un promedio simple de las filas.

**Depende de:** Transacciones, Ventas netas CLP

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
VAR N = [Transacciones]
VAR Whole = QUOTIENT([Ventas netas CLP], MAX(N, 1))
VAR Remainder = MOD([Ventas netas CLP], MAX(N, 1))
RETURN IF(N = 0, BLANK(),
    Whole + IF(Remainder * 2 > N || (Remainder * 2 = N && MOD(Whole, 2) = 1), 1, 0))
```

### Producto más vendido

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Devuelve el nombre del producto identificado con más unidades vendidas.

**Dónde se utiliza:** tarjeta: Producto líder en unidades

**Filtros y precauciones:** Ignora filtros de producto para buscar el líder; mantiene tienda y fecha. Desempata por product_id ascendente. Si no encuentra unidades positivas muestra “Sin productos para este período”.

**Depende de:** Unidades vendidas

**Campos de origen:** DimProduct[name], DimProduct[product_id]

**Formato:** ``

```dax
VAR Candidates = ADDCOLUMNS(
    FILTER(ALL(DimProduct), DimProduct[product_id] <> 0),
    "@Units", VAR CandidateId = DimProduct[product_id]
        RETURN CALCULATE([Unidades vendidas], REMOVEFILTERS(DimProduct), DimProduct[product_id] = CandidateId)
)
VAR Winner = TOPN(1, FILTER(Candidates, [@Units] > 0), [@Units], DESC, DimProduct[product_id], ASC)
RETURN COALESCE(CONCATENATEX(Winner, DimProduct[name], ""), "Sin productos para este período")
```

### Cobertura de productos

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Calcula la proporción de unidades que no pertenecen al producto 0.

**Dónde se utiliza:** tarjeta: Unidades con producto identificado

**Filtros y precauciones:** Fórmula conceptual: (unidades totales − unidades sin identificar) / unidades totales. Sin denominador válido, DIVIDE devuelve vacío.

**Depende de:** Unidades de todos los productos, Unidades sin producto identificado

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
DIVIDE([Unidades de todos los productos] - [Unidades sin producto identificado], [Unidades de todos los productos])
```

### Ventas mensuales comparativas

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Suma las ventas del contexto mensual dejando vacíos los meses sin registros.

**Dónde se utiliza:** gráfico de líneas: Ventas mensuales por año

**Filtros y precauciones:** En el Resumen Ejecutivo se combina Month en el eje y Year en la leyenda: una línea por año calendario. 2026 llega hasta octubre; no se dibujan ceros futuros.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[net_amount_clp]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
-- Medida: Ventas mensuales comparativas (tabla FactSales)
-- SUM conserva BLANK en meses sin ventas; no dibuja ceros futuros.
SUM(FactSales[net_amount_clp])
```

### Posición del producto

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Asigna el puesto de un producto según unidades vendidas, de mayor a menor.

**Dónde se utiliza:** gráfico de barras: Unidades vendidas por producto

**Filtros y precauciones:** Compara contra todos los productos identificados. En empates gana el product_id menor. Devuelve vacío para el producto 0, múltiples productos en el contexto o unidades no positivas.

**Depende de:** Unidades vendidas

**Campos de origen:** DimProduct[product_id]

**Formato:** `#,0;-#,0;0`

```dax
VAR CurrentId = SELECTEDVALUE(DimProduct[product_id])
VAR CurrentUnits = [Unidades vendidas]
VAR Candidates = ADDCOLUMNS(
    FILTER(ALL(DimProduct), DimProduct[product_id] <> 0),
    "@Units", VAR CandidateId = DimProduct[product_id]
        RETURN CALCULATE([Unidades vendidas], REMOVEFILTERS(DimProduct), DimProduct[product_id] = CandidateId)
)
RETURN IF(NOT ISBLANK(CurrentId) && CurrentId <> 0 && CurrentUnits > 0,
    1 + COUNTROWS(FILTER(Candidates,
        [@Units] > CurrentUnits || ([@Units] = CurrentUnits && DimProduct[product_id] < CurrentId))))
```

### Unidades vendidas

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Suma las cantidades vendidas. Devuelve cero sin datos.

**Dónde se utiliza:** gráfico de barras: Unidades vendidas por producto

**Filtros y precauciones:** Respeta los filtros de fecha, tienda y producto.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[quantity]

**Formato:** `#,0;-#,0;0`

```dax
COALESCE(SUM(FactSales[quantity]), 0)
```

### Devoluciones

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta identificadores distintos de devolución y sustituye el resultado vacío por cero.

**Dónde se utiliza:** tarjeta: Devoluciones

**Filtros y precauciones:** Se filtra por fecha de devolución mediante la relación de FactReturns con DimDate.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[return_id]

**Formato:** `#,0;-#,0;0`

```dax
COALESCE(DISTINCTCOUNT(FactReturns[return_id]), 0)
```

### Unidades devueltas

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma las cantidades devueltas y sustituye el vacío por cero.

**Dónde se utiliza:** tarjeta: Unidades devueltas

**Filtros y precauciones:** No equivale al número de devoluciones: un evento puede devolver más de una unidad.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[quantity]

**Formato:** `#,0;-#,0;0`

```dax
COALESCE(SUM(FactReturns[quantity]), 0)
```

### Reembolsos CLP

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma los importes reembolsados en pesos chilenos y sustituye el vacío por cero.

**Dónde se utiliza:** tarjeta: Reembolsos (CLP)

**Filtros y precauciones:** El período corresponde a la fecha de devolución.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[refund_clp]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
COALESCE(SUM(FactReturns[refund_clp]), 0)
```

### Ventas después de devoluciones CLP

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Resta los reembolsos del período a las ventas netas del período.

**Dónde se utiliza:** tarjeta: Ventas después de devoluciones (CLP)

**Filtros y precauciones:** Ventas y devoluciones usan sus propias fechas. No reconstruye la rentabilidad de una cohorte de ventas ni resta solo devoluciones originadas por las ventas seleccionadas.

**Depende de:** Reembolsos CLP, Ventas netas CLP

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
[Ventas netas CLP] - [Reembolsos CLP]
```

### Stock disponible

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma el stock de la última fecha de inventario seleccionada.

**Dónde se utiliza:** tarjeta: Stock disponible

**Filtros y precauciones:** Elimina los filtros del calendario después de fijar la fecha de corte. No suma los saldos de distintos meses ni arrastra un saldo si no hay un corte en el período.

**Depende de:** Última fecha de inventario

**Campos de origen:** FactInventory[on_hand_units], FactInventory[snapshot_date]

**Formato:** `#,0;-#,0;0`

```dax
VAR FechaCorte = [Última fecha de inventario]
RETURN IF(ISBLANK(FechaCorte), BLANK(),
    CALCULATE(SUM(FactInventory[on_hand_units]),
        REMOVEFILTERS(DimDate), FactInventory[snapshot_date] = FechaCorte))
```

### Combinaciones tienda y producto sin stock

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta filas de inventario con stock cero en la última fecha de corte seleccionada.

**Dónde se utiliza:** tarjeta: Productos sin stock por tienda

**Filtros y precauciones:** La unidad contada es una combinación tienda/producto según el grano de FactInventory; no es el número de SKU distintos en toda la empresa.

**Depende de:** Última fecha de inventario

**Campos de origen:** FactInventory[on_hand_units], FactInventory[snapshot_date]

**Formato:** `#,0;-#,0;0`

```dax
VAR FechaCorte = [Última fecha de inventario]
RETURN IF(ISBLANK(FechaCorte), BLANK(),
    CALCULATE(COUNTROWS(FactInventory),
        REMOVEFILTERS(DimDate), FactInventory[snapshot_date] = FechaCorte,
        FactInventory[on_hand_units] = 0))
```

### Última fecha de inventario

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Obtiene la fecha máxima de corte de inventario en el contexto seleccionado.

**Dónde se utiliza:** tarjeta: Última fecha de inventario

**Filtros y precauciones:** Si el período seleccionado no incluye un corte, devuelve vacío; no busca automáticamente un corte anterior al período.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactInventory[snapshot_date]

**Formato:** `dd/MM/yyyy`

```dax
MAX(FactInventory[snapshot_date])
```

### Medidas auxiliares de esta pestaña

### Unidades de todos los productos

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Calcula las unidades vendidas ignorando los filtros de DimProduct.

**Dónde se utiliza:** Auxiliar de: Cobertura de productos, Participación de unidades. No necesita aparecer como tarjeta para participar en el cálculo.

**Filtros y precauciones:** Es el denominador de participación y cobertura. Conserva filtros de tienda y fecha, pero elimina también los de categoría y SKU.

**Depende de:** Unidades vendidas

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `#,0;-#,0;0`

```dax
CALCULATE([Unidades vendidas], REMOVEFILTERS(DimProduct))
```

### Unidades sin producto identificado

**Tabla:** `FactSales`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta unidades asociadas al producto 0, eliminando previamente los filtros de producto.

**Dónde se utiliza:** Auxiliar de: Cobertura de productos. No necesita aparecer como tarjeta para participar en el cálculo.

**Filtros y precauciones:** No detecta por sí sola cualquier clave inexistente: la regla implementada usa específicamente product_id = 0.

**Depende de:** Unidades vendidas

**Campos de origen:** DimProduct[product_id]

**Formato:** `#,0;-#,0;0`

```dax
CALCULATE([Unidades vendidas], REMOVEFILTERS(DimProduct), DimProduct[product_id] = 0)
```

## 2. Ventas por producto

### Medidas utilizadas en visuales, filtros u ordenaciones

### Ventas de productos

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma los importes netos de venta para analizar productos y semanas retail.

**Dónde se utiliza:** tarjeta: Ventas (CLP); gráfico de barras: Ventas por producto · selecciona para filtrar; gráfico de líneas: Ventas por semana retail · año seleccionado y año anterior; tabla: Detalle de ventas por producto

**Filtros y precauciones:** Tiene el mismo campo base que Ventas netas CLP, pero utiliza SUM sin COALESCE: sin filas deja vacío. No resta devoluciones.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[net_amount_clp]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
SUM(FactSales[net_amount_clp])
```

### Ventas año anterior retail

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Recalcula las ventas en las fechas equivalentes del año retail anterior.

**Dónde se utiliza:** tarjeta: Ventas año anterior (CLP); gráfico de barras: Ventas por producto · selecciona para filtrar; gráfico de líneas: Ventas por semana retail · año seleccionado y año anterior; tabla: Detalle de ventas por producto

**Filtros y precauciones:** Recorta el calendario al último día de ventas cargado globalmente, comprueba las fechas comparables y la existencia de base anterior; TREATAS aplica esas fechas conservando los filtros de producto y tienda. El límite global no depende del producto seleccionado.

**Depende de:** Ventas de productos

**Campos de origen:** DimDate[Date], DimDate[FechaComparableAA], FactSales[sale_date]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
VAR Corte=CALCULATE(MAX(FactSales[sale_date]),REMOVEFILTERS())
VAR DiasActuales=COUNTROWS(FILTER(VALUES(DimDate[Date]),DimDate[Date]<=Corte))
VAR FechasAA=SELECTCOLUMNS(FILTER(DimDate,DimDate[Date]<=Corte && NOT ISBLANK(DimDate[FechaComparableAA])),"F",DimDate[FechaComparableAA])
VAR HayBase=CALCULATE(COUNTROWS(FactSales),REMOVEFILTERS(),TREATAS(FechasAA,DimDate[Date]))
RETURN IF(COUNTROWS(FechasAA)<>DiasActuales || HayBase=0,BLANK(),CALCULATE([Ventas de productos],REMOVEFILTERS(DimDate),TREATAS(FechasAA,DimDate[Date])))
```

### Variación ventas retail %

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Calcula (ventas actuales − ventas del año anterior retail) / ventas del año anterior retail.

**Dónde se utiliza:** tarjeta: Variación interanual; gráfico de barras: Ventas por producto · selecciona para filtrar; tabla: Detalle de ventas por producto

**Filtros y precauciones:** Es una variación porcentual de importes. Si el año anterior está vacío o es cero, devuelve vacío.

**Depende de:** Ventas año anterior retail, Ventas de productos

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
VAR AA=[Ventas año anterior retail] RETURN IF(NOT ISBLANK(AA),DIVIDE([Ventas de productos]-AA,AA))
```

### Unidades de productos

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma las unidades vendidas en el contexto de productos seleccionado.

**Dónde se utiliza:** tarjeta: Unidades vendidas; gráfico de barras: Ventas por producto · selecciona para filtrar; tabla: Detalle de ventas por producto

**Filtros y precauciones:** Usa SUM sin convertir automáticamente el vacío a cero.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactSales[quantity]

**Formato:** `#,0;-#,0;0`

```dax
SUM(FactSales[quantity])
```

### Meta ventas retail

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Fija el objetivo en 115% de las ventas del período retail comparable del año anterior.

**Dónde se utiliza:** tarjeta: Meta de ventas (+15%)

**Filtros y precauciones:** Equivale a crecer 15%. Solo se calcula si la base anterior es positiva. Respeta la selección de fechas y dimensiones; los años en curso usan el recorte de Ventas año anterior retail.

**Depende de:** Ventas año anterior retail

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `\$ #,0.00;\$ -#,0.00;\$ 0.00`

```dax
VAR Base=[Ventas año anterior retail] RETURN IF(Base>0,Base*1.15)
```

### Cumplimiento meta ventas retail %

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Divide las ventas actuales por la meta de ventas retail.

**Dónde se utiliza:** tarjeta: Cumplimiento de meta

**Filtros y precauciones:** 100% significa meta cumplida. Por ejemplo, crecer 7,47% puede dar 93,46% de cumplimiento frente a una meta de crecimiento del 15%. No modifica los datos de ventas.

**Depende de:** Meta ventas retail, Ventas de productos

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
DIVIDE([Ventas de productos],[Meta ventas retail])
```

## 3. Devoluciones

### Medidas utilizadas en visuales, filtros u ordenaciones

### Devoluciones del período

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta los identificadores distintos de devolución en el período.

**Dónde se utiliza:** tarjeta: Devoluciones; gráfico de líneas: Devoluciones por semana retail

**Filtros y precauciones:** A diferencia de Devoluciones, no aplica COALESCE. La fecha de análisis es return_date, no sale_date.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[return_id]

**Formato:** `#,0;-#,0;0`

```dax
DISTINCTCOUNT(FactReturns[return_id])
```

### Unidades devueltas del período

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma las cantidades de las devoluciones seleccionadas.

**Dónde se utiliza:** tarjeta: Unidades devueltas; gráfico de barras: Unidades devueltas por producto; tabla: Detalle de devoluciones

**Filtros y precauciones:** Usa SUM sin reemplazar un resultado vacío. En el detalle calcula las unidades de cada devolución.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[quantity]

**Formato:** `#,0;-#,0;0`

```dax
SUM(FactReturns[quantity])
```

### Reembolsos del período

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma los pesos reembolsados por las devoluciones seleccionadas.

**Dónde se utiliza:** tarjeta: Reembolsos (CLP); tabla: Detalle de devoluciones

**Filtros y precauciones:** Usa SUM sin reemplazar un resultado vacío.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactReturns[refund_clp]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
SUM(FactReturns[refund_clp])
```

### Variación devoluciones retail %

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Calcula (devoluciones actuales − devoluciones del año anterior retail) / devoluciones del año anterior retail.

**Dónde se utiliza:** tarjeta: Variación interanual

**Filtros y precauciones:** Compara cantidades de eventos, no porcentajes de unidades devueltas sobre unidades vendidas. Sin base válida devuelve vacío.

**Depende de:** Devoluciones año anterior retail, Devoluciones del período

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
VAR AA=[Devoluciones año anterior retail] RETURN IF(NOT ISBLANK(AA),DIVIDE([Devoluciones del período]-AA,AA))
```

### Devoluciones año anterior retail

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta las devoluciones de las mismas semanas y días del año retail anterior.

**Dónde se utiliza:** gráfico de líneas: Devoluciones por semana retail

**Filtros y precauciones:** Aplica la misma comprobación de fechas comparables y existencia de base que la comparación de ventas, usando FactReturns.

**Depende de:** Devoluciones del período

**Campos de origen:** DimDate[Date], DimDate[FechaComparableAA]

**Formato:** `#,0;-#,0;0`

```dax
VAR FechasAA = SELECTCOLUMNS(FILTER(VALUES(DimDate[FechaComparableAA]),NOT ISBLANK(DimDate[FechaComparableAA])),"F",DimDate[FechaComparableAA])
VAR DiasActuales = COUNTROWS(VALUES(DimDate[Date]))
VAR HayBase = CALCULATE(COUNTROWS(FactReturns),REMOVEFILTERS(),TREATAS(FechasAA,DimDate[Date]))
RETURN IF(COUNTROWS(FechasAA) <> DiasActuales || HayBase = 0, BLANK(),CALCULATE([Devoluciones del período],REMOVEFILTERS(DimDate),TREATAS(FechasAA,DimDate[Date])))
```

## 4. Stock semanal comparativo

### Medidas utilizadas en visuales, filtros u ordenaciones

### Stock cierre semanal

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma el stock disponible únicamente en la fecha del último corte seleccionado.

**Dónde se utiliza:** tarjeta: Stock al último corte seleccionado; gráfico de líneas: Stock al cierre semanal · año seleccionado y año anterior; tabla: Detalle semanal del stock

**Filtros y precauciones:** Es un saldo semi-aditivo: suma productos y tiendas, pero no fechas ni cierres semanales. Sin corte en el contexto devuelve vacío.

**Depende de:** Fecha corte semanal

**Campos de origen:** FactInventory[on_hand_units], FactInventory[snapshot_date]

**Formato:** `#,0;-#,0;0`

```dax
VAR Corte=[Fecha corte semanal]
RETURN IF(NOT ISBLANK(Corte),CALCULATE(SUM(FactInventory[on_hand_units]),REMOVEFILTERS(DimDate),FactInventory[snapshot_date]=Corte))
```

### Stock misma semana año anterior

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Obtiene el stock en la fecha equivalente de la misma semana retail del año anterior.

**Dónde se utiliza:** tarjeta: Stock misma semana año anterior; gráfico de líneas: Stock al cierre semanal · año seleccionado y año anterior; tabla: Detalle semanal del stock

**Filtros y precauciones:** Busca FechaComparableAA para el día del corte actual. Si el último corte es viernes, compara con el viernes equivalente; conserva tienda, producto y categoría. Si falta la fecha o el corte comparable devuelve vacío.

**Depende de:** Fecha corte semanal

**Campos de origen:** DimDate[Date], DimDate[FechaComparableAA], FactInventory[on_hand_units]

**Formato:** `#,0;-#,0;0`

```dax
VAR Corte=[Fecha corte semanal]
VAR FechaAA=IF(NOT ISBLANK(Corte),CALCULATE(MAX(DimDate[FechaComparableAA]),REMOVEFILTERS(DimDate),DimDate[Date]=Corte))
RETURN IF(NOT ISBLANK(FechaAA),CALCULATE(SUM(FactInventory[on_hand_units]),REMOVEFILTERS(DimDate),DimDate[Date]=FechaAA))
```

### Variación stock interanual %

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Calcula (stock actual − stock de la misma semana y día anterior) / stock comparable.

**Dónde se utiliza:** tarjeta: Variación interanual; tabla: Detalle semanal del stock

**Filtros y precauciones:** Devuelve una razón: 0,243 se muestra como 24,30%. Sin base o con denominador cero devuelve vacío.

**Depende de:** Stock cierre semanal, Stock misma semana año anterior

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `0.00%;-0.00%;0.00%`

```dax
VAR Actual=[Stock cierre semanal] VAR AA=[Stock misma semana año anterior] RETURN IF(NOT ISBLANK(Actual) && NOT ISBLANK(AA),DIVIDE(Actual-AA,AA))
```

### Variación semanal del stock

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Resta el saldo de la semana anterior al cierre actual, en unidades.

**Dónde se utiliza:** tarjeta: Variación vs. semana anterior; gráfico de columnas: Cambio del saldo de stock frente al semana anterior; tabla: Detalle semanal del stock

**Filtros y precauciones:** Puede ser positiva o negativa. No es un registro de movimientos logísticos ni desglosa compras, transferencias o ajustes. Si falta un cierre devuelve vacío.

**Depende de:** Stock cierre semana anterior, Stock cierre semanal

**Campos de origen:** Se obtiene a través de las medidas auxiliares.

**Formato:** `#,0;-#,0;0`

```dax
VAR Actual=[Stock cierre semanal] VAR Anterior=[Stock cierre semana anterior] RETURN IF(NOT ISBLANK(Actual) && NOT ISBLANK(Anterior),Actual-Anterior)
```

### Fecha corte semanal

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Obtiene la última fecha de inventario disponible en el contexto seleccionado.

**Dónde se utiliza:** gráfico de líneas: Stock al cierre semanal · año seleccionado y año anterior; tabla: Detalle semanal del stock

**Filtros y precauciones:** En cada semana fija el día real del cierre. Una semana parcial termina en el último día cargado. En el total usa el último corte de todo el contexto.

**Depende de:** Ninguna medida auxiliar.

**Campos de origen:** FactInventory[snapshot_date]

**Formato:** `dd/MM/yyyy`

```dax
MAX(FactInventory[snapshot_date])
```

### Productos tienda sin stock

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta posiciones producto-tienda agotadas en la fecha del cierre semanal.

**Dónde se utiliza:** tabla: Detalle semanal del stock

**Filtros y precauciones:** No cuenta SKU distintos en toda la empresa ni suma quiebres de semanas diferentes.

**Depende de:** Fecha corte semanal

**Campos de origen:** FactInventory[on_hand_units], FactInventory[snapshot_date]

**Formato:** `#,0;-#,0;0`

```dax
VAR Corte=[Fecha corte semanal]
RETURN IF(NOT ISBLANK(Corte),CALCULATE(COUNTROWS(FactInventory),REMOVEFILTERS(DimDate),FactInventory[snapshot_date]=Corte,FactInventory[on_hand_units]=0))
```

### Medidas auxiliares de esta pestaña

### Stock cierre semana anterior

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Calcula el último saldo disponible de la semana retail inmediatamente anterior.

**Dónde se utiliza:** Auxiliar de: Variación semanal del stock. No necesita aparecer como tarjeta para participar en el cálculo.

**Filtros y precauciones:** Obtiene el lunes de la semana actual y busca la semana iniciada siete días antes. En una semana actual parcial, el cierre anterior puede ser el domingo precedente. No salta semanas vacías.

**Depende de:** Fecha corte semanal, Stock cierre semanal

**Campos de origen:** DimDate[InicioSemana]

**Formato:** `#,0;-#,0;0`

```dax
VAR Corte=[Fecha corte semanal]
VAR Inicio=Corte-WEEKDAY(Corte,2)+1
RETURN IF(NOT ISBLANK(Corte),CALCULATE([Stock cierre semanal],REMOVEFILTERS(DimDate),DimDate[InicioSemana]=Inicio-7))
```

## Medidas definidas sin uso en el informe actual

Se incluyen para que el inventario sea completo. No están asignadas a visuales ni alimentan medidas utilizadas. No se han eliminado como parte de esta documentación.

### Devoluciones sin motivo

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Cuenta devoluciones con Motivo igual a No informado.

**Dónde se utiliza:** Sin uso directo ni indirecto en las cuatro pestañas actuales.

**Filtros y precauciones:** Medida definida pero no utilizada. No existe gráfico de motivos; los motivos reales no están disponibles y el dataset usa No informado.

**Depende de:** Devoluciones del período

**Campos de origen:** FactReturns[Motivo]

**Formato:** `#,0;-#,0;0`

```dax
CALCULATE([Devoluciones del período],KEEPFILTERS(FactReturns[Motivo]="No informado"))
```

### Reembolsos año anterior retail

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma reembolsos en las fechas comparables del año retail anterior.

**Dónde se utiliza:** Sin uso directo ni indirecto en las cuatro pestañas actuales.

**Filtros y precauciones:** Medida definida, sin uso directo ni indirecto en las páginas actuales.

**Depende de:** Reembolsos del período

**Campos de origen:** DimDate[Date], DimDate[FechaComparableAA]

**Formato:** `\$ #,0;\$ -#,0;\$ 0`

```dax
VAR FechasAA = SELECTCOLUMNS(FILTER(VALUES(DimDate[FechaComparableAA]),NOT ISBLANK(DimDate[FechaComparableAA])),"F",DimDate[FechaComparableAA])
VAR DiasActuales = COUNTROWS(VALUES(DimDate[Date]))
VAR HayBase = CALCULATE(COUNTROWS(FactReturns),REMOVEFILTERS(),TREATAS(FechasAA,DimDate[Date]))
RETURN IF(COUNTROWS(FechasAA) <> DiasActuales || HayBase = 0, BLANK(),CALCULATE([Reembolsos del período],REMOVEFILTERS(DimDate),TREATAS(FechasAA,DimDate[Date])))
```

### Unidades año anterior retail

**Tabla:** `DimDate`. **Estado al exportar:** Ready.

**Qué hace:** Suma las unidades vendidas en las fechas retail comparables anteriores.

**Dónde se utiliza:** Sin uso directo ni indirecto en las cuatro pestañas actuales.

**Filtros y precauciones:** Medida definida, sin uso directo ni indirecto en las páginas actuales. Su fórmula no incorpora el recorte al último día cargado añadido a la medida monetaria de ventas.

**Depende de:** Unidades de productos

**Campos de origen:** DimDate[Date], DimDate[FechaComparableAA]

**Formato:** `#,0;-#,0;0`

```dax
VAR FechasAA = SELECTCOLUMNS(FILTER(VALUES(DimDate[FechaComparableAA]),NOT ISBLANK(DimDate[FechaComparableAA])),"F",DimDate[FechaComparableAA])
VAR DiasActuales = COUNTROWS(VALUES(DimDate[Date]))
VAR HayBase = CALCULATE(COUNTROWS(FactSales),REMOVEFILTERS(),TREATAS(FechasAA,DimDate[Date]))
RETURN IF(COUNTROWS(FechasAA) <> DiasActuales || HayBase = 0, BLANK(),CALCULATE([Unidades de productos],REMOVEFILTERS(DimDate),TREATAS(FechasAA,DimDate[Date])))
```

## Calendario calculado DimDate

La semana 1 contiene el 1 de enero y comienza el lunes anterior o ese mismo día. 30-12-2024 = 2025/S01; 06-01-2025 = 2025/S02; 29-12-2025 = 2026/S01. 2024, 2025 y 2026 tienen 52 semanas retail. Algunos años tienen 53: si la semana no tiene equivalente anterior, FechaComparableAA queda vacía. El calendario cubre años completos aunque los hechos terminen el 30-10-2026.

| Campo | Significado |
|---|---|
| Date / Year / Month / MonthNumber | Fecha, año y mes calendario; Month se ordena por MonthNumber. |
| YearMonth / YearMonthSort | Período calendario y clave numérica para ordenarlo. |
| AnioRetail / SemanaRetail / EtiquetaSemana | Año comercial, semana y etiqueta S01–S53. |
| InicioSemana / FinSemana | Lunes y domingo de la semana prevista; el corte disponible puede ser anterior al domingo. |
| FechaComparableAA | Mismo número de semana retail y mismo día de la semana en el año anterior. |

```dax
-- Tabla calculada: DimDate. Semana 1 contiene el 1 de enero.
VAR Fechas = UNION(
    SELECTCOLUMNS(FactSales,"F",FactSales[sale_date]),
    SELECTCOLUMNS(FactReturns,"F",FactReturns[return_date]),
    SELECTCOLUMNS(FactInventory,"F",FactInventory[snapshot_date]))
VAR MinF = MINX(Fechas,[F])
VAR MaxF = MAXX(Fechas,[F])
VAR Base = ADDCOLUMNS(
    CALENDAR(DATE(YEAR(MinF),1,1),DATE(YEAR(MaxF),12,31)),
    "Year",YEAR([Date]),"Month",FORMAT([Date],"MMM","es-CL"),"MonthNumber",MONTH([Date]),
    "YearMonth",FORMAT([Date],"yyyy-MM"),"YearMonthSort",YEAR([Date])*100+MONTH([Date]),
    "InicioSemana",[Date]-WEEKDAY([Date],2)+1,
    "AnioRetail",VAR Enero = DATE(YEAR([Date])+1,1,1)
        VAR InicioSiguiente = Enero-WEEKDAY(Enero,2)+1
        RETURN YEAR([Date])+IF([Date]>=InicioSiguiente,1,0))
VAR Semanas = ADDCOLUMNS(Base,
    "SemanaRetail",VAR Enero=DATE([AnioRetail],1,1)
        VAR Inicio=Enero-WEEKDAY(Enero,2)+1
        RETURN 1+INT(DIVIDE([Date]-Inicio,7)),
    "FinSemana",[InicioSemana]+6)
RETURN ADDCOLUMNS(Semanas,
    "EtiquetaSemana","S" & FORMAT([SemanaRetail],"00"),
    "FechaComparableAA",VAR EneroAA=DATE([AnioRetail]-1,1,1)
        VAR InicioAA=EneroAA-WEEKDAY(EneroAA,2)+1
        VAR Enero=DATE([AnioRetail],1,1)
        VAR Inicio=Enero-WEEKDAY(Enero,2)+1
        VAR Comparable=InicioAA+([SemanaRetail]-1)*7+WEEKDAY([Date],2)-1
        RETURN IF(Comparable<Inicio,Comparable,BLANK()))
```

## Catálogo de seis KPI

Las fichas completas viven en `dashboard/kpis.py`; su origen es el mismo modelo Gold. La ficha de stock de Streamlit es diaria; la pestaña de Power BI presenta cierres semanales.

| ID | KPI | Meta | Alerta | Responsable |
|---|---|---|---|---|
| KPI-01 | Ventas del año retail | ≥ 115% de las ventas del período retail comparable del año anterior (+15%) | Ventas actuales por debajo de la meta de crecimiento del 15% | Gerencia Comercial |
| KPI-02 | Variación interanual de ventas | ≥ 15% | < 15% | Gerencia Comercial |
| KPI-03 | Variación interanual de devoluciones | ≤ 0% | > 10% | Jefatura de Experiencia de Cliente |
| KPI-04 | Stock al último corte diario | ≥ misma fecha del año anterior | < 90% de la fecha comparable | Jefatura de Operaciones |
| KPI-05 | Tasa de quiebre de stock | ≤ 5% | > 10% | Jefatura de Operaciones |
| KPI-06 | Ticket promedio | Pendiente de definir | Sin umbral de alerta definido | Gerencia Comercial |

## Fuentes y grano de los datos

| Tabla Power BI | Fuente | Grano |
|---|---|---|
| FactSales | vista_detalle_ventas | Línea de comprobante |
| FactReturns | vista_detalle_devoluciones | Evento de devolución |
| FactInventory | vista_stock_tiendas | Fecha × producto × tienda |
| DimProduct | dim_producto | Producto |
| DimStore | dim_sucursal_canal | Sucursal/canal |
| DimDate | Tabla calculada DAX | Día |

La fuente persistente es `resultados/dataretail360.sqlite`, de solo lectura para los consumidores. El PBIX importa los datos mediante Python; requiere Actualizar después de reconstruir Gold. Los CSV antiguos de `datos/powerbi/` no alimentan este informe.

SHA-256 del PBIX usado al generar este glosario: `e4d8b855a91ea2c96c716f784bc4ec26acfb0f3655e7737c8c8fa3c5baf596d6`.

Para regenerar los documentos: actualizar primero `modelo_documentado.json` con una exportación del modelo y ejecutar `python -m src.mantenimiento.generar_glosario_powerbi`. Las descripciones están en `datos/powerbi/descripciones_medidas.json`.
