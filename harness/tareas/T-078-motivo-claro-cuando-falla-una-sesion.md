---
id: T-078
titulo: Motivo claro cuando falla una sesión
estado: hecha
rama: codex/T-078-motivo-claro-cuando-falla-una-sesion
creada: 2026-12-14
pr: '#147'
---

## Objetivo
Que cuando una sesión de trabajo falle, el panel diga qué falló (el motor, su tope de tiempo o Codex), en qué etapa y a los cuántos minutos,
y que quede un registro local para investigarlo. Hoy solo dice "El turno falló.".

**Depende de T-077** (las dos tocan `motor_autocad.py`): arrancá cuando T-077 esté mergeada.

## Contexto mínimo
- Origen: la sesión #7 del piloto falló a los 420,2 s y nunca se supo por qué (`spikes/s0-codex/resultados/T-076.md`). Se descartó el tope.
- `conector/conector_gsp/sesion.py` → `_turno`: en `turn/completed` mira `turn.status` y **descarta `turn.error`**; `_ejecutar` informa el
  texto fijo "El turno falló.". `_informar` manda `error` en `sesion_fin` (tope de 2.000 caracteres en `app/conector_protocolo.py` → `SesionFin`).
- Forma del error, según `codex app-server generate-json-schema` 0.156.1: `turn.error` = `{message, codexErrorInfo, additionalDetails}`.
  `codexErrorInfo` es un texto (`contextWindowExceeded`, `usageLimitExceeded`, `rateLimitExceeded`, `serverOverloaded`, `unauthorized`,
  `internalServerError`, `badRequest`, `sandboxError`, `other`, …) o un objeto de una clave con `httpStatusCode` opcional
  (`httpConnectionFailed`, `responseStreamConnectionFailed`, `responseStreamDisconnected`, `responseTooManyFailedAttempts`). La notificación
  `error` trae `{error, threadId, turnId, willRetry}`.
- `conector/conector_gsp/mcp/motor_autocad.py` → `Motor._lanzar` manda stderr a `DEVNULL` y no informa el código de salida;
  `Motor.ejecutar` devuelve "El motor superó el tiempo de espera." sin etapa ni duración.
- `conector/conector_gsp/codex_app_server.py` → si el proceso muere, "El app-server cerró la conexión.", sin código de salida.
- Registro local: `conector/conector_gsp/registro.py`. Su regla es no guardar tokens ni tramas: se mantiene.
- Panel: `#sesion-error` ya muestra `sesion.error`, y los avances ya salen en la lista de eventos. No hace falta tocar la pantalla.

## Alcance
- Tocar: `conector/conector_gsp/sesion.py`, `conector/conector_gsp/codex_app_server.py`, `conector/conector_gsp/mcp/motor_autocad.py`,
  un módulo nuevo `conector/conector_gsp/fallos.py` si ordena (traducción y limpieza), `conector/README.md`,
  `tests/test_conector_sesion.py`, `tests/test_motor_autocad_mcp.py`.
- No tocar: `app/` (ni protocolo ni panel), migraciones, `seguridad.py`, `aprobaciones.py`, el kit, `D:/APLICACIONES/AUTOCAD-PYTHON`.

## Diseño pedido
- **Falla de Codex:** traducir `codexErrorInfo` a una frase corta en español, con el código HTTP si viene. Un valor desconocido o ausente da
  "Codex cerró el turno sin informar el motivo.". Guardar también el último `error` del turno con `willRetry`, por si `turn.error` llega vacío.
- **Falla del app-server:** si el proceso se cierra, el mensaje lo dice e incluye el código de salida cuando se conoce.
- **Falla del motor:** distinguir tres casos: terminó mal (con código de salida), superó el tope (con los segundos del tope) y no pudo
  iniciarse. El mensaje va al agente, como hoy, y también al avance, para que el panel lo muestre aunque el agente cierre el turno bien.
- **Etapa y duración:** todo `sesion_fin` fallido termina con "Última etapa: …" (el último avance, si hubo) y "Duró M min S s".
- **Stderr del motor:** va a `motor-stderr.log` en la carpeta de la sesión. Tope de 64 KB, conservando el final. No seguir enlaces simbólicos,
  igual que `registrar_avance`. No se sube al gestor.
- **Registro local:** una línea por fallo con sesión, tipo (`motor`, `tope`, `codex`, `app-server`), etapa, duración y código.
- **Sin datos sensibles:** al panel nunca va el `message` crudo de Codex. Al registro local va recortado a 500 caracteres y sin
  credenciales: cabeceras `Bearer`, claves `sk-…`, JWT y parámetros de URL. Ante la duda, se tapa.

## Criterios de aceptación
- [x] CA1 App-server falso que cierra con `status: failed` y `responseStreamDisconnected` + HTTP 503: `sesion_fin.error` nombra el corte de
  conexión, el 503, la última etapa y la duración. Con un `codexErrorInfo` desconocido no se rompe y usa la frase genérica.
- [x] CA2 App-server falso que muere en medio del turno: la sesión queda `fallida`, con un mensaje distinto al de CA1 y el código de salida.
- [x] CA3 Motor falso que escribe en stderr y sale con código 3: el resultado y el avance nombran el código; el texto queda en
  `motor-stderr.log`. Con más de 64 KB en stderr, el proceso no se traba y se conserva el final.
- [x] CA4 Motor falso que no termina: el mensaje dice el tope y la última etapa, y el proceso queda cerrado (como hoy).
- [x] CA5 Con un `Bearer`, una clave `sk-`, un JWT y una URL con `?token=` falsos en el `message`, ninguno aparece en las tramas enviadas al
  gestor ni en el registro local.
- [x] CA6 Las sesiones `terminada` e `interrumpida` informan lo mismo que antes.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Reintentar o retomar turnos fallidos, cambios de pantalla, subir registros al gestor, encontrar la causa del corte de la sesión #7.

## Bitácora del ejecutor
- CA1, CA2, CA5 y CA6. App-server falso por stdio y gestor WebSocket local. Corte HTTP 503, error desconocido, último error del turno con willRetry, salida 2 y pedido pendiente con salida 1. Se probaron credenciales ficticias, cabecera completa, duración, límite de 2.000 y cierres normales e interrumpidos.
- CA3 y CA4. Motor falso con salida 3, ejecutable ausente, 1 MiB de stderr, tope de 1 s y cierre del proceso. Ensayo adicional con tope de 2 s y más de 1 MiB simultáneos. Quedaron los 65.536 bytes finales. Windows denegó crear un enlace real (1314), se simuló is_symlink.
- Los mensajes del motor en el avance local identifican el tipo y el código. Se registra el fallo aun si el turno termina bien. Se verificó la exclusión de motor-stderr.log al subir. Sin AutoCAD real ni diagnóstico retrospectivo de la sesión 7.
- Diez pruebas fallaron antes del cambio. Pasaron 46 específicas y 413 de la suite local, incluidas las de permisos. Cuatro omitidas por Docker o Linux. Fast sin salida.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-27). Bloqueantes: ninguno. Corrí `test_conector_sesion.py` y `test_motor_autocad_mcp.py` en Windows (el CI usa Linux): pasaron.
No bloquea: `limpiar` no tapa formatos que la tarea no nombraba (`"token": "…"`, `access_token=…`, `OPENAI_API_KEY=…`, `Cookie:`); solo afecta al registro local.
El panel muestra un texto general cuando el motor falla por un error propio; el motivo exacto lo recibe el agente. Sin prueba con AutoCAD real. Merge: #147.
