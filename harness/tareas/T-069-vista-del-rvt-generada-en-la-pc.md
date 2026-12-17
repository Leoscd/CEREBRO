---
id: T-069
titulo: Vista del RVT generada en la PC
estado: hecha
rama: codex/T-069-vista-del-rvt-generada-en-la-pc
creada: 2026-12-07
depende: T-068
pr: '#123'
---

## Objetivo
Cuando se sube un RVT, el gestor ofrece **"Generar la vista del modelo"**: una sesión de trabajo en la PC de quien lo pide abre una copia, exporta el IFC y las láminas
en PDF, y el visor muestra el modelo y sus láminas sin exportar a mano.

## Contexto mínimo
- Decisión de Leo (2026-12-07): los RVT tienen que verse en el gestor. El navegador no lee RVT; Revit sí, en la PC.
- Sesiones (T-056/T-057), conector y política local (T-058/T-059/T-063), verificación de documento activo y copias (T-060). El MCP de Revit trae herramientas de exportación
  (por ejemplo `batch_export`); confirmá cuáles exportan IFC y PDF en la versión instalada antes de diseñar.
- Lección del log (2026-12-02): nunca escribir sobre un original. Esta sesión trabaja sobre una **copia** descargada a la carpeta de trabajo y solo exporta.

## Alcance
- Tocar: `app/routers/archivos.py` y `app/services/sesiones.py` (botón y sesión de exportación con pedido fijo), `kit-agentes/skills/revit-exportar-vista/` (nueva skill) y `kit-agentes/VERSION`,
  `conector/conector_gsp/seguridad.py` (**autorizado**: solo agregar las herramientas de exportación de Revit que confirmes, como lectura/salida, nunca de edición),
  `conector/conector_gsp/sesion.py` (bajar la versión del RVT a la carpeta de trabajo), `tests/` (casos nuevos).
- No tocar: el MCP ni el complemento de Revit, `app/permisos.py`, migraciones existentes.

## Diseño pedido
- Ficha de un RVT sin vista: botón "Generar la vista del modelo" → sesión disciplina `revit` con pedido fijo; el conector baja la versión a la carpeta de trabajo, Leo la abre (PARADA de copia),
  Codex exporta IFC y un PDF por lámina, y el cierre los sube: el IFC como derivado del RVT y los PDF asociados como láminas (T-068).
- La pantalla del RVT usa el visor de modelos con el IFC derivado; si hay una versión nueva del RVT, el botón vuelve a ofrecerse.

## Criterios de aceptación
- [x] CA1 Con el conector falso: lanzar la exportación → el cierre con un IFC y dos PDF deja el IFC como vista del RVT y las dos láminas asociadas.
- [x] CA2 La política local permite solo las herramientas de exportación confirmadas; una de edición en esta sesión → rechazada.
- [x] CA3 Prueba real en la PC (con Leo, sobre una copia) registrada en la Bitácora: un RVT de prueba termina visible en el gestor con sus láminas; huella del original sin cambios.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Exportación automática sin que nadie la pida (después). SketchUp.

## Bitácora del ejecutor

- 2026-12-16. Leo autorizó actualizar la plantilla de archivo y el protocolo del conector y agregar la migración 0026 para fijar la versión de origen al lanzar una sesión de exportación.

  > Sí, autorizo esos tres cambios para T‑069

- 2026-12-16. Se cotejó `batch_export` en el MCP instalado de Revit 2026 (`mcp-server-for-revit` 2.2.0). IFC exporta el documento activo una vez. PDF exporta las láminas en archivos separados. La respuesta lista los nombres base. La sesión prepara directorios nuevos por formato y exige que la copia descargada coincida por ruta completa antes de iniciar y al aprobar cada exportación.

- 2026-12-16. El conector falso descargó la versión fijada y comprobó la huella, cerró con un IFC y dos láminas y confirmó que subir otra versión vuelve a ofrecer la exportación. Pasaron las pruebas focalizadas de conector y política. La prueba real usa una copia de `Snowdon Towers Sample Structural.rvt` incluida en Revit 2026. La muestra instalada y la copia de subida dieron SHA-256 `457dc470a13b65b655c7c2ae308a8eff6e8403c779200ac49ac3c79b83306d4f` antes del ensayo. Se levantó el gestor local aislado y se vinculó el conector de prueba.

- 2026-12-16. Leo autorizó confiar en el hook de exportación dentro del perfil aislado de T-069.

  > Sí, confiá en el hook de GSP para T‑069

- 2026-12-17. Se corrigieron las pruebas del inventario del kit para incluir `revit-exportar-vista`. Pasaron las pruebas focalizadas de kit y exportación. La sesión real #1 descargó `modelo-origen.rvt` y anotó la ruta de trabajo y su SHA-256. El archivo descargado tenía 27.746.304 bytes y la misma huella que la muestra instalada. Se pidió abrir esa copia en Revit y activar MCP Switch.

- 2026-12-17. Leo confirmó el estado de Revit y la apertura de la copia descargada:

  > Sí, Revit está abierto sin ningún RVT

  > Sí, la copia está activa y MCP Switch está encendido

- 2026-12-17. Leo autorizó aprobar las dos exportaciones de la sesión de prueba después de verificar la copia y el directorio de cada tarjeta:

  > Sí, aprobá IFC y PDF sobre la copia verificada

- 2026-12-17. Se aprobaron por separado las tarjetas IFC y PDF sobre esa copia. Revit generó un IFC de 7.303.900 bytes y 12 PDF. El MCP devolvió la respuesta del IFC al pedido de PDF mientras Revit todavía escribía. El cierre automático original archivó el IFC y 10 láminas. La portada y la introducción terminaron unos 40 segundos después y se asociaron en la ficha con la acción habitual del gestor. Se cotejaron los 12 números con el índice impreso de la portada. La muestra instalada, la copia de subida y la copia abierta conservaron el SHA-256 `457dc470a13b65b655c7c2ae308a8eff6e8403c779200ac49ac3c79b83306d4f` después de la prueba.

- 2026-12-17. Se agregó una espera acotada a la exportación de RVT. El conector espera a que los PDF estén completos y la carpeta lleve un minuto estable. La prueba reproduce la llegada tardía de otro PDF mientras Revit escribe. Cuando el nombre exportado trae un número, se conserva; si solo trae el título, se muestra ese título y se puede completar el número en el gestor.

- 2026-12-17. Chromium mostró el IFC del RVT y permitió abrir la portada S000 y la introducción S001 en el modo Láminas. Se verificaron 12 láminas asociadas. Evidencia local en `data/t069-evidencia/` (`01-rvt-vista-ifc.png`, `02-rvt-laminas.png` y `03-rvt-lamina-s001.png`). La corrección de la espera se verificó con una prueba automatizada. Pasaron `scripts.checks.fast`, `tests/test_exportacion_rvt.py`, `tests/test_kit.py` y `tests/test_permisos.py`.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-17). La sesión fija la versión del RVT, el conector la descarga y compara su huella al bajarla y al terminar; solo `get_project_info` y `batch_export` (IFC o PDF, a las carpetas de la sesión), sin escritura de archivos; cada exportación exige que la copia sea el documento activo. Prueba real con Revit 2026 sobre una copia, huella sin cambios. Pendiente: la espera de los PDF tardíos se probó con una simulación; conviene repetir una exportación real. No bloquea: sin permiso de sesiones devuelve 404 en vez de 403. Migración 0026 sellada. Merge: #123.
