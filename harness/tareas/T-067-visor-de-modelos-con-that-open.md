---
id: T-067
titulo: Visor de modelos con That Open
estado: lista
rama: codex/T-067-visor-de-modelos-con-that-open
creada: 2026-12-07
depende: T-066
pr:
---

## Objetivo
Los modelos IFC se ven con un visor 3D profesional: navegar, cortar con planos de sección, aislar un piso, medir y **tocar un elemento para ver su
tipo, material, medidas y cantidades**.

## Contexto mínimo
- Maqueta (2026-12-07), modo **Modelo**: barra con 3D, Corte, Piso ▾, Medir, Planos y láminas; ficha flotante del elemento seleccionado.
- Bundle: T-065 (`frontend-vendor/entradas/modelo.js` → `app/static/bundles/modelo/`). Plan: `docs/PLAN.md` → "Visores", fila IFC (That Open Engine).
- Resumen del servidor ya existente: `derivados.meta.ifc` (T-039: pisos, conteos, cantidades base).
- Hoy el IFC se ve con Online3DViewer (`archivo.js` → `iniciarModelo3d`); GLB/OBJ/STL siguen con o3dv.

## Alcance
- Tocar: `frontend-vendor/entradas/modelo.js` y su salida, `app/static/archivo.js` (modo Modelo), `app/templates/archivo.html`, `app/static/style.css`, `app/static/sesion.js` (solo el arreglo heredado), `tests/test_visor.py`.
- No tocar: `app/static/vendor/o3dv/**` (sigue para GLB/OBJ/STL), `app/services/ifc.py`.

## Diseño pedido
- That Open (`@thatopen/components` + `components-front`): cargar el IFC desde `/archivos/{id}/contenido` (o un `.frag` derivado si existe, ver abajo), cámara orbital, encuadrar.
- **Corte**: planos de sección arrastrables (al menos uno horizontal y uno vertical). **Piso**: lista de `IfcBuildingStorey`; elegir uno aísla sus elementos.
- **Click → propiedades**: ficha con clase, tipo, material, Psets y Qto del elemento (nombres en castellano para los Qto conocidos, como la tabla de T-039).
- **Medir**: distancia entre dos puntos y área de una cara.
- Rendimiento: si el IFC pesa más de 20 MB, el worker genera un `.frag` (con `@thatopen/fragments` en Node, dentro del proceso aislado de T-043) y el visor lo usa; si no hay Node en el worker,
  pará y reportá antes de agregarlo a la imagen.

- **Arreglo heredado de T-066** (auditoría del 2026-12-16): `iniciarSesion` en `sesion.js` agrega un `click` nuevo a "Interrumpir" en cada sesión.
  Si se lanza una segunda sesión sin recargar, interrumpir también le pega a la primera (409) y muestra "La sesión ya no está activa en la PC."
  aunque la interrupción salió bien. Tiene que quedar un solo manejador, el de la sesión actual.

## Criterios de aceptación
- [ ] CA1 La ficha de un IFC carga el bundle local de `modelo` (sin CDN) y expone los controles Corte, Piso, Medir y Propiedades (prueba sobre el HTML).
- [ ] CA2 Prueba de navegador registrada en la Bitácora con un IFC de prueba de dos pisos: aislar piso, cortar, tocar un muro y ver sus cantidades (capturas).
- [ ] CA4 Con dos sesiones seguidas en la misma pantalla, "Interrumpir" hace un solo POST, a la segunda, y no muestra error (en la Bitácora).
- [ ] CA3 GLB/OBJ/STL siguen con el visor actual.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Editar el modelo desde el navegador (los cambios se hacen en Revit por sesión de trabajo).

## Bitácora del ejecutor

## Dictamen del auditor
