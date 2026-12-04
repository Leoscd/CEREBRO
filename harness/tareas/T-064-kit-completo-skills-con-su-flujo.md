---
id: T-064
titulo: Kit completo — skills con su flujo
estado: hecha
rama: codex/T-064-kit-completo-skills-con-su-flujo
creada: 2026-12-03
depende: T-060
pr: #97
---

## Objetivo
Las 8 skills del kit conservan el flujo de trabajo de las originales (pasos, puntos de aprobación, verificaciones, cuándo parar a preguntar y
criterios), adaptado a cómo trabaja una sesión del conector, para que el piloto con Revit y AutoCAD salga como lo haría Leo.

## Contexto mínimo
- Auditoría de T-061 (#92): las skills migradas resumen demasiado. Ejemplo: `AUTOCAD-PYTHON/.claude/skills/estructura-fundaciones/SKILL.md` tiene 166 líneas
  (pasos 0 a 7, `--aprobar` antes de `--dibujar`, "Cuándo detenerse a preguntar", referencia rápida) y `kit-agentes/skills/estructura-fundaciones/SKILL.md` tiene 12.
- Fuentes (solo lectura): `D:\APLICACIONES\REVIT-MCP\.claude\skills\revit-*` y `D:\APLICACIONES\AUTOCAD-PYTHON\.claude\skills\{estructura-fundaciones,instalacion-electrica,presentar}`,
  más los `criterios\*.md` que citan.
- Qué hay en una sesión: herramientas MCP habilitadas por T-059/T-060 (`motor-autocad`: `analizar`, `computo`; Revit: las de lectura y las de escritura que T-060 habilite),
  aprobaciones por el panel, `archivos_salida` en el cierre. El shell de la sesión **no** puede usar COM (S0).

## Alcance
- Tocar: `kit-agentes/skills/**`, `kit-agentes/criterios/**` (nuevo, si hace falta copiar criterios), `kit-agentes/VERSION` (subir la menor), `tests/test_kit.py`.
- No tocar: las carpetas fuente, `app/`, `conector/` (salvo que `kit_sync` deba incluir `criterios/`: en ese caso solo `app/services/kit.py` y su prueba).

## Diseño pedido
- Cada skill conserva la estructura de la original: pasos numerados, qué se mira en cada paso, **dónde se espera el OK** (ahora por el panel), verificación y "cuándo parar a preguntar".
- Cada comando de la original se reemplaza por la herramienta MCP equivalente si existe; si no existe en una sesión, se deja escrito como **"no disponible en la sesión: pedile a Leo
  que lo corra o esperá la herramienta"**, sin inventar herramientas.
- Los criterios que las skills citan se copian (sin datos de clientes, rutas personales ni credenciales) a `kit-agentes/criterios/` y las skills los citan con ruta relativa al kit.
- Subí `VERSION` para que los conectores bajen el kit nuevo.

## Criterios de aceptación
- [x] CA1 Una prueba verifica que cada skill del kit tiene las secciones de su original (pasos, aprobación, verificación, cuándo parar) y que ningún nombre de herramienta citado
  falte en la lista de herramientas habilitadas o en el texto "no disponible en la sesión".
- [x] CA2 La prueba de privacidad de T-061 sigue pasando sobre todo el kit (incluidos los criterios copiados).
- [x] CA3 `GET /conector/kit` sirve la versión nueva y `kit_sync` la instala.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Skills de documentación (informe de visita, reportes de obra). Herramientas nuevas en el conector.

## Bitácora del ejecutor

- 2026-12-03 · Leo autorizó la rama desde `main` y la adaptación con fuentes de solo lectura:
  > T-060 ya está mergeada: actualizá main (git pull) y sacá la rama codex/T-064-kit-completo-skills-con-su-flujo de main, con PR contra main.\
  > Las fuentes (REVIT-MCP y AUTOCAD-PYTHON) son solo lectura. Cada skill tiene que conservar los pasos, los puntos de aprobación, la verificación y "cuándo parar a preguntar" de su original; los comandos que la sesión no puede correr van como "no disponible en la sesión", sin inventar herramientas.\

- 2026-12-04 · El kit 1.1.0 conserva los criterios de uso general y sus preguntas abiertas. Se retiraron nombres, rutas, capturas y medidas particulares de los casos de clientes. Los comandos no habilitados tienen un relevo explícito con Leo.
- 2026-12-04 · El ZIP publica los criterios en `criterios/` y los repite bajo `skills/criterios/` con los mismos bytes y hashes en el manifiesto. Así el conector los instala y su copia habitual de skills los deja accesibles dentro de la sesión. La implementación se mantuvo en el empaquetador autorizado.
- 2026-12-04 · Verifiqué los ocho flujos, la privacidad del Markdown, la descarga autenticada, la actualización de 1.0.0 a 1.1.0 y el acceso a los criterios después de preparar una sesión. Pasaron el control de archivos protegidos, los sensores rápidos y la suite completa, incluidas las pruebas de permisos.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-04). Kit 1.1.0: las 8 skills conservan el flujo de sus originales (57 a 98 líneas frente a 55 a 166), con puntos de aprobación, verificación, "cuándo parar a preguntar" y una lista explícita de herramientas disponibles y no disponibles en la sesión; criterios copiados sin datos de clientes. Merge: #97.
