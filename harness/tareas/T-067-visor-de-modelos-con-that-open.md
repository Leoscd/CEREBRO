---
id: T-067
titulo: Visor de modelos con That Open
estado: hecha
rama: codex/T-067-visor-de-modelos-con-that-open
creada: 2026-12-07
depende: T-066
pr: '#121'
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
- [x] CA1 La ficha de un IFC carga el bundle local de `modelo` (sin CDN) y expone los controles Corte, Piso, Medir y Propiedades (prueba sobre el HTML).
- [x] CA2 Prueba de navegador registrada en la Bitácora con un IFC de prueba de dos pisos: aislar piso, cortar, tocar un muro y ver sus cantidades (capturas).
- [x] CA4 Con dos sesiones seguidas en la misma pantalla, "Interrumpir" hace un solo POST, a la segunda, y no muestra error (en la Bitácora).
- [x] CA3 GLB/OBJ/STL siguen con el visor actual.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Editar el modelo desde el navegador (los cambios se hacen en Revit por sesión de trabajo).

## Bitácora del ejecutor

- 2026-12-16. Rama creada desde `origin/main` (`5dd8b93`), con T-065 y T-066 integradas y la etapa 2 habilitada. El worker de `docker-compose.yml` usa la imagen de la aplicación. Su `Dockerfile` parte de `python:3.12-slim` e instala requisitos Python. La imagen no incluye Node ni el conversor de IFC a `.frag`. Se activa la parada prevista para resolver la conversión de archivos de más de 20 MB dentro del proceso aislado de T-043.

- 2026-12-16. Autorización de Leo para reanudar T-067:

  > Sí, autorizo agregar Node a la imagen del worker e integrar el conversor al proceso aislado de T-043. Dejalo textual y con fecha en la Bitácora y seguí con el lote.

- 2026-12-16. El IFC4 sintético `dos-pisos-mm.ifc` se subió al gestor de prueba y se verificó en Chromium. Se aisló Piso 01 y se probaron ambos planos de corte. La ficha del muro Este mostró ladrillo hueco, longitud de 4.000 mm, espesor de 150 mm, área lateral neta de 11,2 m² y volumen neto de 1,68 m³. Las capturas `01-modelo-dos-pisos.png`, `02-modelo-piso-01.png`, `03-modelo-corte-vertical.png`, `03b-modelo-corte-horizontal.png` y `04-modelo-propiedades.png` quedaron en `data/t067-evidencia/` del checkout principal. El visor no hizo peticiones externas.

- 2026-12-16. El panel real con dos sesiones simuladas emitió un solo POST a la segunda y no mostró error. Captura `05-sesion-segunda-interrumpe.png`. El worker procesó una variante sintética de 21.575.596 bytes y Chromium cargó `vista.frag`. Captura `08-modelo-frag.png`. En Linux, Node 22.18 convirtió el IFC con el límite virtual de 2 GiB de T-043 al configurar los flags de WebAssembly y del heap. El IFC fuente sigue disponible cuando la versión no tiene un fragmento.

- 2026-12-16. El visor mostró un área de cara de 11,20 m² y una distancia de 2,03 m entre dos puntos marcados sobre el muro. Evidencia `06-modelo-area.png` y `07-modelo-distancia.png`.

- 2026-12-16. Pasaron `scripts.checks.fast`, `pytest -q` con aislamiento y `scripts.verificar_bundle`, con dos builds idénticos.

- 2026-12-16. La primera prueba de humo de Compose encontró que el contexto temporal omitía los tres archivos de entrada del conversor. Se agregó su copia a `scripts/probar_compose.sh` para que la prueba construya la misma imagen.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-17). Visor IFC local con pisos, cortes, medición y propiedades (capturas de Codex revisadas); `.frag` para IFC de más de 20 MB en el proceso aislado, con tope de tiempo y memoria en Linux y vuelta al IFC si falla; el fragmento sigue la visibilidad del archivo (404 a ajenos). Arreglo heredado de "Interrumpir" hecho. No bloquea: `app/static/vendor/web-ifc/` quedó sin uso; en Windows el conversor corre sin tope de memoria. Merge: #121.
