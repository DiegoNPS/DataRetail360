# Perfil histórico del dataset anterior

Este archivo conserva los antecedentes del conjunto grande anterior. Sus cifras
no corresponden a la entrega EFT vigente. Consulte [CALIDAD_EFT.md](CALIDAD_EFT.md)
para el perfil actual y no mezcle ambos conjuntos en el informe final.

## Resumen

| Fuente | Filas | Hallazgos relevantes |
|---|---:|---|
| sucursales | 22 | 2 canales digitales sin geografía, condición permitida |
| productos | 1.000 | claves únicas y jerarquías válidas |
| clientes | 10.108 | 100 copias normalizadas y 8 correos rechazados; quedan 10.000 identidades |
| cambios_cliente | 2.000 | eventos SCD 2 válidos |
| cambios_producto | 50 | 30 correcciones SCD 1 y 20 reclasificaciones SCD 3 |
| ventas | 125.854 | 626 copias idénticas y errores deliberados |
| devoluciones | 4.618 | 1 copia idéntica y errores deliberados |
| stock_diario | 600.000 | 30 cierres diarios con grano único; 1.000 productos en 20 tiendas físicas |

## Riesgos y tratamiento

- **Duplicados de venta:** 626 copias exactas y claves conflictivas controladas.
  Silver audita las copias y rechaza los conflictos.
- **Integridad:** existen filas deliberadas con cliente, producto o sucursal
  desconocidos. Se rechazan antes de Gold.
- **Fechas y medidas:** existe una fecha de venta inválida, una cantidad
  negativa, un precio vacío y un descuento de 120 %. Se conservan en Bronze y
  aparecen en la auditoría Silver.
- **Devoluciones:** existen eventos anteriores a la venta, sin venta aceptada o
  con acumulados incoherentes. Se rechazan sin alterar el hecho de venta.
- **Correos:** dominios Gmail, Hotmail, Outlook y example.com/example.org con subdominios. Silver normaliza, valida formato y rechaza 7 malformados y 1 vacío. No consulta DNS ni comprueba buzones. Véase `VALIDACION_CORREOS.md`.
- **Stock:** no admite cantidades negativas, reservas superiores al stock físico,
  productos desconocidos, canales digitales ni duplicados en el grano
  fecha-producto-tienda. Cada fecha debe contener 20.000 posiciones. Gold vuelve
  a comprobar las fórmulas de disponible y valor, y el resumen de stock actual
  usa sólo la fecha máxima para respetar la semiaditividad temporal.

## Controles automatizados

Las pruebas comprueban huellas Bronze, contrato Silver, ausencia de claves Gold
en Parquet, conciliación, conteos y métricas Gold, claves foráneas y siete vistas.
El notebook de calidad conserva el código y las tablas de evidencia.

## Muestra legible

`datos/muestra_calidad/clientes_muestra.csv` contiene 12 identidades ficticias
con nombres plausibles: 8 correos con formato válido, 3 mal formados, 1 vacío y
un valor repetido que afecta a 2 filas. Es una demostración separada; nunca se
mezcla con Bronze oficial.
