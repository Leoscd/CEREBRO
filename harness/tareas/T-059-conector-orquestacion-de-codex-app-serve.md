---
id: T-059
titulo: Conector — orquestación de Codex app-server
estado: hecha
rama: codex/T-059-conector-orquestacion-de-codex-app-serve
creada: 2026-12-02
depende: T-061
pr: #93
---

## Objetivo
Cuando el gestor manda `sesion_iniciar`, el conector abre una sesión de Codex app-server en la carpeta del proyecto en la PC, pasa al
panel lo que va haciendo, reenvía cada pedido de aprobación y aplica la decisión, deja que la lista local de permitidas tenga la última
palabra, y al terminar sube los archivos de salida y cierra con el informe.

## Contexto mínimo
- S0: `spikes/s0-codex/cliente.py` (cliente JSON-RPC de `codex app-server` probado), `spikes/s0-codex/INFORME.md` (config por sesión, mapa de aprobaciones:
  `item/fileChange/requestApproval` y `item/commandExecution/requestApproval` → `result.decision`; `mcpServer/elicitation/request` con
  `_meta.codex_approval_kind=mcp_tool_call` → `result.action`, y `content={}` al aceptar el formulario vacío), `informe.schema.json`.
- Servidor: protocolo `app/conector_protocolo.py` (`SesionIniciar`, `Evento`, `AprobacionPedida` con `resumen` {herramienta, objetivo, ruta, comando, argumentos},
  `AprobacionRespuesta`, `SesionInterrumpir`, `SesionFin`); subida `POST /conector/sesiones/{id}/archivos` (multipart: `archivo`, `ruta`, `archivo_id` opcional);
  esquema del cierre `app/sesiones/esquema_informe.json`.
- Plan → "Conector Local" → "Orquestación" (pasos 1 a 6) y "Seguridad" (permitidas locales, `send_code_to_revit` deshabilitada, hook que deniega lo no permitido,
  confirmación local nativa para borrados `delete_*` y `purge_unused`, solo carpetas vinculadas, log y pausa).
- T-058: `canal.py` (despachador inyectable), `config.py`. T-061: `kit_sync.py` y el kit instalado.

## Alcance
- Tocar: `conector/conector_gsp/` (`codex_app_server.py`, `sesion.py`, `aprobaciones.py`, `seguridad.py`, `archivos.py`, `carpetas.py` nuevos; `canal.py`,
  `config.py`, `bandeja.py` para engancharlos y para vincular carpetas), `conector/README.md`, `tests/test_conector_sesion.py` (nuevo).
- No tocar: `app/` (si el protocolo no alcanza, **pará y reportá** antes de cambiarlo), `spikes/`, el `CODEX_HOME` real del usuario.

## Diseño pedido
- Carpetas vinculadas: config local `codigo de proyecto → carpeta` (se elige desde la bandeja). Sin carpeta vinculada → `sesion_fin` `fallida` con el motivo.
- `CODEX_HOME` del conector en `%APPDATA%\GSP-Conector\codex-home` (login una vez con `python -m conector_gsp login`, que corre `codex login` con ese `CODEX_HOME`;
  nunca se copia `auth.json`). Carpeta de trabajo por sesión dentro de la carpeta vinculada (`.gsp-sesiones/<id>/`) para temporales.
- Por sesión: escribe `config.toml` según el modelo del informe de S0 (sandbox `workspace-write`, `approval_policy="on-request"`, `web_search="disabled"`,
  `mcp_servers` según la disciplina con `disabled_tools=["send_code_to_revit"]`), copia el `AGENTS.md` global y el de la disciplina del kit y las skills.
  `thread/start` en la carpeta vinculada; `turn/start` con el pedido, los datos del proyecto que vinieron en `sesion_iniciar` y el `outputSchema`.
