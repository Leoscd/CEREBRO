---
id: T-080
titulo: Bajar el proyecto completo
estado: hecha
rama: codex/T-080-bajar-el-proyecto-completo
creada: 2026-12-17
depende: T-079
pr: '#132'
---

## Objetivo
Un botón en la ficha baja el proyecto entero en un zip, con sus carpetas y la última versión de cada archivo con su nombre real, para abrirlo fuera del sistema.

## Contexto mínimo
- Pedido de Leo (2026-12-17), lote L-011. Hoy el almacén guarda por SHA-256 (`app/services/almacen.py` → `ruta`) y solo se baja de a un archivo
  (`descargar_archivo`, `descargar_version` en `app/routers/archivos.py`).
- Árbol de carpetas: lo arma T-079. Visibilidad: `archivos_visibles_sql` (`app/permisos.py`) ya excluye la papelera y lo que el cliente no puede ver.
- Bitácora: los informes de sesión ya son archivos de la carpeta "Bitácora".

## Alcance
- Tocar: `app/routers/archivos.py` (ruta nueva), `app/templates/proyecto.html` (botón), un servicio nuevo `app/services/exportar.py`, `tests/test_exportar.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones, el almacén.

## Diseño pedido
- `GET /proyectos/{codigo}/exportar.zip` y `?versiones=todas`. El zip lleva `<código> <nombre>/` con el árbol de carpetas y la versión vigente de cada archivo con su nombre.
  Con `versiones=todas`, las anteriores van en `_versiones/<misma ruta>/<nombre>_v<N>.<ext>`.
- Nombres repetidos en una carpeta → `nombre (2).ext`. Caracteres inválidos en Windows se reemplazan por `_`.
- `indice.csv` en la raíz del zip (UTF-8 con BOM, para Excel): ruta, versión, fecha, autor, origen, tamaño y SHA-256.
- El zip se arma en un temporal (ZIP64, sin cargar archivos enteros en memoria) y se entrega como descarga. Si el proyecto supera `config.ARCHIVO_MAX_MB` × 4, responder 413 con un mensaje claro.
- Solo lo que el usuario puede ver: un cliente baja solo lo compartido. Auditoría `proyecto.exportar` con cantidad de archivos y bytes.

## Criterios de aceptación
- [x] CA1 Un proyecto con 3 archivos en 2 carpetas anidadas y uno con v2 → el zip tiene el árbol, la v2 con su nombre y el índice; con `versiones=todas`, también la v1 en `_versiones/`.
- [x] CA2 Dos archivos con el mismo nombre en una carpeta → `nombre.ext` y `nombre (2).ext`; un archivo en la papelera no aparece.
- [x] CA3 Un cliente con un solo archivo compartido baja solo ese; otra empresa → 404.
- [x] CA4 El zip se abre con el Explorador de Windows (registro en la Bitácora) y el índice se abre en Excel con tildes correctas.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Exportar varios proyectos juntos, programar exportaciones, subir el zip a otro servicio.

## Bitácora del ejecutor
- 2026-12-23 · Control rápido sin salida. Suite local con 389 pruebas aprobadas y 4 omitidas, incluido el control de aislamiento.
- 2026-12-23 · Desde la rama de T-079. Las dos pruebas de `tests/test_exportar.py` fallaron antes de implementar la descarga y pasaron después. El límite y la auditoría cuentan cada versión incluida y sus bytes sin comprimir. Se reservan indice.csv y _versiones en la raíz y se resuelven colisiones sin distinguir mayúsculas.
- Chromium, demo sintética. Descargué [vigentes.zip](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/L011/exportar/data/vigentes.zip) e [historial.zip](D:/APLICACIONES/GESTION-SISTEMATICA-PROYECTOS/.harness-runs/L011/exportar/data/historial.zip). Comprobé la integridad de las dos descargas y el contenido de v2 y v1. El Explorador de Windows (Shell.Application) abrió el histórico, enumeró 18 archivos en Estructura/Cálculo/Hormigón y extrajo indice.csv.
- Excel de escritorio abrió el CSV extraído en solo lectura. Leí 22 filas y 7 columnas con «Versión», «Tamaño (bytes)» y «03 Proyecto/Estructura/Cálculo/Hormigón/Sección 02.txt». El índice usa UTF-8 con BOM y separador punto y coma.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-23), después de un CAMBIOS. El zip se armaba en `/tmp`, que en producción es RAM (H-019); ahora va al volumen del almacén, con una prueba que falla si se deshace. Ida y vuelta con la importación de T-079: mismos bytes y mismas carpetas. El cliente baja solo lo compartido y otra empresa recibe 404. No bloquea: el zip se arma entero antes de empezar a bajar, así que un proyecto de varios GB tarda en arrancar. Merge: #132.
