---
id: T-055
titulo: Canal WebSocket del conector
estado: hecha
rama: codex/T-055-canal-websocket-del-conector
creada: 2026-12-02
depende: T-054
pr: #84
---

## Objetivo
Una PC vinculada mantiene un WebSocket saliente con el servidor (`/conector/ws`). El servidor sabe qué dispositivos de cada
usuario están conectados, con qué capacidades, y les puede mandar mensajes; si el dispositivo se revoca, la conexión se corta.

## Contexto mínimo
- Plan → "Conector Local (Windows)" → "Canal" (mensajes `hola`, `sesion_iniciar`, `evento`, `aprobacion_pedida`/`aprobacion_respuesta`, `sesion_fin`).
- T-054: `dispositivos`, `dispositivo_actual`, `app/routers/conector.py`.
- La app corre con **un solo worker** de uvicorn (`Dockerfile`, `--workers 1`): el registro de conexiones puede vivir en memoria (`app/conector_hub.py`).
  Dejalo explícito en un comentario y en la Bitácora (si algún día hay más workers, hace falta Postgres LISTEN/NOTIFY o similar).
- `uvicorn[standard]` ya trae `websockets`. Caddy hace de proxy de WebSocket sin configuración extra.

## Alcance
- Tocar: `app/conector_hub.py` (nuevo), `app/conector_protocolo.py` (nuevo: modelos pydantic de los mensajes), `app/routers/conector.py`,
  `tests/test_conector_canal.py` (nuevo, con un **conector falso** sobre el `TestClient` de Starlette).
- No tocar: `app/permisos.py`, migraciones, `Caddyfile`.

## Diseño pedido
- `GET /conector/ws` (WebSocket): autentica con `Authorization: Bearer` (o el primer mensaje `{"tipo":"autenticar","token":...}` si el header no llega; elegí uno y documentalo).
  Token inválido o revocado → cierre con código 4401.
- Protocolo versionado (`"v": 1`) con modelos pydantic y `extra="forbid"`. Mensajes PC→servidor: `hola` (capacidades: `revit`, `autocad`, `sketchup`
  con versión y documento activo; `version_kit`; `version_codex`), `evento`, `aprobacion_pedida`, `sesion_fin`, `pong`. Servidor→PC: `sesion_iniciar`,
  `aprobacion_respuesta`, `sesion_interrumpir`, `ping`. Mensaje inválido → se registra y se ignora (no se cae la conexión); más de 20 inválidos por minuto → cierre 4400.
  Tamaño máximo por mensaje (por ejemplo 256 KB).
- `conector_hub`: `registrar`, `quitar`, `conectados(empresa_id, usuario_id)` (con capacidades del último `hola`) y `enviar(dispositivo_id, mensaje)`.
  Una segunda conexión del mismo dispositivo reemplaza a la anterior. `hola` actualiza `dispositivos.capacidades`.
- Revocar un dispositivo (T-054) cierra su WebSocket si está conectado.
- Los `evento`, `aprobacion_pedida` y `sesion_fin` se reciben y validan acá, pero **se procesan en T-056/T-057**: dejá un punto de enganche
  (`manejadores` por tipo) con una implementación que solo loguea.

## Criterios de aceptación
- [ ] CA1 El conector falso se conecta, manda `hola` y aparece en `conectados()` con sus capacidades; al desconectarse, desaparece.
- [ ] CA2 Token inválido o revocado → cierre 4401; revocar con la conexión abierta → se cierra.
- [ ] CA3 Mensajes inválidos no cortan la conexión; ráfaga de inválidos → 4400; mensaje demasiado grande → cierre.
- [ ] CA4 `conectados()` de un usuario nunca devuelve dispositivos de otro usuario ni de otra empresa.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Lanzar sesiones (T-056). Subir archivos (T-057). La app de la PC (etapa 2).

## Bitácora del ejecutor

- 2026-12-02 · La PC manda `Authorization: Bearer` en el handshake. El canal v1 valida los mensajes y conserva el tipo del ID JSON-RPC. El receptor limita cada mensaje a 256 KiB y corta con 4400 tras más de 20 inválidos en un minuto.
- Registro en memoria con el único worker de uvicorn. Para varios workers hace falta coordinar conexiones y revocaciones con Postgres LISTEN/NOTIFY o equivalente.
- El segundo socket del mismo dispositivo reemplaza al anterior. La revocación corta el socket. El conector falso prueba el flujo sin abrir herramientas de escritorio.
- El punto de enganche recibe los mensajes de sesión. Persistencia y aprobaciones entran en T-056.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-02). Bearer en el handshake; protocolo v1 estricto (extra=forbid, sin NUL ni no finitos); 256 KiB por mensaje y 4400 tras ráfaga de inválidos; reemplazo de conexión por dispositivo y corte al revocar; registro en memoria documentado para un solo worker. CI no se disparó solo: se cerró y reabrió el PR. Merge: #84.
