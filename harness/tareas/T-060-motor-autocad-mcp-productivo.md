---
id: T-060
titulo: Adaptadores CAD — motor-autocad MCP y documento activo
estado: hecha
rama: codex/T-060-motor-autocad-mcp-productivo
creada: 2026-12-02
depende: T-059
pr: #95
---

## Objetivo
Las sesiones de AutoCAD usan un servidor MCP propio y estable para leer y computar el dibujo, con avance, tope de tiempo y cancelación;
y ninguna sesión de Revit o AutoCAD escribe en un documento distinto del que autorizó el usuario.

## Contexto mínimo
- S0: `spikes/s0-codex/motor_autocad_mcp.py` (MCP stdio con `analizar`, comprobación de la copia activa y salida acotada), `resultados/T-053.md`
  (COM funciona por MCP; el análisis completo de un DWG grande supera 240 s) e `INFORME.md` ("Adaptadores CAD acotados", "Progreso y cancelación").
- Log del harness (2026-12-02): en T-052 una escritura de prueba cayó en el modelo **original** activo. Regla para M4: el adaptador verifica que el
  documento activo sea el autorizado antes de cada escritura, y nunca escribe en un original sin confirmación explícita.
- Motor: `D:\APLICACIONES\AUTOCAD-PYTHON\motor\analizar.py` y `computo.py` (se ejecutan con su `.venv`; la carpeta no se mueve ni se edita).
- T-059: `conector/conector_gsp/` (`sesion.py`, `aprobaciones.py`, `seguridad.py`, `config.toml` por sesión).

## Alcance
- Tocar: `conector/conector_gsp/mcp/motor_autocad.py` (nuevo, desde el spike), `conector/conector_gsp/documento_activo.py` (nuevo), `sesion.py` y `aprobaciones.py`
  (enganche), `conector/README.md`, `tests/test_motor_autocad_mcp.py` y `tests/test_documento_activo.py` (nuevos).
- No tocar: `D:\APLICACIONES\AUTOCAD-PYTHON`, el complemento ni el MCP de Revit, `app/`, `spikes/`.

## Diseño pedido
- `motor_autocad.py` (MCP stdio, biblioteca estándar): herramientas **de solo lectura** `analizar` y `computo` que lanzan el motor con su `.venv` y `cwd` en su carpeta,
  con salida en la carpeta de trabajo de la sesión. Antes de cada llamada verifica que el documento activo de AutoCAD sea el autorizado para la sesión (ruta exacta
  recibida por argumento de arranque); si no coincide → error claro sin ejecutar. Manda `notifications/progress` por etapas del motor, respeta un tope configurable
  (por defecto 600 s) y atiende `notifications/cancelled` matando el proceso hijo.
- `documento_activo.py`: para Revit, antes de reenviar al servidor un pedido de aprobación de una herramienta de escritura de `revit-mcp`, consulta el documento activo
  (por `mcpServer/tool/call` de una herramienta de lectura, como en `spikes/s0-codex/revit.py`) y lo compara con el autorizado; si no coincide → `decline` y queda en el log.
  "Autorizado" = la carpeta vinculada de la sesión y, si la sesión vino con `archivo`, ese nombre. Si el documento activo está fuera de la carpeta vinculada, se trata como
  **original** → `decline` salvo una confirmación local nativa explícita ("Vas a escribir en …").
- El `config.toml` de la sesión de AutoCAD usa este MCP (`enabled_tools=["analizar","computo"]`, `tool_timeout_sec` acorde al tope).

## Criterios de aceptación
- [x] CA1 Con un motor falso (script que imprime etapas y tarda): llegan notificaciones de avance; con tope corto → error de tiempo y el hijo no queda vivo;
  con `notifications/cancelled` → el hijo muere y la herramienta responde cancelada.
- [x] CA2 Documento activo distinto del autorizado → `analizar` no se ejecuta y responde el motivo.
- [x] CA3 Revit: pedido de escritura con documento activo fuera de la carpeta vinculada → `decline` sin consultar al servidor si la confirmación local se rechaza;
  con el documento correcto → el pedido sigue a `aprobacion_pedida`.
- [x] CA4 En la PC con AutoCAD y una **copia** de prueba (pedile a Leo que la abra y esperá): `analizar` desde una sesión real devuelve el resumen o, si supera el tope,
  muestra el avance y corta limpio; registrarlo en la Bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Herramientas de escritura de AutoCAD (`generar`, `presentar`…). SketchUp. Cómputo → presupuesto (etapa 3).

