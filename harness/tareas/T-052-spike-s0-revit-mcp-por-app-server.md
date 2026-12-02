---
id: T-052
titulo: Spike S0 — Revit MCP por app-server
estado: hecha
rama: codex/T-052-spike-s0-revit-mcp-por-app-server
creada: 2026-11-30
depende: T-051
pr: #79
---

## Objetivo
Probar que una sesión de `codex app-server` lanzada por nuestro cliente usa el MCP de Revit: una lectura (`get_project_info`)
y una escritura chica sobre una **copia de prueba** que pasa por aprobación, con `send_code_to_revit` bloqueada.

## Contexto mínimo
- T-051: `spikes/s0-codex/cliente.py` y su informe.
- El MCP de Revit que ya usa Leo es un proceso stdio:
  `C:\Program Files\nodejs\node.exe C:\Users\leona\AppData\Roaming\Autodesk\Revit\Addins\2026\revit_mcp_plugin\Commands\RevitMCPCommandSet\server\build\index.js`.
  Requiere Revit 2026 abierto con el complemento y el "MCP Switch" en ON.
- Plan → "Kit de agentes": `mcp_servers.revit-mcp` con `disabled_tools = ["send_code_to_revit"]`.

## Alcance
- Tocar: `spikes/s0-codex/` (`revit.py` o una opción de `cliente.py`, `config-revit.toml` generado, `resultados/T-052.md`).
- No tocar: `app/`, el modelo original de Leo, la carpeta del complemento de Revit, el `CODEX_HOME` real.

## Antes de empezar (PARADA)
Pedile a Leo, y **esperá su respuesta**, que:
1. abra Revit 2026 con una **copia** de un modelo de prueba (no un proyecto real) y active el MCP Switch;
2. te diga la ruta de esa copia.
No abras ni guardes archivos de Revit por tu cuenta.

## Diseño pedido
- Config de la sesión con `revit-mcp` y `disabled_tools = ["send_code_to_revit"]`.
- Lectura: pedir el nombre del proyecto y la cantidad de niveles (`get_project_info` o equivalente). Registrar la llamada MCP y la respuesta.
- Escritura: una nota de texto en una vista de la copia (o el cambio más chico que el MCP permita). Registrar si la llamada MCP genera un pedido
  de aprobación que llega al cliente, aprobarla y verificar con una lectura posterior. Repetir y **rechazarla**: verificar que no se aplicó.
- Intentar que el modelo use `send_code_to_revit`: registrar que no está disponible.
- `resultados/T-052.md` con la misma tabla que T-051 y tiempos de respuesta aproximados.

## Criterios de aceptación
- [ ] CA1 Evidencia de la lectura por MCP desde app-server (extracto del registro).
- [ ] CA2 Evidencia de escritura aprobada aplicada y escritura rechazada no aplicada, o el hallazgo de que las llamadas MCP no piden aprobación (y qué haría falta).
- [ ] CA3 `send_code_to_revit` no se pudo usar.
- [ ] `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Láminas, cómputos o cualquier flujo largo de Revit. Guardar el modelo.

## Bitácora del ejecutor

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-02). Lectura por MCP desde app-server (10 niveles, 0,05 s); las llamadas MCP piden aprobación como `mcpServer/elicitation/request` (accept/decline verificados con una sonda); `send_code_to_revit` ausente. La escritura se probó sobre el modelo original activo con autorización citada de Leo y copia de respaldo; la nota de prueba (ID 193721) quedó en la sesión de Revit sin guardar. El tramo app-server → Revit después de aprobar se probó despachando el cliente los argumentos aprobados, no de punta a punta. Merge: #79.
