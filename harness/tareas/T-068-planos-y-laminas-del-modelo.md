---
id: T-068
titulo: Planos y láminas del modelo
estado: hecha
rama: codex/T-068-planos-y-laminas-del-modelo
creada: 2026-12-07
depende: T-067
pr: '#122'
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
- [x] CA1 Un IFC de dos pisos muestra dos plantas en el modo Plano del modelo (registro en la Bitácora).
- [x] CA2 Asociar dos PDF como láminas de un modelo → aparecen en el modo Láminas en orden; un PDF de otro proyecto → 400.
- [x] CA3 Aislamiento: otra empresa o cliente sin acceso → 404 al listar o asociar láminas.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Generar las láminas desde el RVT (T-069).

## Bitácora del ejecutor

- 2026-12-16. Rama creada como continuación del PR #121. La asociación pertenece a la versión del modelo. El PDF sigue siendo un archivo del mismo proyecto con su propia visibilidad y versión vigente. La migración nueva es `0025_laminas_modelo.sql`.

- 2026-12-16. En Chromium sobre el gestor local, `dos-pisos-mm.ifc` mostró Planta baja y Piso 01 desde la misma ficha. Se verificó el corte de 1,20 m, se ajustó a 1,50 m, se acercó con la rueda y se midieron dos puntos interiores del muro de arriba a 3,78 m. Capturas `01-planta-baja.png`, `02-planta-alta-150.png` y `05-planta-medicion.png` en `data/t068-evidencia/` del checkout principal. [Guía del trazado de secciones](https://docs.thatopen.com/Tutorials/Components/Front/ClipStyler/)

- 2026-12-16. Se asociaron dos PDF sintéticos en orden inverso. La lista mostró A-2 antes de A-10, se abrieron las dos láminas y se volvió al modelo sin recargar. Capturas `03-lamina-planta.png` y `04-lamina-corte.png`. Los tests cubren CSRF, auditoría, reintentos, versión vigente, el PDF de otro proyecto y la visibilidad del modelo y de cada lámina.

- 2026-12-16. Pasaron los sensores rápidos, la suite completa y la doble reconstrucción del bundle. Se abrió el PR #122 contra la rama de T-067.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-17). Plantas por piso con altura de corte y medición; láminas atadas a la versión del modelo con claves compuestas que impiden un PDF de otro proyecto o empresa; asociar exige permiso de escritura, CSRF y auditoría; el cliente solo ve las láminas que también puede ver. Migración 0025 sellada. Merge: #122.
