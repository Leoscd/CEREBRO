# S0 · Decisión para las sesiones de M4

## Resultado

| Prueba | Evidencia |
|---|---|
| T-051 · Sesión de Codex | Stdio, directorio aislado, aprobación y rechazo de parches, uso de skill y cierre validado con `outputSchema` en Codex 0.156.1. [T-051](resultados/T-051.md) |
| T-052 · Revit MCP | Lectura de 10 niveles. Una nota aprobada llegó a Revit, la rechazada quedó en Codex y la huella del RVT guardado coincidió. `send_code_to_revit` quedó excluida. [T-052](resultados/T-052.md) |
| T-053 · AutoCAD por MCP | Obtuvo por COM un recuento de 46.510 entidades del documento activo. El análisis completo superó 240 s. [T-053](resultados/T-053.md) |
| T-053 · AutoCAD por consola | La consola con sandbox de Windows se detuvo por permisos antes de conectar. La referencia fuera del sandbox obtuvo el mismo recuento que MCP y también alcanzó el límite de 240 s. [T-053](resultados/T-053.md) |
| SketchUp | Pendiente el acceso de lectura al modelo activo. El README local documenta la exportación del modelo y la consulta de estado de una sincronización. [T-053](resultados/T-053.md) |

## Decisión para M4

Usar **`workspace-write` para la sesión de Codex y herramientas MCP acotadas que corran en el escritorio del usuario**. El puente de Revit pasó lectura y escritura aprobada. El puente de AutoCAD se conectó al documento activo por COM y obtuvo el mismo recuento de 46.510 entidades que la referencia. La ejecución por consola se detuvo antes de COM. [Revit](resultados/T-052.md) · [AutoCAD](resultados/T-053.md)

En AutoCAD queda pendiente validar la entrega del informe completo para dibujos grandes. El límite de 240 s se alcanzó tanto por MCP como en la referencia. La prueba respalda conservar el entorno de permisos acotados y tratar el análisis como un trabajo con progreso, timeout y cancelación.

Agents SDK con `MCPServerStdio` queda como alternativa si el contrato de app-server o su autenticación se vuelven incompatibles. El adaptador de AutoCAD seguiría necesitando la sesión interactiva de Windows y una prueba de rendimiento.

## Aprobaciones en el panel web

El conector conserva el ID de la solicitud, el hilo, el turno cuando esté presente, la herramienta y los argumentos. El panel muestra el destino o el documento activo verificado y la operación exacta. La sesión del usuario autoriza una sola ejecución. El conector comprueba de nuevo el destino y consume el permiso al enviar la decisión.

| Solicitud de app-server | Respuesta al mismo ID |
|---|---|
| `item/fileChange/requestApproval` | `result.decision` con `accept` o `decline`. Vincular el pedido con el ítem de parche y validar su ruta. |
| `item/commandExecution/requestApproval` | `result.decision` con `accept` o `decline`. Verificar comando y directorio antes de mostrar la tarjeta. |
| `mcpServer/elicitation/request` | Para `_meta.codex_approval_kind=mcp_tool_call`, usar `result.action`. En la aprobación del formulario vacío probado, devolver también `content={}`. |

Los pedidos desconocidos quedan bloqueados. El conector registra la decisión y el resultado por separado. Para herramientas CAD, la lista de permitidas, el control del documento activo y los argumentos exactos deben comprobarse en el proceso que despacha la operación.

## Configuración de una sesión

El conector arranca `codex app-server --listen stdio://` con el `CODEX_HOME` aislado que corresponda a la cuenta y la instalación. El directorio de trabajo y las salidas van en rutas separadas de las credenciales. El usuario inicia sesión de OpenAI en el directorio aislado. La prueba de T-051 verificó ese inicio de sesión y el estado de cuenta con `account/read`, sin copiar credenciales de otro perfil.

```toml
sandbox_mode = "workspace-write"
approval_policy = "on-request"
cli_auth_credentials_store = "file"
web_search = "disabled"

[windows]
sandbox = "unelevated"

[mcp_servers.revit-mcp]
command = "<NODE_INSTALADO>"
args = ["<INDEX_JS_REVIT_MCP>"]
enabled_tools = ["get_project_info", "get_current_view_info", "create_text_note"]
disabled_tools = ["send_code_to_revit"]

[mcp_servers.motor-autocad]
command = "<PYTHON_DEL_CONECTOR>"
args = ["-B", "<MOTOR_AUTOCAD_MCP_PY>", "servir", "<DWG_DE_PRUEBA>", "<SALIDA_DEL_SPIKE>"]
enabled_tools = ["analizar"]
tool_timeout_sec = 245
```

El conector valida las rutas antes de iniciar cada proceso y conserva la autorización de la herramienta durante una sola llamada. El bloque de AutoCAD representa lo probado en este spike y requiere adaptar la ubicación de la copia y de los artefactos en el conector real.

## Riesgos y tareas propuestas para M4

- **Aprobaciones por ID.** Unificá las tarjetas de parches, comandos y formularios MCP con usuarios, argumentos y respuesta verificables.
- **Perfil local de Codex.** Separá el inicio de sesión, los temporales y el directorio de trabajo. Fijá la versión del binario en el conector.
- **Adaptadores CAD acotados.** Comprobá el documento activo, la lista de herramientas y la ruta de salida inmediatamente antes de ejecutar.
- **Progreso y cancelación.** Medí archivos chicos y grandes. Mostrá las etapas del motor y limitá los intentos por sesión.
- **Lectura de SketchUp.** Documentá y probá una operación de consulta al modelo activo antes de anexarla al conector.
