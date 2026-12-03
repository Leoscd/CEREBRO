---
id: T-056
titulo: Sesiones de trabajo en el panel
estado: hecha
rama: codex/T-056-sesiones-de-trabajo-en-el-panel
creada: 2026-12-02
depende: T-055
pr: #87
---

## Objetivo
Desde un proyecto (o la ficha de un archivo), un miembro del equipo lanza una sesión de trabajo en **su** PC conectada: elige
disciplina y escribe el pedido. En el panel ve en vivo lo que hace Codex, aprueba o rechaza cada pedido de aprobación y puede
interrumpir la sesión.

## Contexto mínimo
- Plan → "Dos formas de ejecutar agentes" (columna "Sesión de trabajo"), "Conector Local" → "Orquestación" y "Seguridad"
  ("las sesiones solo se mandan a dispositivos del mismo usuario"), modelo de datos (`sesiones_trabajo`, `sesion_eventos`), permisos (`puede_lanzar_sesion`).
- S0: `spikes/s0-codex/INFORME.md` → "Aprobaciones en el panel web" (tipos `item/fileChange/requestApproval`, `item/commandExecution/requestApproval`,
  `mcpServer/elicitation/request`; respuesta al mismo ID; pedidos desconocidos bloqueados).
- T-055: `conector_hub`, `conector_protocolo`, `manejadores`. Tarjetas de aprobación existentes como referencia visual: `app/static/agente.js`.
- Ficha del archivo con panel lateral: `app/templates/archivo.html`.

## Alcance
- Tocar: `app/db/migraciones/0022_sesiones_trabajo.sql` (nueva), `app/permisos.py` (solo agregar `puede_lanzar_sesion`), `app/services/sesiones.py` (nuevo),
  `app/routers/sesiones.py` (nuevo), `app/conector_hub.py` y `app/routers/conector.py` (manejadores de `evento`, `aprobacion_pedida`, `sesion_fin` para el estado),
  `app/main.py`, `app/templates/sesiones/` (nuevas), `app/templates/proyecto.html` y `app/templates/archivo.html` (botón "Sesión de trabajo"),
  `app/static/sesion.js` (nuevo), `tests/test_sesiones.py` (nuevo, con el conector falso de T-055).
- No tocar: `app/agentes/**`, migraciones existentes.

## Diseño pedido
- `sesiones_trabajo`: empresa, proyecto, archivo (opcional), usuario, dispositivo, disciplina (`revit`|`autocad`|`sketchup`|`general`), pedido,
  estado (`pendiente`|`en_curso`|`esperando_aprobacion`|`terminada`|`fallida`|`interrumpida`), `thread_id`, tokens, `informe` jsonb, fechas.
  `sesion_eventos`: sesión, orden, tipo, datos jsonb (recortados a un tope), fecha. `sesion_aprobaciones`: sesión, `pedido_id` de app-server, tipo,
  resumen visible (herramienta, ruta o comando, argumentos), estado (`pendiente`|`aprobada`|`rechazada`), quién y cuándo decidió.
- `puede_lanzar_sesion(user, proyecto)`: miembro con escritura o admin; cliente nunca.
- Lanzar (POST con CSRF): solo a un dispositivo **del mismo usuario** que esté conectado y tenga la capacidad de la disciplina; manda `sesion_iniciar`
  con `{sesion_id, disciplina, pedido, proyecto: {codigo, nombre}, archivo: {id, nombre} | null}` (nada de rutas locales: las resuelve la PC). Sin dispositivo → 409 claro.
- Manejadores: `evento` → `sesion_eventos` (solo de una sesión de ese dispositivo); `aprobacion_pedida` → fila pendiente + notificación (T-050) al usuario;
  tipo desconocido → se guarda como rechazada y se responde `decline` automáticamente.
- Panel `/proyecto/{codigo}/sesiones/{id}`: eventos en vivo (polling cada 2 s o SSE, elegí uno simple), tarjetas Aprobar/Rechazar (POST con CSRF → `aprobacion_respuesta`
  por el hub con el mismo `pedido_id`; una sola decisión por pedido), botón Interrumpir (`sesion_interrumpir`). Si el dispositivo se desconectó, el panel lo dice.
- Todo filtrado por empresa y proyecto; un dispositivo solo puede escribir eventos de **sus** sesiones. Auditoría: `sesion.lanzada`, `sesion.aprobacion`, `sesion.interrumpida`.

## Criterios de aceptación
- [ ] CA1 Con el conector falso: lanzar → llega `sesion_iniciar`; el falso manda eventos y un `aprobacion_pedida` → aparece la tarjeta; aprobar → el falso recibe
  `aprobacion_respuesta` con el mismo `pedido_id` y `accept`; una segunda decisión sobre el mismo pedido → 409.
- [ ] CA2 Lanzar a un dispositivo de otro usuario (aunque sea de la misma empresa) o desconectado → 409/404 y no se manda nada.
- [ ] CA3 Un dispositivo que manda eventos para una sesión que no es suya → se ignoran (y quedan logueados).
- [ ] CA4 Un tipo de aprobación desconocido → `decline` automático y queda registrado.
- [ ] CA5 Aislamiento: cliente → 404; otra empresa → 404 en el panel y en las acciones.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- El cierre con informe y archivos (T-057). La app de la PC (etapa 2). Lanzar sesiones desde un agente web (`lanzar_sesion_trabajo`, después).

## Bitácora del ejecutor

- 2026-12-02 · La migración 0022 liga sesión, archivo, proyecto y dispositivo con claves de empresa. La ficha y las acciones se limitan al dueño del dispositivo con escritura vigente en el proyecto.
- El panel consulta cada dos segundos. Una sesión solo se abre en una PC propia con capacidad para la disciplina. Se muestran herramienta, destino y argumentos para solicitudes MCP de ejecución. Las formas desconocidas se rechazan automáticamente.
- El ID de app-server se conserva como número o texto. La decisión se registra una sola vez. Si se pierde la conexión antes de entregarla, el panel avisa y el registro de la decisión se conserva.
- La prueba abarca el inicio, los eventos, dos tipos de aprobación, la interrupción, intentos de dispositivos ajenos y el aislamiento web. El informe y los archivos corresponden a T-057.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-03). Sesión solo a una PC propia, conectada y capaz; el dispositivo solo escribe en sus sesiones (bloqueo de fila); aprobaciones por ID con una sola decisión y los tres tipos de S0, desconocidas → decline automático; panel con textContent; notificación al pedir aprobación. Merge: #87.
