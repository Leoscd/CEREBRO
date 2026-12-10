---
id: T-063
titulo: Piloto de sesión de trabajo
estado: hecha
rama: codex/T-063-piloto-de-sesion-de-trabajo
creada: 2026-12-04
depende: T-062
pr: #101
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
- [x] CA2 `docs/PILOTO-M4.md` con los 5 pasos y su resultado; los pasos 2 y 4 con evidencia (IDs de versión, de sesión y de ítems).
- [x] CA3 Ningún original se modificó: huellas SHA-256 de los originales antes y después, anotadas en el documento.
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

- 2026-12-04. Leo pidió reintentar.

  > proba ahora

  El gestor local respondió HTTP 200, el conector mantuvo su conexión y el kit instalado informó 1.2.1. El perfil aislado seguía sin acceso y sin control local confiable. Windows no mostró procesos activos de Revit o AutoCAD. Quedó pendiente la confirmación de las copias.

- 2026-12-04. Leo confirmó el acceso por navegador.

  > listo

  El perfil aislado devolvió acceso válido. Leo autorizó marcar como confiable el hook ya instalado en ese perfil.

  > Sí, confiá en el hook de GSP

- 2026-12-04. El hook se revisó individualmente en una carpeta temporal vacía y se marcó como confiable en el perfil aislado. La verificación posterior devolvió acceso y control local confiable.

- 2026-12-04. Leo confirmó la apertura de Revit y el encendido del MCP.

  > ya lo abri y encendi

  > abri revit

  El MCP respondió a la consulta de metadatos y devolvió una ruta local en la carpeta de proyectos. Se pidió confirmar si corresponde al original y abrir una copia en una carpeta de prueba separada antes del armado.

- 2026-12-04. Leo autorizó usar el modelo detectado.

  > usalo igual no problema

  Se usó como fuente en solo lectura. Se generó una copia independiente en una carpeta de prueba ignorada por Git. Las huellas SHA-256 del original antes y después de copiar y la huella inicial de la copia coincidieron. Se vinculó esa carpeta al proyecto demo y se pidió a Leo activar la copia en Revit.

- 2026-12-04. Leo confirmó la apertura de la copia generada.

  > ya esta

  La ventana de Revit y la consulta MCP coincidieron con la ruta de la copia autorizada. Se inició la sesión #1 de Revit en el gestor local.

- 2026-12-04. Leo aprobó la propuesta T063 y autorizó confirmar las dos duplicaciones, la creación y las dos colocaciones desde el panel sobre la copia verificada.

  > Sí, aprobá las cinco operaciones

- 2026-12-04. Se cotejó la copia activa y se midieron las huellas antes de enviar las decisiones de las tarjetas #1 a #5 en la sesión #3. El inventario final confirmó la lámina 193799 y los viewports 193814 y 193815. La tarjeta de prueba #6 quedó pendiente mientras se preparaba la exportación.
- 2026-12-07. Leo pidió retomar.

  > retoma

  El gestor y el conector estaban detenidos. Revit estaba cerrado. La huella de la copia en disco seguía en su valor inicial, igual a la del archivo de origen. Se pidió reabrir la copia para recuperar el recorrido.

- 2026-12-07. El gestor recuperó la base de prueba y el conector volvió a enlazarse. El perfil conservó el acceso y el hook confiable. La sesión #3 perdió el turno activo durante la desconexión, por lo que se la interrumpió desde el panel. Se recuperaron los tiempos de #1, #2 y el último evento de #3. Se creó el presupuesto demo #1 para AutoCAD.
- 2026-12-07. Leo confirmó que volvió a abrir la copia.

  > listo

- 2026-12-07. La copia reabierta no contenía T063. Se recuperó el armado aprobado en la sesión #4, con las tarjetas #7 a #11 cotejadas con la ruta y las huellas. La lámina quedó guardada en el RVT de prueba. Se verificó el PDF ISO A1 y el PNG generado de esa hoja. Quedó pendiente la respuesta de Leo para disparar la confirmación local de la tarjeta #12.
- 2026-12-07. Se preparó en otra carpeta una nueva copia del DWG de prueba usado en T-060, con huella idéntica a la fuente de prueba. Se vinculó al proyecto demo de AutoCAD y se pidió a Leo que la abra. El gestor local requiere configurar OpenAI o acordar una prueba con modelo simulado para la fase de Presupuestos.

- 2026-12-07. Leo confirmó que estaba listo para rechazar el borrado en Windows y que abrió el DWG de prueba.

  > Sí, estoy listo para elegir No

  > listo

  Se envió desde el panel la tarjeta #12 luego de verificar la ruta y las huellas. AutoCAD devolvió por COM la ruta exacta de la copia también. Leo detuvo el control de Windows con Escape durante la verificación del cuadro local.

