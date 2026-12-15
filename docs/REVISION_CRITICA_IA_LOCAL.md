# Revisión crítica de respuestas reales de IA local

Modelo: Qwen2.5-Coder 1.5B, ejecutado con Ollama en el equipo del proyecto.
Fecha: 15/12/2026. No se empleó una API de pago ni una respuesta simulada.

## Primera ejecución real

La evidencia original se conserva en
`resultados/evidencias_eft/ia_local_primera_revision.json`.

| Pregunta | Resultado del SQL generado | Referencia Gold | Revisión |
|---|---:|---:|---|
| Stock disponible del último corte | 5.417 | 5.417 | Cifra correcta; supuesto textual incorrecto. |
| Posiciones sin stock del último corte | 4 | 4 | Cifra y filtro de último corte correctos. |
| Ventas tras descuentos del año retail 2025 | 12.864.220.745 CLP | 12.864.220.745 CLP | Cifra correcta; usa anio_retail, no año calendario. |

El modelo afirmó en sus supuestos: «El stock disponible puede ser negativo si hay
stock en transito o reservado». Es una afirmación no sustentada y contraria a las
reglas del proyecto. Disponible = físico - reservado y la reserva no puede superar
al físico; el stock en tránsito es una medida separada. La validación del SQL y
la coincidencia numérica no detectaban por sí solas ese error de explicación.

Acción: descartar el supuesto, contrastar las restricciones Silver/Gold y añadir al
contexto del modelo la regla no negativa. Se preserva la primera respuesta, sin
reescribirla para aparentar que el modelo no se equivocó.

La ejecución final se guarda en `ia_local_real.json` e incluye también la pregunta
original del usuario sin instrucciones especiales. Las comprobaciones numéricas
se contrastan automáticamente. El modelo puede repetir supuestos o describirlos
imprecisamente: estos textos no se aceptan como reglas del negocio.
La pantalla presenta explícitamente la regla validada de Gold para facilitar la revisión.
La conciliación automática
evalúa cifras, no certifica que cada frase o conclusión de negocio sea correcta.
El equipo debe revisar textos, períodos, unidades y filtros antes de comunicarla.

## Otro riesgo semántico controlado

`validacion_tecnica.json` contiene un caso didáctico rotulado como tal: sumar todos
los snapshots y presentarlos como stock actual. Es SQL válido, pero una métrica
incorrecta. No se afirma que ese ejemplo lo haya generado el modelo.
