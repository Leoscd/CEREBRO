---
id: T-080
titulo: Bajar el proyecto completo
estado: lista
rama: codex/T-080-bajar-el-proyecto-completo
creada: 2026-12-17
depende: T-079
pr:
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
- [ ] CA1 Un proyecto con 3 archivos en 2 carpetas anidadas y uno con v2 → el zip tiene el árbol, la v2 con su nombre y el índice; con `versiones=todas`, también la v1 en `_versiones/`.
- [ ] CA2 Dos archivos con el mismo nombre en una carpeta → `nombre.ext` y `nombre (2).ext`; un archivo en la papelera no aparece.
- [ ] CA3 Un cliente con un solo archivo compartido baja solo ese; otra empresa → 404.
- [ ] CA4 El zip se abre con el Explorador de Windows (registro en la Bitácora) y el índice se abre en Excel con tildes correctas.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Exportar varios proyectos juntos, programar exportaciones, subir el zip a otro servicio.

## Bitácora del ejecutor

## Dictamen del auditor