- 2026-12-07. Leo autorizó continuar el cierre y actualizar la base del PR.

  > Seguí T-063 (piloto) donde quedó: subí el PDF y el PNG de la lámina al cerrar la sesión, pedime el rechazo local de purge_unused, corré el cómputo de AutoCAD sobre la copia y completá docs/PILOTO-M4.md. T-062 ya está en main: rebasá o mergeá main en tu rama. Al terminar, marcá el PR #101 como listo.

- 2026-12-07. La sesión #4 cerró con timeout de la confirmación de borrado. Quedaron informe y lección. Se abrió la sesión #5 para el cierre documental. El conector verificó las rutas y subió ambas salidas al cerrar: PDF versión #4, PNG versión #5, Bitácora versión #6 y lección #4 en borrador.

- 2026-12-07. Se integró `origin/main` en la rama del piloto y se apuntó el PR #101 a `main`. El PR #100 ya estaba integrado. Los sensores y la suite completa pasaron sobre la rama actualizada. La sesión #6 comprobó la ruta activa de AutoCAD y la huella SHA-256 de la copia antes del análisis.

- 2026-12-07. `analizar` agotó los 600 s de la sesión #6. El motor registró 46.510 entidades en la copia vinculada. El intento cerró con el informe versión #7, y las huellas de ambos DWG de prueba coincidieron antes y después. Se reintentó en la sesión #7, con 1.200 s por operación en la configuración local del piloto.

- 2026-12-08. Leo pidió continuar.

  > retoma

  El gestor y el conector se recuperaron en la misma base de prueba. La sesión #7 quedó fallida a los 420,2 s sin informe ni planilla. Se vinculó una segunda copia de un archivo de estructura de prueba, de 618.555 bytes, para completar el recorrido. La huella inicial de la copia coincidió con la de su fuente. Se pidió a Leo que la abra y confirme.

- 2026-12-08. Leo confirmó la copia de Revit, el MCP y su disponibilidad para rechazar la confirmación local.

  > Copia activa, MCP encendido, listo para elegir No

  Autorizó probar el agente de Presupuestos con un modelo simulado y la planilla real del piloto.

  > Usá un modelo simulado

  Confirmó la copia de AutoCAD destinada al nuevo intento.

  > La copia de estructura está activa

- 2026-12-08. La tarjeta #13 de la sesión #8 solicitó `purge_unused` con `dryRun=true`. Ante la pregunta sobre la respuesta local, Leo indicó lo siguiente.

  > elegi si

  El MCP encontró 300 candidatos y eliminó cero elementos. Para comprobar el rechazo se repite la simulación en otra sesión.

- 2026-12-08. La tarjeta #14 de la sesión #9 volvió a solicitar `purge_unused` con `dryRun=true` sobre la copia verificada. El conector registró `decline` y devolvió `user rejected MCP tool call`. Cerró con informe versión #9. Las huellas del original y de la copia coincidieron con las medidas inmediatamente anteriores a la prueba.

  Leo confirmó su decisión local.

  > Elegí No

- 2026-12-08. AutoCAD todavía no presentó un dibujo activo verificable. Leo pidió continuar más tarde.

  > de3espues eguimos

- 2026-12-09. Leo pidió retomar el tramo de AutoCAD y Presupuestos.

  > retoma

- 2026-12-09. Leo confirmó la apertura de la copia de estructura de prueba.

  > Ya veo la copia activa en AutoCAD 2024

  La verificación por COM cotejó la ruta completa de la copia. La sesión #10 repitió el cotejo y registró 1.213 entidades en el espacio modelo.

- 2026-12-09. La sesión #10 completó el cómputo y archivó el XLSX en la versión #10. La ejecución #1 de Presupuestos, con el modelo simulado autorizado, propuso dos filas de esa versión. En el presupuesto #1 había cero ítems de la sesión antes de la aprobación #1. Después se verificaron los ítems #1 y #2, de 9,6000 m³ y 7,1700 m³, ambos vinculados a la sesión #10. Se comprobaron las huellas de las fuentes de prueba y del RVT original al cierre. Quedan propuestas para persistencia de telemetría durante el turno y rendimiento con dibujos grandes.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-09). Política de Revit ampliada solo con las cinco herramientas de láminas autorizadas (edición con doble verificación del documento activo y aprobación del panel; `send_code_to_revit` rechazada); kit 1.2.1 y sincronización del kit antes del saludo. Piloto en `docs/PILOTO-M4.md`: pasos 1 a 4 pasan con IDs de sesión, versión e ítems; paso 5 falla (consumo perdido en una desconexión). Originales con la misma huella. Seguimientos: T-074 (sesiones y consumo tras un corte), T-075 (avisos del cómputo en la aprobación), T-076 (spike AutoCAD con dibujos grandes, unidades y huella de la copia). Merge: #101.
