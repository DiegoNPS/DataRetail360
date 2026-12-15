# IA local gratuita para la EFT

Proveedor: Ollama en `http://127.0.0.1:11434`. Modelo inicial:
`qwen2.5-coder:1.5b` (986 MB, licencia Apache 2.0 según su ficha oficial).
No hay API key ni pago por consulta. Se utiliza CPU/GPU y memoria del equipo;
no se promete rendimiento ni exactitud equivalente a un modelo remoto grande.

1. Ejecutar `PREPARAR_IA_LOCAL.cmd` una vez. Instala/inicia Ollama y descarga el modelo.
2. Abrir Streamlit y seleccionar **IA local gratuita (Ollama)**.
3. Escribir la pregunta y enviar. Se genera JSON estructurado con SQL,
   explicación y supuestos; luego se valida y ejecuta sobre SQLite Gold.
4. Revisar SQL, fechas, grano, filtros y resultado. Descargar la evidencia.

Primera respuesta: puede cargar el modelo en RAM. Espera local máxima 90 s;
SQL máximo 5 s y 200 filas. No se reenvía la solicitud a un servicio de pago si falla.
Los pesos del modelo no se incluyen en el entregable; en otro equipo deben descargarse.

| Código | Acción |
|---|---|
| OLLAMA_NO_DISPONIBLE | Ejecutar PREPARAR_IA_LOCAL.cmd e iniciar el servidor. |
| MODELO_NO_INSTALADO | Descargar el modelo seleccionado con ollama pull. |
| TIEMPO_LOCAL | Cerrar aplicaciones pesadas, esperar la carga inicial o reducir la pregunta. |
| RESPUESTA_INVALIDA | Reformular la pregunta. No se sustituye por una respuesta prefijada. |
| MODELO_REMOTO | Elegir un modelo local descargado; el modo cloud está bloqueado. |

## Evidencia real

`python -m src.mantenimiento.validar_ia_local` ejecuta cuatro preguntas reales,
compara cada escalar con SQLite y guarda `resultados/evidencias_eft/ia_local_real.json`.
El archivo distingue respuestas reales de pruebas simuladas; no acredita preguntas
arbitrarias ni elimina la necesidad de revisión humana.

Solo se pasan esquema y pregunta al modelo. No se envían filas de clientes,
correos ni datos a Internet durante la inferencia local.

Referencias: https://docs.ollama.com/api/generate,
https://docs.ollama.com/capabilities/structured-outputs,
https://ollama.com/library/qwen2.5-coder:1.5b.
