# Antecedente: diagnóstico de la integración OpenAI retirada

Este archivo conserva la revisión del servicio anterior. La integración vigente
es local y gratuita: consulte [IA_LOCAL.md](IA_LOCAL.md). Los códigos de API,
claves y cuotas de esta sección no se aplican al modo actual.

La consulta usa Responses con salida estructurada: SQL, explicación y supuestos.
No se llama a OpenAI hasta enviar el formulario. El estado distingue generación
remota y ejecución local, y el resultado permanece visible al interactuar.

| Código en pantalla | Qué significa | Acción |
|---|---|---|
| SIN_CLAVE | No hay credencial disponible. | Ingresar la API key en el campo protegido. |
| CLAVE_INVALIDA | OpenAI devuelve 401. | Revisar clave vigente y proyecto. |
| SIN_PERMISO | OpenAI devuelve 403. | Revisar permisos del proyecto y recurso. |
| MODELO_NO_DISPONIBLE | OpenAI devuelve 404. | Revisar nombre del modelo y acceso de la cuenta. |
| SIN_CUOTA | La API indica insufficient_quota. | Revisar saldo/cuota y facturación de la API. |
| LIMITE_API | La API devuelve 429 sin indicar falta de cuota. | Esperar antes de reintentar. |
| TIEMPO_API | Se alcanza el tiempo de espera de red de 30 s. | Revisar conectividad o reintentar. No hay reintentos automáticos. |
| CONEXION_API | El cliente no conecta. | Revisar red, proxy, firewall y certificados. |
| SOLICITUD_RECHAZADA | Configuración rechazada por la API. | Revisar compatibilidad del modelo con Responses/salida estructurada. |
| SIN_PROPUESTA | Rechazo del modelo o salida sin propuesta completa. | Reformular con una pregunta más concreta. |
| ERROR_LOCAL | Fallo local no clasificado como error API. | Revisar dependencias y base Gold. |

El SQL local tiene un límite de 5 s y 200 filas de salida. Una agregación que
multiplica tablas puede tardar demasiado aunque devuelva una sola fila: el límite
de filas no sustituye al de tiempo. El autor de la pregunta debe revisar el grano.

El equipo debe probar una consulta real con su cuenta. Las pruebas automáticas
simulan respuestas y errores; no verifican saldo, permisos o validez de una clave.
Una respuesta exitosa debe contrastarse con las consultas curadas y descargarse
como evidencia. El diagnóstico no almacena ni imprime claves o cabeceras.