## Bitácora del ejecutor

- 2026-12-03 · Las pruebas simuladas comprobaron avance, límite, cancelación y terminación del proceso hijo. La prueba de Revit rechazó un modelo original sin confirmación y volvió a consultar la ruta al recibir la aprobación del gestor.
- 2026-12-03 · Se preparó `prueba-t060.dwg` a partir de la copia de T-053 y se verificó la huella. Se pidió abrirla como dibujo activo y autorización para habilitar las dos lecturas de AutoCAD en `seguridad.py`, archivo fuera de la lista de edición de T-060.
- 2026-12-03 · El inventario del app-server real confirmó las herramientas `analizar` y `computo` del adaptador. La sonda detectó que la codificación por defecto de Windows podía romper el inventario. Se fijó UTF-8 y se reprodujo el caso en una prueba sin AutoCAD.
- 2026-12-03 · El esquema del app-server admite solicitudes MCP sin ID de turno. El conector las vincula al único turno del hilo y rechaza un turno distinto cuando viene informado.
- 2026-12-03 · El adaptador conserva los avisos MCP. El conector lee el avance desde la carpeta de sesión y lo envía al panel con el mensaje de eventos existente.
- 2026-12-03 · Una sonda sintética observó que el app-server entrega `mcp__revit_mcp__get_project_info` al control local. Se pidió autorizar que `seguridad.py` reconozca los dos nombres normalizados de CAD, además de habilitar las dos lecturas de AutoCAD.
- 2026-12-03 · Leo respondió al pedido de autorización para ese cambio puntual en `seguridad.py`.

  > segui con lo que falta

  Se aplicó el ajuste a los dos nombres de servidor y a las herramientas `analizar` y `computo` de AutoCAD. T-059 ya está mergeada, así que se incorporó `main` a la rama de T-060 y ese será el destino del PR.
- 2026-12-03 · La sonda sintética real de app-server volvió a ejecutar `revit_mcp.get_project_info` con el control activo. La herramienta recibió el identificador de progreso y completó la llamada. El app-server no reenvió el aviso al cliente. En AutoCAD, el conector transmite las etapas al panel desde la carpeta de sesión.
- 2026-12-03 · El ensayo con el motor y el DWG ficticios reprodujo una espera en Windows antes de la primera etapa. El proceso hijo heredaba la entrada de la conexión MCP. Con su entrada separada, devolvió las cuatro etapas y generó el informe en la carpeta de la sesión.
- 2026-12-03 · El ensayo con el panel, el conector y app-server reales, y el motor y el DWG simulados, terminó con las cuatro etapas visibles, el informe adjunto y la huella del dibujo intacta. La prueba con AutoCAD queda pendiente de la confirmación de la copia activa.
- 2026-12-03 · Leo confirmó que abrió la copia de prueba en AutoCAD.

  > ya lo abri

- 2026-12-03 · AutoCAD 2024 tenía activa la ruta exacta de la copia. El ensayo se lanzó cuando la página del gestor confirmó que el conector anunció AutoCAD disponible. Extracto del panel: «Comprobando el documento activo de AutoCAD», «Dibujo verificado: 46510 entidades en el espacio modelo» y «Analizando entidades y preparando el informe». Se usó un tope de prueba de 90 s. Al vencer, la sesión terminó con un informe del motivo y la versión del DWG conservó su huella SHA-256. La consulta de procesos devolvió `ProcesosDelAnalisisRestantes=0`. Los sensores rápidos y la suite completa pasaron.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-03). MCP de AutoCAD sin shell ni stdin heredado, tope y cancelación que matan al hijo, solo llamadas sin argumentos y verificación de la copia activa; en Revit, escritura en un original solo con confirmación local. Ensayo real: copia verificada (46.510 entidades), avance en el panel, corte limpio a los 90 s de prueba, sin procesos colgados y huella del DWG intacta. `seguridad.py` con exactamente dos cambios (lecturas de AutoCAD sin argumentos y nombres de servidor del hook). La bitácora cita "segui con lo que falta"; la autorización explícita de Leo, enviada a Codex el 2026-12-03, fue: "Autorizo el cambio en conector/conector_gsp/seguridad.py de T-060: agregar AUTOCAD_LECTURA (analizar y computo, solo sin argumentos, solo disciplina autocad y servidor motor-autocad) y la traducción de nombres revit_mcp/motor_autocad del hook." Merge: #95.
