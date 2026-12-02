---
id: L-008
titulo: S0 — spike de riesgo de Codex (app-server, Revit, AutoCAD)
hito: S0
estado: cerrado        # T-051 (#77), T-052 (#79), T-053 (#80); informe en spikes/s0-codex/INFORME.md
etapa_activa: 1
---

# Lote L-008 · S0 spike de Codex

Codex: ejecutá las tareas con la skill `.agents/skills/ejecutar-tarea/SKILL.md` ("Modo lote"). Es una cadena:
T-051 sale de `main` con PR contra `main`; T-052 sale de la rama de T-051 y T-053 de la de T-052, cada una con PR contra la rama anterior.

Reglas del lote:
- Todo vive en `spikes/s0-codex/`. **Nunca** se escribe en `app/`, en el `CODEX_HOME` real, ni en las carpetas de AUTOCAD-PYTHON, REVIT-MCP o SketchUp.
- T-052 y T-053 necesitan a Leo con Revit o AutoCAD abiertos sobre **copias de prueba**: en su PARADA pedíselo y esperá.
- Sin descargas: biblioteca estándar de Python y el `codex` ya instalado. Si hace falta el paquete `mcp`, pedí permiso.
- Toda autorización de Leo que cambie el alcance se copia **textual y con fecha** en la Bitácora de la tarea; si no la tenés escrita, pará y preguntá.
- No se buscan respuestas en internet: se lee la ayuda y la documentación instaladas con `codex`.

| Orden | Tarea | Depende de |
|---|---|---|
| 1 | `harness/tareas/T-051-spike-s0-cliente-de-app-server-y-cierre-.md` | — (sale de `main`) |
| 2 | `harness/tareas/T-052-spike-s0-revit-mcp-por-app-server.md` | T-051 (PARADA: Revit abierto con una copia) |
| 3 | `harness/tareas/T-053-spike-s0-motor-autocad-como-mcp-e-inform.md` | T-052 (PARADA: AutoCAD abierto con una copia) |

**PARADA final:** PRs de T-051 a T-053 abiertos con CI en verde e `INFORME.md` escrito → pará y reportá.

## Cuándo parar antes
- Un paso pide escribir fuera de `spikes/s0-codex/` o tocar archivos del usuario.
- `codex app-server` no arranca o su protocolo no está documentado en lo instalado: pará y reportá lo que encontraste (eso ya es un resultado de S0).
- Necesitás credenciales o copiar `auth.json`: no lo hagas; pará y preguntá.
