---
id: T-068
titulo: Planos y láminas del modelo
estado: lista
rama: codex/T-068-planos-y-laminas-del-modelo
creada: 2026-12-07
depende: T-067
pr:
---

## Objetivo
Desde el visor del modelo se pueden recorrer las **plantas por piso** generadas del IFC y las **láminas** exportadas de Revit (PDF), sin salir de la pantalla.

## Contexto mínimo
- Maqueta (2026-12-07): botón "Planos y láminas" en el modo Modelo; modo **Láminas** en el selector.
- T-067 (visor That Open). That Open trae generación de vistas en planta a partir de los pisos del IFC.
- Láminas: PDF subidos por sesión (T-057, `sesion_archivos`) o a mano; T-069 las genera desde el RVT.

## Alcance
- Tocar: `frontend-vendor/entradas/modelo.js` y su salida, `app/static/archivo.js`, `app/routers/archivos.py` (asociar láminas al modelo), `app/db/migraciones/0025_laminas_modelo.sql` (nueva, si hace falta),
  `app/templates/archivo.html`, `tests/test_laminas_modelo.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones existentes.

## Diseño pedido
- **Plantas**: una vista 2D por piso del IFC (corte a altura configurable, 1,20 m por defecto), con zoom y medición.
- **Láminas**: un archivo modelo (IFC o RVT) puede tener láminas asociadas (PDF del mismo proyecto); la asociación la hace el cierre de una sesión de exportación (T-069) o el usuario a mano.
  El modo Láminas las muestra con el visor PDF existente y una lista lateral por número y nombre de lámina.
- Asociar a mano: solo con `puede_escribir_en_proyecto`, CSRF y auditoría; el PDF tiene que ser del mismo proyecto.

## Criterios de aceptación
- [ ] CA1 Un IFC de dos pisos muestra dos plantas en el modo Plano del modelo (registro en la Bitácora).
- [ ] CA2 Asociar dos PDF como láminas de un modelo → aparecen en el modo Láminas en orden; un PDF de otro proyecto → 400.
- [ ] CA3 Aislamiento: otra empresa o cliente sin acceso → 404 al listar o asociar láminas.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Generar las láminas desde el RVT (T-069).

## Bitácora del ejecutor

## Dictamen del auditor
