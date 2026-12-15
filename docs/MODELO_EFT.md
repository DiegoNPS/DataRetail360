# Modelo dimensional de DataRetail360

La Gold contiene una constelación de tres hechos que comparten dimensiones
conformadas. Cada estrella mantiene su propio grano; los hechos no se unen
directamente por producto/fecha/tienda sin agregación previa.

```mermaid
flowchart LR
    B["Bronze: 8 CSV y manifiesto"] --> S["Silver: 8 Parquet validados"]
    S --> G["Gold: SQLite con auditoría"]
    G --> V["Ventas: una línea de comprobante"]
    G --> D["Devoluciones: un evento"]
    G --> I["Inventario: fecha × producto × tienda"]
    F["dim_fecha"] --> V & D & I
    P["dim_producto"] --> V & D & I
    T["dim_sucursal_canal"] --> V & D & I
    C["dim_cliente: versión SCD 2"] --> V & D
    V & D & I --> A["Streamlit y Power BI"]
```

| Hecho | Grano | Medidas principales | Precaución |
|---|---|---|---|
| hecho_ventas | sistema de origen × comprobante × línea | cantidad, bruto, descuento, importe tras descuento | Una línea no equivale a una transacción; contar comprobantes distintos. |
| hecho_devoluciones | un evento de devolución | cantidad devuelta, importe devuelto | Una venta puede recibir varios eventos. Agregar antes de unir. |
| hecho_stock_diario | una fecha × producto × tienda física | físico, reservado, disponible, tránsito, valor | Semiaditivo en el tiempo; último corte o serie por fecha. |

Las relaciones de cada dimensión al hecho son uno a muchos. En Power BI, el
filtro debe propagarse desde la dimensión hacia los hechos. No se requiere una
relación directa entre tablas de hechos para que los filtros comunes funcionen.

Jerarquías: año/trimestre/mes/día y año retail/semana/día; categoría/subcategoría/
producto; país/región/comuna/sucursal. La dimensión de sucursal conserva latitud y
longitud para contexto espacial. Los canales digitales no son tiendas con stock.

## Evolución temporal

- SCD 1: correo del cliente y correcciones del nombre de producto. Se sobrescribe
  el atributo; la auditoría conserva anterior/nuevo cuando corresponde.
- SCD 2: región y segmento de clientes. Intervalos `[vigente_desde, vigente_hasta)`
  y una versión actual por identidad. La venta resuelve la versión de su fecha.
- SCD 3: categoría/subcategoría de producto; columnas actual/anterior y fecha de
  cambio. Conserva el estado anterior, no toda la historia como SCD 2.

La base vigente tiene 400 clientes aceptados y 1.200 versiones. Los 500 registros
Bronze incluyen 100 copias normalizadas; no representan 500 identidades Gold.

## Diferencia entre modelo de almacén y consumo BI

El almacén tiene cuatro dimensiones y tres hechos, además de auditoría. Power BI
consume seis tablas: DimDate, DimProduct, DimStore, FactSales, FactReturns y
FactInventory. La dimensión de clientes/SCD sigue en Gold para ETL y validación,
pero no se expone como tabla de análisis personal en el dashboard.

Los nombres «Ventas netas CLP» de la interfaz BI suman ventas tras descuentos.
La medida «Ventas después de devoluciones» resta reembolsos por sus propias fechas.
No son métricas intercambiables: debe declararse el criterio temporal.