- Eventos: ítems y deltas → `evento` (recortados al tope del protocolo); manda `thread_id`/`turn_id`.
- Aprobaciones: cada pedido de app-server se evalúa primero con la lista local de permitidas (`seguridad.py`): si no está permitido → `decline` sin consultar al
  servidor y queda en el log; si está permitido → `aprobacion_pedida` con el `pedido_id` original y espera `aprobacion_respuesta`. Para herramientas de borrado,
  aunque el servidor diga `accept`, se pide además una **confirmación local nativa** (`ctypes` + `MessageBoxW`; inyectable en las pruebas). Escrituras de archivo
  fuera de la carpeta vinculada → `decline` siempre.
- `sesion_interrumpir` → `turn/interrupt` y `sesion_fin` `interrumpida`.
- Cierre: valida el informe contra el esquema; sube con `POST /conector/sesiones/{id}/archivos` solo los `archivos_salida` que existan **dentro** de la carpeta
  vinculada (resolviendo rutas y enlaces); manda `sesion_fin` con el informe y los tokens. Si app-server muere → `fallida` con el motivo.
- Pausado (T-058) → no acepta sesiones nuevas.

## Criterios de aceptación
- [x] CA1 Con un app-server falso (script Python que habla el JSON-RPC del spike) y el WebSocket falso de T-058: `sesion_iniciar` → eventos → `aprobacion_pedida`
  con el mismo `pedido_id`; `accept` del servidor → app-server recibe la respuesta correcta para cada uno de los tres tipos de pedido.
- [x] CA2 Herramienta fuera de la lista local → `decline` sin mensaje al servidor; borrado aceptado por el servidor pero rechazado en la confirmación local → `decline`.
- [x] CA3 Un `archivos_salida` fuera de la carpeta vinculada (o un enlace que apunta afuera) no se sube y se informa; los de adentro se suben con su `ruta`.
- [x] CA4 Interrumpir y la caída de app-server terminan con `sesion_fin` `interrumpida` / `fallida`.
- [x] CA5 En la PC, contra el servidor de desarrollo y con el Codex real: una sesión `general` que crea un archivo de texto en una carpeta de prueba vinculada,
  con la aprobación hecha desde el panel, termina con la versión subida y el informe en la Bitácora (registrarlo en la Bitácora con capturas o extractos del log).
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- `motor-autocad` productivo y la verificación del documento activo (T-060). Cómputo → presupuesto y piloto con Revit (etapa 3).

## Bitácora del ejecutor

- 2026-12-03 · La consulta inicial de ayuda de la CLI intentó usar temporales del perfil real. El entorno bloqueó la creación y la limpieza. La generación del esquema de app-server se ejecutó después con un perfil aislado, sin usar credenciales.
- 2026-12-03 · Windows, Codex CLI 0.156.1 y gestor demo local. El perfil aislado tenía `PreToolUse` habilitado y confiable. La prueba usó la misma solicitud de aprobación que dispara el panel para autorizar únicamente `verificacion-t059.txt`. Extracto de verificación: `aprobacion=true`, `estado=terminada`, `archivo_local=true`, `version_subida=true`, `informe_en_bitacora=true`. Se comprobó el contenido descargado de la versión y que el enlace de Bitácora devolviera el PDF del turno.
- 2026-12-03 · La prueba real confirmó que `PreToolUse` recibe el comando sin los parámetros de aprobación y que el RPC de Windows presenta el comando envuelto en PowerShell. Se valida la instrucción literal y se responde con la aprobación de una ejecución. Revit conserva solo las herramientas de lectura habilitadas hasta que T-060 incorpore el control del documento activo.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-03). Política local muy estricta con hook PreToolUse en el CODEX_HOME aislado (parches solo dentro de la carpeta y nunca sobre CAD, comandos acotados, Revit solo lectura hasta T-060); borrados con confirmación nativa y "No" por defecto; salidas solo dentro de la carpeta; prueba real terminada con versión e informe en Bitácora. Calidad: la lista de comandos permitidos es tan estrecha que va a haber que ampliarla con casos reales en el piloto. Merge: #93.
