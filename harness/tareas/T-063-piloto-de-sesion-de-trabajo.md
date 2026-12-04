---
id: T-063
titulo: Piloto de sesión de trabajo
estado: en-curso
rama: codex/T-063-piloto-de-sesion-de-trabajo
creada: 2026-12-04
depende: T-062
pr: "#101"
---

## Objetivo
Probar M4 de punta a punta en la PC de Leo, como lo va a usar el estudio: una sesión de Revit que arma una lámina de plantas
sobre una **copia** con aprobaciones desde el panel, y una sesión de AutoCAD cuyo cómputo termina como ítems de presupuesto.
Lo que falle se arregla dentro del alcance o queda como tarea nueva.

## Contexto mínimo
- Plan → "Verificación" de M4: piloto "armá la lámina de plantas" con la skill de Revit → PDF y PNG como versión, informe en la bitácora y lección propuesta;
  `send_code_to_revit` no disponible; un borrado pide confirmación local.
- Conector: `conector/README.md` (instalación, vinculación, `login`, carpetas vinculadas); política local `conector/conector_gsp/seguridad.py`
  (`REVIT_LECTURA`, `REVIT_EDICION`, `BORRADOS`); documento activo `conector/conector_gsp/documento_activo.py` (T-060).
- Kit 1.1.0: `kit-agentes/skills/revit-laminas-vistas/SKILL.md` → "Disponibilidad en la sesión" marca **no disponibles** `create_sheet`, `duplicate_view`,
  `place_viewport`, `get_available_family_types`, `get_current_view_elements` y `find_*`. **Con la política actual el piloto no puede armar la lámina.**
- T-062: `computo_de_sesion` y el agregado de ítems con `origen_sesion_id`.
- Antecedente (log 2026-12-02): en T-052 una escritura cayó en el modelo original. Este piloto trabaja **solo sobre copias** y lo verifica antes de escribir.

## Alcance
- Tocar: `conector/conector_gsp/seguridad.py` (**autorizado por esta tarea**, solo lo que sigue), `kit-agentes/skills/revit-laminas-vistas/SKILL.md`,
  `kit-agentes/disciplinas/revit/AGENTS.md`, `kit-agentes/VERSION`, `tests/test_conector_sesion.py` y `tests/test_kit.py` (casos nuevos), `docs/PILOTO-M4.md` (nuevo).
  Arreglos chicos que aparezcan en el piloto dentro de `conector/` o `app/` (≤ ~50 líneas cada uno, con prueba); lo más grande va como tarea nueva en la Bitácora.
- No tocar: el complemento ni el MCP de Revit, `D:\APLICACIONES\AUTOCAD-PYTHON`, los modelos y dibujos originales.

## Diseño pedido
- **Política de Revit para láminas** (`seguridad.py`): sumar a lectura `get_available_family_types`, `get_current_view_elements` y las `find_*` que use la skill;
  sumar a edición `create_sheet`, `duplicate_view` y `place_viewport`. Las de edición siguen pasando por la verificación del documento activo de T-060 y por la
  aprobación del panel. `send_code_to_revit` sigue deshabilitada. Actualizá la skill y el `AGENTS.md` de Revit con la nueva disponibilidad y subí la versión del kit.
- **PARADA** antes de cada parte que use Revit o AutoCAD: pedile a Leo que abra la **copia** (nunca el original) y esperá su confirmación; verificá la ruta activa.
- Recorrido (registralo paso a paso en `docs/PILOTO-M4.md`, con capturas o extractos sin datos de clientes):
  1. Conector instalado, vinculado, logueado y con la carpeta de un proyecto de prueba vinculada; kit 1.2.0 sincronizado.
  2. Sesión Revit "Armá la lámina de plantas con las plantas existentes": propuesta en el panel → OK → aprobaciones de `duplicate_view`, `create_sheet` y
     `place_viewport` → PDF y PNG en `archivos_salida` → versiones en el proyecto, informe en la Bitácora y una lección en borrador en la biblioteca.
  3. En la misma copia: un pedido que intente `send_code_to_revit` (no disponible) y un `purge_unused` (pide confirmación local; Leo la rechaza).
  4. Sesión AutoCAD sobre la copia: `analizar` y `computo` → `*_computo.xlsx` subido → el agente de Presupuestos propone ítems desde esa sesión (T-062) → aprobar en un presupuesto de prueba.
  5. Medí tiempos y tokens de cada sesión.
- `docs/PILOTO-M4.md`: tabla Pasa/Falla por paso, problemas encontrados y qué se arregló o qué tarea nueva se propone.

## Criterios de aceptación
- [x] CA1 Pruebas nuevas: la política permite las herramientas de láminas solo en disciplina Revit y las de edición siguen exigiendo documento activo verificado; `send_code_to_revit` rechazada.
- [ ] CA2 `docs/PILOTO-M4.md` con los 5 pasos y su resultado; los pasos 2 y 4 con evidencia (IDs de versión, de sesión y de ítems).
- [ ] CA3 Ningún original se modificó: huellas SHA-256 de los originales antes y después, anotadas en el documento.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- SketchUp. Instalador con PyInstaller y arranque automático (se proponen como tarea si el piloto lo pide).

## Bitácora del ejecutor

- 2026-12-04. Autorización textual de Leo:

  > T-063 te autoriza a ampliar seguridad.py solo con las herramientas de láminas que lista la tarea; para cualquier otro cambio de política, pará y preguntame.\

  Condición textual del piloto:

  > En T-063 pedime que abra Revit y AutoCAD con COPIAS de prueba y esperá; nunca abras ni escribas un original.\

- 2026-12-04. Las pruebas fallaron antes de habilitar las cinco herramientas enumeradas y después pasaron. Cada edición valida de nuevo la ruta al aprobar. El inventario de láminas usa las consultas de vistas, tipos y viewports. Ninguna herramienta `find_*` del MCP instalado interviene en ese flujo.
- 2026-12-04. T-062 ya sube el kit a 1.2.0. T-063 lo incrementa a 1.2.1 para que el conector detecte y descargue las nuevas instrucciones de láminas.
- 2026-12-04. El gestor local aplicó 0024 y aceptó la vinculación. El canal omitía la sincronización inicial y al pausar intentaba usar un token fuera de alcance. Se movió la llamada existente al inicio de la conexión y se agregó una prueba. El conector local descargó 1.2.1 al reconectar.
- 2026-12-04. Se pidió a Leo que abra las copias de Revit y AutoCAD y confirme sus rutas. Prueba con CAD en espera de confirmación.

- 2026-12-04. Sensores rápidos sin salida y suite completa de pytest en verde, incluida la prueba de permisos. PR #101 en borrador contra la rama de T-062 (#100) mientras se esperan las confirmaciones del piloto.

## Dictamen del auditor
