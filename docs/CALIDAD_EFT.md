# Calidad y conciliación de la versión EFT

Revisión: 15-12-2026. Dataset sintético con semilla 360. Los volúmenes corresponden
al manifiesto Bronze y a la Gold incluida, no al conjunto antiguo.

| Fuente | Filas Bronze | Resultado registrado |
|---|---:|---|
| sucursales | 7 | 5 tiendas físicas y 2 canales digitales |
| productos | 100 | claves únicas; jerarquía categoría/subcategoría |
| clientes | 500 | 100 copias normalizadas; 400 identidades aceptadas |
| cambios_cliente | 800 | 1.200 versiones SCD 2; una actual por cliente |
| cambios_producto | 50 | 20 correcciones SCD 1 y 30 cambios SCD 3 |
| ventas | 48.418 | una línea por origen, comprobante y número de línea |
| devoluciones | 2.102 | evento vinculado a una venta aceptada |
| stock_diario | 517.000 | 1.034 cortes de 500 posiciones; fecha × producto × tienda |

La conciliación cumple `leídas = aceptadas + rechazadas + duplicadas` en las ocho
fuentes. Esta carga presenta cero rechazos y 100 duplicados de clientes. No se
deben atribuir a esta ejecución los errores deliberados del dataset anterior.

## Controles implementados

- Bronze: contrato de columnas y SHA-256; edición válida advertida y auditada.
  Cambios durante la ejecución impiden publicar.
- Silver: normalización, correos, unicidad, referencias, medidas, fechas,
  devoluciones acumuladas, grano de stock y persistencia Parquet verificada.
- Gold: claves foráneas, versiones SCD sin solapamientos, una versión actual,
  correspondencia temporal de la venta con el cliente y conciliación uno a uno.
- Stock: disponible = físico - reservado; no negativo, solo tiendas físicas.
  Se suma entre productos y tiendas en una fecha, nunca entre fechas como saldo.
- Publicación: base temporal validada antes de reemplazar la anterior;
  correcciones de correo conservadas en `etl_cambios_cliente`.

Las pruebas aisladas introducen correos inválidos, duplicados, cambios de fuente,
escrituras SQL y consultas costosas. Su éxito acredita esos controles; no demuestra
que esos errores estuvieran presentes en la carga vigente ni valida una respuesta
generativa real del modelo local.

## Evidencia reproducible

`python -m src.mantenimiento.auditar_eft` genera inventario de tablas, métricas,
huellas de fuentes, integridad, SCD y consultas de referencia en
`resultados/evidencias_eft/validacion_tecnica.json`, sin exportar correos ni claves.

`python -m unittest discover -s pruebas -v` verifica el código. La demostración
de IA requiere además guardar una respuesta real y contrastarla con SQL de referencia.
