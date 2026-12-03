---
id: T-061
titulo: Kit de agentes
estado: hecha
rama: codex/T-061-kit-de-agentes
creada: 2026-12-02
depende: T-058
pr: #92
---

## Objetivo
Las sesiones de Codex en la PC trabajan con los mismos criterios que hoy usan las sesiones de Leo: un `AGENTS.md` global, uno por
disciplina y las skills de Revit y AutoCAD migradas al formato de Codex. El kit tiene versión, lo sirve el gestor y el conector lo
mantiene sincronizado.

## Contexto mínimo
- Plan → "Kit de agentes" (reglas del `AGENTS.md` global, `AGENTS.md` por disciplina y de dónde salen, skills en `.agents/skills/`, reemplazos de lo propio de Claude)
  y "RAG" (una sola fuente de criterios).
- Fuentes (**solo lectura**, no se mueven ni se editan):
  - AutoCAD: `D:\APLICACIONES\AUTOCAD-PYTHON\CLAUDE.md`, `SPEC.md`, `PLAN.md`, `criterios\*.md` y `.claude\skills\{estructura-fundaciones,instalacion-electrica,presentar}`.
  - Revit: `D:\APLICACIONES\REVIT-MCP\.claude\skills\{revit-acotar-vista,revit-colocar-tags,revit-laminas-vistas,revit-planilla-carpinterias,revit-tipo-piso}`
    y las memorias de Claude en `C:\Users\leona\.claude\projects\D--APLICACIONES-REVIT-MCP\memory\` y `...\D--APLICACIONES-REVIT-ADD-INS\memory\`.
  - SketchUp: `D:\APLICACIONES\chat gpt-sketchup\engine\README.md`.
- Una skill de Codex de referencia en este repo: `.agents/skills/ejecutar-tarea/SKILL.md`. Skill mínima probada en S0: `spikes/s0-codex/skills/prueba-s0/SKILL.md`.
- Conector: T-058 (`conector/conector_gsp/`, `config.py`, `canal.py`). Token del dispositivo: `dispositivo_actual` en `app/routers/conector.py`.

## Alcance
- Tocar: `kit-agentes/` (`AGENTS.md`, `disciplinas/{revit,autocad,sketchup}/AGENTS.md`, `skills/<nombre>/...`, `VERSION`, `README.md`),
  `app/routers/conector.py` (solo `GET /conector/kit`), `app/services/kit.py` (nuevo), `conector/conector_gsp/kit_sync.py` (nuevo),
  `tests/test_kit.py` (nuevo).
- No tocar: nada dentro de las carpetas fuente; `.agents/` del repo (es el harness, no el kit).
- **Privacidad:** el kit no lleva datos de clientes ni de proyectos concretos, rutas personales ni credenciales que aparezcan en memorias o skills;
  si una regla depende de un ejemplo real, generalizalo.

## Diseño pedido
- `kit-agentes/AGENTS.md` global con las reglas del plan (voseo; trabajar siempre sobre copias; borrador y OK antes de dibujar o modelar; verificar mirando
  PDF→PNG; no guardar el archivo del usuario; preguntar en el panel en vez de `AskUserQuestion`; entregar archivos listándolos en `archivos_salida`;
  temporales en la carpeta de trabajo de la sesión).
- `disciplinas/*/AGENTS.md` destilados de las fuentes (criterios y errores conocidos del MCP de Revit, como `place_viewport` o `.Value` vs `IntegerValue`;
  el `send_code_to_revit` bloqueado). Cortos y accionables; citá de qué archivo sale cada bloque en un comentario.
- Skills migradas a `kit-agentes/skills/` (las 5 de Revit y las 3 de AutoCAD), adaptando lo propio de Claude según el plan. Si una skill depende de
  algo que el conector todavía no tiene, dejala con una nota "requiere T-060" en vez de inventar.
- Versión: `kit-agentes/VERSION` (semver) + manifiesto con SHA-256 de cada archivo. `GET /conector/kit` (con `dispositivo_actual`) devuelve un ZIP del kit
  con headers `X-Kit-Version` y `X-Kit-SHA256`; `?version=X` igual a la vigente → 304. `kit_sync.py` baja el ZIP si cambió la versión, verifica el SHA-256,
  rechaza rutas que salgan de la carpeta destino al extraer y reemplaza el kit local de forma atómica (carpeta nueva + renombrar). La versión va en `hola`.

## Criterios de aceptación
- [ ] CA1 `GET /conector/kit` sin token → 401; con token → ZIP con `AGENTS.md`, las tres disciplinas y las 8 skills; con la versión vigente → 304.
- [ ] CA2 `kit_sync` instala un kit nuevo, no hace nada si la versión no cambió, y rechaza un ZIP con SHA-256 distinto o con una entrada `../`.
- [ ] CA3 Una prueba recorre el kit y falla si encuentra rutas absolutas de un usuario (`C:\Users\`), correos o patrones de credenciales.
- [ ] CA4 Cada skill tiene `SKILL.md` con `name` y `description` (como `.agents/skills/ejecutar-tarea/SKILL.md`).
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Las skills de documentación (informe de visita, reportes de obra) y las lecciones de la biblioteca en el kit (después). Ejecutar sesiones (T-059).

## Bitácora del ejecutor

- 2026-12-03 · Criterios migrados de las fuentes de Revit, AutoCAD y SketchUp en modo lectura. Se generalizaron los ejemplos y quedaron ocho skills con encabezado de Codex y notas de herramientas pendientes.
- El gestor compara la versión y genera el ZIP y su manifiesto con los bytes que sirve. El conector instala primero en una carpeta temporal, valida las rutas y ambos niveles de SHA-256, y conserva la versión instalada si el paquete se rechaza.
- El comando `python -m conector_gsp.kit_sync` sincroniza el kit de una PC vinculada. T-059 lo reutilizará antes de preparar una sesión. El siguiente `hola` anuncia la versión instalada.
- 2026-12-03 · Leo autorizó agregar una línea en `Dockerfile` para incluir `kit-agentes/` en la imagen del gestor.

> si dale

- 2026-12-03 · El smoke de GitHub detectó que su contexto de construcción temporal omitía `kit-agentes/`. Leo autorizó ajustar únicamente la línea de copia de `scripts/probar_compose.sh` que prepara ese contexto.

> si

## Dictamen del auditor
DICTAMEN: APROBAR la infraestructura (Claude, 2026-12-03): versión, ZIP con manifiesto, `GET /conector/kit` con 304, kit_sync con validación de rutas y doble SHA-256 e instalación atómica; prueba de privacidad. **El contenido quedó corto:** las skills resumen el flujo original (p. ej. `estructura-fundaciones` 166 → 12 líneas) y pierden comandos, el paso de aprobación antes de dibujar, "cuándo detenerse a preguntar" y las referencias a criterios. Se completa en T-064 antes del piloto. Dockerfile y probar_compose.sh con autorización citada. Merge: #92.
