---
id: L-009
titulo: M4 — Conector y sesiones de trabajo
hito: M4
estado: abierto
etapa_activa: 1        # etapa 1 (T-054 a T-057, PRs #83, #84, #87, #88) mergeada el 2026-12-03; la etapa 2 se habilita cuando el auditor escriba T-058 a T-061
---

# Lote L-009 · M4 conector y sesiones de trabajo

Base: la decisión de S0 en `spikes/s0-codex/INFORME.md` — Codex app-server con sandbox `workspace-write`, herramientas CAD como MCP acotadas
en el escritorio, aprobaciones por ID que pasan al panel web. El plan B (Agents SDK + `MCPServerStdio`) queda de reserva.

Codex: ejecutá las tareas de la etapa activa con la skill `.agents/skills/ejecutar-tarea/SKILL.md` ("Modo lote").

Reglas del lote:
- Cada etapa es una cadena: la primera tarea sale de `main`; cada una de las siguientes sale de la rama de la anterior, con PR contra esa rama.
- Migraciones en orden: `0021` (T-054), `0022` (T-056), `0023` (T-057, solo si hace falta).
- `empresa_id` y `usuario_id` salen **siempre** de la sesión web o del dispositivo en la base, nunca del mensaje. Una sesión solo va a dispositivos **del mismo usuario**.
- Las rutas del conector sin sesión web (`vincular`, `subir_archivo_sesion`) ya tienen su excepción en `post_sin_csrf.txt`; no agregues otras.
- Toda autorización de Leo que cambie el alcance se copia **textual y con fecha** en la Bitácora; si no la tenés escrita, pará y preguntá.
- Sin descargas nuevas en la etapa 1 (`uvicorn[standard]` ya trae WebSocket).

## Etapa 1 — servidor, con conector falso (solo si `etapa_activa: 1`)
| Orden | Tarea | Depende de |
|---|---|---|
| 1 | `harness/tareas/T-054-dispositivos-y-vinculacion-del-conector.md` | — (sale de `main`) |
| 2 | `harness/tareas/T-055-canal-websocket-del-conector.md` | T-054 |
| 3 | `harness/tareas/T-056-sesiones-de-trabajo-en-el-panel.md` | T-055 |
| 4 | `harness/tareas/T-057-cierre-de-sesion-con-informe-y-versiones.md` | T-056 |

**PARADA 1:** PRs de T-054 a T-057 abiertos con CI en verde → pará y reportá.

## Etapa 2 — el conector en la PC (se detalla cuando la etapa 1 esté en `main`)
Tareas reservadas (borrador; el auditor las escribe con el protocolo ya fijado por T-055): T-058 conector núcleo, T-059 orquestación de app-server, T-060 motor-autocad MCP, T-061 kit de agentes.
- Conector núcleo: vinculación con código, token en el Credential Manager (`keyring`), WebSocket saliente con reconexión, `hola` con capacidades, bandeja (`pystray`), log local y pausa.
- Orquestación de Codex app-server (desde `spikes/s0-codex/cliente.py`): `CODEX_HOME` y `config.toml` por sesión, carpetas vinculadas, aprobaciones por ID ida y vuelta,
  interrupción, cierre con `outputSchema` y subida de archivos; lista local de permitidas y confirmación local nativa para borrados.
- `motor-autocad` MCP productivo (desde `spikes/s0-codex/motor_autocad_mcp.py`): `analizar` y `computo` con progreso, tope y cancelación, y verificación del documento activo.
- Kit de agentes: `AGENTS.md` global y por disciplina, skills migradas (5 `revit-*`, 3 de AutoCAD, documentación) y sincronización del kit con versión.

## Etapa 3 — integración y piloto (se detalla después de la etapa 2)
Tareas reservadas (borrador): T-062 cómputo → ítems de presupuesto, T-063 piloto.
- Cómputo de Revit o AutoCAD → ítems de presupuesto propuestos por el agente de Presupuestos (con aprobación).
- Piloto con Leo en su PC: "armá la lámina de plantas" con la skill de Revit sobre una copia → PDF y PNG como versión, informe en la bitácora, lección propuesta;
  una escritura MCP aprobada de punta a punta; `send_code_to_revit` no disponible; un borrado pide confirmación local.

## Cuándo parar antes
- CI rojo que no lográs arreglar en 3 intentos.
- Una tarea pide tocar algo de su "No tocar" o un archivo protegido.
- El diseño del protocolo choca con algo del informe de S0: pará y explicá antes de elegir.
- El auditor dejó **CAMBIOS** en un PR: resolvelos primero y traé el arreglo a las ramas siguientes con `git merge`.
