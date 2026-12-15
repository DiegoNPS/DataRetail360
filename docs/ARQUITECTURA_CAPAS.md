# Arquitectura Bronze–Silver–Gold

## Bronze

`datos/entrada/` contiene los ocho CSV oficiales y `manifiesto.json`. La
extracción lee todo como texto, valida columnas y compara cantidad de filas y
SHA-256 con esa línea base. Una diferencia de contenido se marca `MODIFICADA`,
se avisa por consola/log y se persiste en `etl_fuentes`; un cambio de columnas
sí rompe el contrato. La publicación vuelve a comprobar las huellas observadas
para impedir cambios durante una ejecución. Bronze no corrige correos, no
elimina duplicados y no crea claves analíticas.

## Silver

`src/silver/pipeline.py` coordina módulos independientes por dominio:

- `clientes.py`: clientes y cambios históricos
- `productos.py`: productos y correcciones o reclasificaciones
- `sucursales.py`: sucursales, canales y geografía
- `ventas.py`: grano, importes, referencias y duplicados de ventas
- `devoluciones.py`: correspondencia y acumulación de devoluciones
- `stock.py`: grano fecha-producto-tienda y medidas de inventario
- `persistencia.py`: escritura, lectura y verificación física de Silver

El pipeline produce ocho entidades:

- `clientes_limpios`
- `cambios_cliente_limpios`
- `productos_limpios`
- `cambios_producto_limpios`
- `sucursales_limpias`
- `ventas_limpias`
- `devoluciones_limpias`
- `stock_diario_limpio`

Las entidades usan identificadores naturales, fechas de negocio y tipos
explícitos. Silver valida duplicados, referencias, vigencias, importes y
devoluciones acumuladas. No contiene claves sustitutas, dimensiones ni hechos.

`src/silver/persistencia.py` escribe Parquet Snappy, auditoría y manifiesto en
un conjunto temporal, verifica la lectura de vuelta y publica mediante
intercambio seguro.

## Gold

`src/gold/pipeline.py` solo recibe las entidades Silver reabiertas desde disco.
La implementación separa `dimensiones.py`, `hechos.py` y `conciliacion.py`,
mientras que `src/carga/gold/` mantiene separados el modelo físico, las cargas,
las vistas, la auditoría, las métricas y las validaciones. Allí se construyen:

- `dim_fecha`
- `dim_producto` con SCD 1 y SCD 3
- `dim_cliente` con SCD 1 para correo y SCD 2 para región/segmento
- `dim_sucursal_canal`
- `hecho_ventas`
- `hecho_devoluciones`
- `hecho_stock_diario`, snapshot periódico por fecha, producto y tienda

Cada venta Silver debe producir exactamente un hecho y cada devolución Silver
debe resolver exactamente una venta Gold. Cualquier desacuerdo detiene la
publicación.

`hecho_stock_diario` no se mezcla con el grano transaccional de ventas. Sus
medidas son aditivas entre productos o tiendas para una misma fecha y
semiaditivas en el tiempo: para analizar varios días se debe utilizar cierre,
promedio, mínimo o máximo, nunca la suma directa de snapshots.

El control de clientes compara la dimensión actual con la última Gold publicada.
Los cambios de correo conservan valor anterior/nuevo en `etl_cambios_cliente`;
también se registran altas y bajas. La primera ejecución solo fija la línea base
y el historial se copia a la nueva base antes del reemplazo atómico, por lo que
la reconstrucción completa no elimina esa trazabilidad.

`src/carga/gold/` crea la base temporal, inserta dimensiones antes que hechos,
carga la auditoría, ejecuta controles SQL y publica SQLite solo si todos los
controles terminan en cero.

## Decisión sobre volumen y datos legibles

La versión vigente usa el dataset pequeño generado con semilla 360: 48.418
líneas de venta, 2.102 devoluciones, 100 productos y 7 sucursales/canales.
Bronze contiene 500 filas de clientes: 100 son copias normalizadas; Silver conserva
400 identidades y Gold representa 1.200 versiones SCD 2 a partir de 800 cambios.
Los 50 cambios de producto incluyen 20 correcciones SCD 1 y 30 reclasificaciones SCD 3.
Los casos adversos de correos, referencias y medidas se ejercitan en pruebas
aisladas; no deben presentarse como rechazos observados de esta carga, que registra cero.

El historial de stock aporta 517.000 filas: 1.034 cierres diarios, 100 productos
por 5 tiendas físicas, desde el 01-01-2024 hasta el 30-10-2026. Los canales
digitales no se tratan como ubicaciones físicas de inventario. Las métricas de
stock actual filtran el último cierre; el historial completo queda disponible
para analizar evolución, quiebres y reposiciones sin cambiar el modelo.

Los nombres y correos son sintéticos. No se reemplazaron silenciosamente por
datos personales reales. `datos/muestra_calidad/clientes_muestra.csv` incorpora
nombres ficticios plausibles y correos deliberadamente inválidos o duplicados.
Se mantiene separado de las fuentes oficiales y se analiza en el notebook de
calidad, por lo que mejora la demostración sin cambiar la línea base.

