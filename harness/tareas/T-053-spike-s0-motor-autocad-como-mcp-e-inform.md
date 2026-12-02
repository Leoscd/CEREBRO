---
id: T-053
titulo: Spike S0 — motor AutoCAD como MCP e informe
estado: hecha
rama: codex/T-053-spike-s0-motor-autocad-como-mcp-e-inform
creada: 2026-11-30
depende: T-052
pr: #80
---

## Objetivo
Probar si el motor de AutoCAD-PYTHON, expuesto como un servidor MCP chico, puede leer el dibujo activo por COM desde una sesión
de `codex app-server` con sandbox `workspace-write`, y cerrar S0 con un informe que decida cómo corren las sesiones de M4.

## Contexto mínimo
- Plan → "Kit de agentes" (`motor-autocad`: herramientas tipadas que llaman al venv `D:\APLICACIONES\AUTOCAD-PYTHON\.venv`; "lo que debería evitar el sandbox del shell para COM (a verificar en S0)")
  y "Hitos" punto 0 (decidir sandbox vs `danger-full-access` con lista de permitidas y hooks; plan B con Agents SDK y `MCPServerStdio`).
- Motor: `D:\APLICACIONES\AUTOCAD-PYTHON` → `.venv\Scripts\python.exe -m motor.analizar` lee el dibujo activo y **no lo modifica** (ver su `CLAUDE.md`).
  La carpeta **no se mueve** ni se edita.
- T-051 y T-052: cliente y resultados.

## Alcance
- Tocar: `spikes/s0-codex/` (`motor_autocad_mcp.py`, `resultados/T-053.md`, `INFORME.md`).
- No tocar: nada dentro de `D:\APLICACIONES\AUTOCAD-PYTHON` ni de `chat gpt-sketchup`, `app/`, el `CODEX_HOME` real.
- Dependencias: el servidor MCP se escribe con la biblioteca estándar (MCP por stdio es JSON-RPC por líneas). Si necesitás el paquete `mcp` de PyPI,
  **pedí permiso** y, si te lo dan, instalalo solo en un venv dentro de `spikes/s0-codex/.venv` (ignorado).

## Antes de empezar (PARADA)
Pedile a Leo, y **esperá su respuesta**, que abra AutoCAD con una **copia** de un DWG de prueba. No abras ni guardes dibujos por tu cuenta.

## Diseño pedido
- `motor_autocad_mcp.py`: servidor MCP stdio con **una** herramienta de solo lectura, `analizar`, que ejecuta
  `D:\APLICACIONES\AUTOCAD-PYTHON\.venv\Scripts\python.exe -m motor.analizar` con `cwd` en esa carpeta y devuelve su salida (recortada a un tope razonable).
- Comparar tres formas, todas con sandbox `workspace-write`, y registrar cuáles leen el dibujo por COM:
  1. la herramienta MCP `analizar` lanzada por app-server;
  2. el mismo comando por el shell de Codex dentro del sandbox;
  3. el mismo comando fuera de Codex (referencia).
- SketchUp: solo si el puente de `D:\APLICACIONES\chat gpt-sketchup` documenta un comando de lectura; si no, anotalo como pendiente.
- `INFORME.md` (cierra S0), con evidencia de T-051, T-052 y T-053:
  - qué funciona y qué no (tabla);
  - **decisión recomendada**: sandbox `workspace-write` alcanza / hace falta `danger-full-access` con lista de permitidas y hooks / plan B (Agents SDK + `MCPServerStdio`);
  - cómo deben llegar las aprobaciones al panel web y cómo responderlas;
  - el `config.toml` por sesión que debería generar el conector (con `CODEX_HOME` y credenciales);
  - riesgos y tareas propuestas para M4 (solo títulos y una línea cada una).

## Criterios de aceptación
- [ ] CA1 Evidencia de las tres formas de ejecutar `analizar` con el resultado de cada una.
- [ ] CA2 `INFORME.md` con una decisión clara y su justificación, citando los resultados.
- [ ] CA3 Nada se escribió fuera de `spikes/s0-codex/` (el informe lo verifica).
- [ ] `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Las demás herramientas del motor (`generar`, `presentar`…), dibujar o modificar planos. El conector real.

## Bitácora del ejecutor

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-02). COM funciona por la herramienta MCP con sandbox workspace-write (46.510 entidades, igual que la referencia) y se bloquea por la consola del sandbox (WinError 5). El análisis completo del DWG grande supera 240 s en ambos caminos. INFORME.md recomienda workspace-write + herramientas MCP acotadas en el escritorio, con mapa de aprobaciones y config.toml por sesión. SketchUp queda pendiente. Merge: #80.
