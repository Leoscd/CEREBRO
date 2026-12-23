---
id: T-079
titulo: Importar un proyecto existente
estado: hecha
rama: codex/T-079-importar-un-proyecto-existente
creada: 2026-12-17
depende: —
pr: '#131'
---

## Objetivo
Cargar de una vez la carpeta de un proyecto que el estudio ya tiene (con sus subcarpetas) y que en el gestor quede con la misma estructura.
Hoy se sube un archivo por vez y solo a las carpetas fijas de la plantilla.

## Contexto mínimo
- Pedido de Leo (2026-12-17): cargar los proyectos que ya tienen, trabajarlos en el sistema y poder abrirlos afuera ordenados (lote L-011).
- Esquema: `app/db/migraciones/0002_archivos.sql`. `carpetas` ya admite anidar (`padre_id`, único por `(proyecto_id, padre_id, nombre)`); la ficha solo muestra el primer nivel.
- Subida actual: `app/routers/archivos.py` → `subir_archivo` (un archivo, una carpeta), `_nombre_archivo`, `_crear_version`, `registrar_version` (encola análisis y vistas).
- Ficha del proyecto: `app/routers/archivos.py` → `contexto_ficha`; plantilla `app/templates/proyecto.html` (~líneas 100-155).
- Permisos: `obtener_proyecto` y `puede_escribir_en_proyecto` (`app/permisos.py`). Límite por archivo: `config.ARCHIVO_MAX_MB`.

## Alcance
- Tocar: `app/routers/archivos.py` (ruta nueva de importación y árbol de carpetas en la ficha), `app/templates/proyecto.html`, un JS nuevo `app/static/importar.js`,
  `app/static/style.css`, `tests/test_importar.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones (no hace falta una), la subida de a un archivo, el conector.

## Diseño pedido
- En la ficha, por carpeta de primer nivel: "Importar carpeta" con `<input type="file" webkitdirectory multiple>`. El navegador manda **un pedido por archivo**
  (`POST /proyectos/{codigo}/importar`, header `X-CSRF`, campos `carpeta_id` de destino y `ruta` relativa), con barra de progreso y un resumen al final:
  importados, versiones nuevas, iguales (omitidos) y rechazados con motivo.
- El servidor crea las subcarpetas que falten bajo la carpeta de destino, respetando los nombres. Rechaza `..`, rutas absolutas, segmentos vacíos, más de 8 niveles y nombres de más de 120 caracteres.
- **Repetible:** si ya hay un archivo con el mismo nombre en esa carpeta y el mismo SHA-256 en su versión vigente → no hace nada; si el contenido cambió → versión nueva (`origen = 'subida'`).
  Así se puede reimportar una carpeta actualizada o retomar una importación cortada.
- Omite archivos de sistema y bloqueo: `Thumbs.db`, `desktop.ini`, `.DS_Store`, `~$*`, `*.dwl`, `*.dwl2`, `*.tmp`. Los `.bak` sí se importan.
- La ficha muestra el árbol: las subcarpetas debajo de su carpeta, con sus archivos.
- Auditoría por archivo con la acción existente (`archivo.subir`) o `archivo.version` si es versión nueva, con `"importado": true` en el detalle.

## Criterios de aceptación
- [x] CA1 Importar 3 archivos en `Estructura/Cálculo/` y `Estructura/` de "03 Proyecto" crea las dos subcarpetas anidadas y los 3 archivos; la ficha los muestra en el árbol.
- [x] CA2 Reimportar lo mismo no crea nada; cambiar un archivo y reimportar crea la v2 solo de ese.
- [x] CA3 `ruta` con `..`, absoluta o de 9 niveles → 400; un `Thumbs.db` se omite.
- [x] CA4 Aislamiento: otra empresa → 404; cliente o miembro sin permiso de escritura → 403; sin CSRF → 403.
- [x] CA5 Prueba en el navegador con una carpeta de prueba de unos 20 archivos en 3 niveles (sin datos de clientes): progreso, resumen y árbol, con captura en la Bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Mover o renombrar carpetas desde la web, importar desde el conector, mapear nombres de carpetas a la plantilla automáticamente.

## Bitácora del ejecutor
- 2026-12-23 · Control rápido sin salida. Suite local con 387 pruebas aprobadas y 4 omitidas, incluido el control de aislamiento.
- 2026-12-23 · Desde main (8d494d5). Las tres pruebas de `tests/test_importar.py` fallaron antes de implementar la ruta y pasaron después.
- Se conserva la carpeta seleccionada bajo el destino. El límite son ocho carpetas más el nombre. Si hay homónimos y ninguna versión vigente coincide, se devuelve 409 para que el usuario elija el archivo desde la ficha. Los clientes ven solo ramas con archivos compartidos.
- Chromium, demo local, datos sintéticos. Importé 20 archivos en tres niveles bajo 03 Proyecto. Cambié uno y repetí la carga. Hubo una versión nueva, 19 iguales y cero rechazos. Capturas locales de [progreso](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/L011/etapa1/data/progreso.png), [resumen y árbol](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/L011/etapa1/data/arbol.png) y [reimportación](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/L011/etapa1/data/reimportado.png).

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-23). Ida y vuelta con el zip de T-080 sobre una carpeta sintética con nombres difíciles (acentos, NFD de Mac, `#`, `%`, `&`, archivo vacío): los 14 archivos aceptados salen con los mismos bytes y en su lugar; reimportar no duplica. Pantalla probada: progreso, resumen y motivo de los rechazos. No bloquea: la ficha muestra todas las carpetas abiertas (580 KB de página con unos 300 archivos), conviene poder plegarlas; la carpeta importada queda dentro de una de la plantilla. Merge: #131.
