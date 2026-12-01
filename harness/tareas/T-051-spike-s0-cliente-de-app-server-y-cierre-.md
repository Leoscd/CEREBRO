---
id: T-051
titulo: Spike S0 — cliente de app-server y cierre con esquema
estado: hecha
rama: codex/T-051-spike-s0-cliente-de-app-server-y-cierre-
creada: 2026-11-30
depende: —
pr: #77
---

## Objetivo
Probar, sin Revit ni AutoCAD, que un programa nuestro puede manejar `codex app-server`: abrir una sesión en una carpeta
de trabajo, recibir y responder pedidos de aprobación, cargar una skill del kit y terminar con el informe de cierre en el
formato fijo del plan. Es la base del conector de M4; si algo de esto no funciona, el plan B es un bucle propio con el Agents SDK.

## Contexto mínimo
- Plan: `docs/PLAN.md` → "Hitos", punto 0 (S0); "Dos formas de ejecutar agentes"; "Kit de agentes" (`config.toml` por sesión,
  `CODEX_HOME` aislado) y "Cierre de sesión" (el `outputSchema` `{ resumen, pasos[], archivos_salida[{ruta, tipo, descripcion}], verificaciones[], pendientes[], lecciones_propuestas[] }`).
- `.gitignore` ya ignora `spikes/**/.codex-home/`.
- `codex` está instalado en la PC (npm). Leé su ayuda (`codex app-server --help`, `codex --help`) y la documentación que trae el paquete; **no** busques en internet.

## Alcance
- Tocar: `spikes/s0-codex/` (nuevo: `README.md`, `cliente.py`, `informe.schema.json`, `skills/prueba-s0/SKILL.md`, `resultados/T-051.md`),
  `tests/test_spike_s0.py` (nuevo, solo partes que corren sin red ni Codex).
- No tocar: `app/`, `kit-agentes/`, `conector/`, el `CODEX_HOME` real del usuario (`~/.codex`), ningún archivo fuera del repo.

## Diseño pedido
- `cliente.py` (Python estándar, sin dependencias nuevas): lanza `codex app-server` por stdio, habla su protocolo JSON-RPC, abre una sesión
  con `cwd` en una carpeta temporal dentro de `spikes/s0-codex/.trabajo/` (ignorala en `.gitignore` si hace falta, pedilo en la Bitácora: es del auditor) y:
  1. pide crear un archivo de texto en esa carpeta y registra el pedido de aprobación que llega (o anota que no llegó y por qué);
  2. responde según una lista de permitidos en el propio cliente (aprobar escribir en la carpeta de trabajo; rechazar cualquier cosa fuera de ella) y comprueba los dos casos;
  3. carga `skills/prueba-s0/SKILL.md` (una skill mínima que pide responder con una palabra clave) y verifica que el modelo la usó;
  4. cierra con el esquema de `informe.schema.json` y valida la respuesta contra el esquema.
- `CODEX_HOME`: probá si se puede aislar (carpeta `.codex-home` del spike) **sin copiar credenciales**. Si el login no se puede compartir sin copiar `auth.json`,
  no copies nada: anotalo como hallazgo y usá el `CODEX_HOME` por defecto solo para leer el login.
- `resultados/T-051.md`: qué se probó, versión de `codex`, comandos exactos, extractos del registro de eventos (sin datos personales ni tokens) y una tabla Funciona / No funciona / Con condiciones.
- `tests/test_spike_s0.py`: el esquema es un JSON Schema válido, un informe de ejemplo lo cumple y uno sin `resumen` no; el armado de mensajes JSON-RPC del cliente (sin lanzar Codex).

## Criterios de aceptación
- [ ] CA1 `python spikes/s0-codex/cliente.py` corre de punta a punta en la PC y deja el registro en `resultados/T-051.md` (el auditor revisa el informe, no lo vuelve a correr).
- [ ] CA2 El informe responde con evidencia: ¿llegan los pedidos de aprobación al cliente?, ¿se pueden rechazar?, ¿se carga la skill?, ¿el cierre respeta el esquema?, ¿se puede aislar `CODEX_HOME`?
- [ ] CA3 Nada se escribió fuera de `spikes/s0-codex/` (el informe lo verifica listando la carpeta de trabajo antes y después).
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Revit (T-052), AutoCAD y SketchUp (T-053). El conector real y el WebSocket (M4).

## Bitácora del ejecutor

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-01). codex-cli 0.156.1: app-server por stdio funciona; pedidos de aprobación de archivos llegan al cliente (aceptar y rechazar verificados); skill del kit listada y usada; cierre válido contra el outputSchema; CODEX_HOME aislado con login propio (credenciales ignoradas por git). Autorizaciones de Leo citadas con fecha. La prueba unitaria quedó dentro del spike (no la corre CI). Merge: #77.
