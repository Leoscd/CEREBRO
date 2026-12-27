---
id: T-085
titulo: Marcas en planos y modelos
estado: hecha
rama: codex/T-085-marcas-en-planos-y-modelos
creada: 2026-12-23
depende: T-072
pr: '#140'
---

## Objetivo
Marcar un punto de un plano DXF/DWG o de un modelo IFC/RVT y comentarlo, con la marca siempre pegada a ese punto aunque se mueva la vista.

## Contexto mínimo
- Comentarios, anclas `plano` y `modelo` y pestaña: T-072 (`app/static/comentarios.js`).
- Fuentes: `frontend-vendor/entradas/cad.js` y `modelo.js`. Los bundles de `app/static/bundles/` se regeneran según `frontend-vendor/README.md`.
- CAD: `abrirCad(panel)` hoy no devuelve nada. `prepararMedicion` ya convierte entre pantalla y escena (`CanvasToSceneCoord`, `SceneToCanvasCoord`), engancha vértices y redibuja
  con `viewChanged` y `resized`. La escena está corrida: **coordenada del dibujo = escena + `visor.GetOrigin()`**.
- Modelo: `abrirIfc` devuelve `{pisos, mostrarPlantas}`. El clic de medir ya obtiene el punto con `rayos.castRay`. El mismo modelo puede abrirse desde `.frag` o desde el IFC.
- Respaldo SVG del plano: `iniciarCad` → `mostrarRespaldo` en `archivo.js` (dibujos de más de 25 MiB o sin WebGL).

## Alcance
- Tocar: `frontend-vendor/entradas/cad.js`, `frontend-vendor/entradas/modelo.js`, `app/static/bundles/cad/` y `app/static/bundles/modelo/` (solo regenerados), `app/static/archivo.js`,
  `app/static/comentarios.js`, `app/templates/archivo.html`, `app/static/style.css`, `tests/test_comentarios.py`, `tests/test_visor.py`.
- No tocar: `package.json` y su lock (sin dependencias nuevas), migraciones, `app/routers/`, `app/services/`.

## Diseño pedido
- Los dos visores ofrecen lo mismo a `comentarios.js`: elegir un punto, mostrar una lista de marcas, ir a una marca y avisar cuando se toca una.
- Marcas como elementos HTML sobre el lienzo, con número, en ámbar y accesibles con teclado. Se reubican cuando cambia la cámara, sin pedir nada al servidor.
- **Plano:** guardar coordenadas del dibujo, no de la escena. Usa el mismo enganche que Medir. No depende de la unidad elegida ni de las capas visibles.
- **Modelo:** guardar el punto en coordenadas propias del modelo y el GlobalId del elemento si se obtiene. Ir a la marca encuadra el punto. En modo Plano y con un corte activo, la marca
  se muestra solo si su punto queda del lado visible.
- Marcar y Medir se excluyen: activar uno apaga el otro. Arrastrar no crea marcas (misma tolerancia que Medir).
- En el respaldo SVG y en los modelos que no son IFC/RVT no se puede marcar: el botón no aparece y los comentarios con ancla se ven en la lista con "Abrí el plano interactivo para ver la marca".

## Criterios de aceptación
- [x] CA1 Plano de prueba con origen lejano (por ejemplo, x = 500.000): el ancla guardada coincide con la coordenada del vértice elegido y la marca vuelve al mismo lugar al recargar.
- [x] CA2 La marca queda pegada al punto con zoom, movimiento, cambio de tamaño y Encuadrar.
- [x] CA3 Modelo IFC de prueba: una marca creada con la vista `.frag` aparece en el mismo punto al abrirlo desde el IFC, y al revés.
- [x] CA4 Medir sigue funcionando igual en los dos visores, y no queda activo junto con Marcar.
- [x] CA5 Con el respaldo SVG no hay botón Marcar y la lista sigue disponible.
- [x] CA6 `python -m scripts.verificar_bundle` pasa.
- [x] CA2 a CA5 probados en el navegador con archivos propios, con la evidencia en la bitácora.
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Marcas en láminas asociadas, dibujar nubes o flechas, exportar a BCF.

## Bitácora del ejecutor
2026-12-24

Coordenadas de dibujo para CAD y puntos locales con GlobalId cuando está disponible para IFC/RVT. Las marcas siguen la cámara y los cortes. Marcar y Medir se desactivan mutuamente. Regeneré los bundles CAD y modelo con el lock existente.

Chromium con DXF e IFC propios. Enganche en (500000, 0), desvío de 0 px al recargar, ampliar y encuadrar a 1.300 px. Arrastre de 42 × 29 px con igual desplazamiento de la marca. Las dos marcas IFC se proyectaron en (439, 319) y (482, 319) tanto con .frag como al forzar 404 en vista.frag. El corte horizontal y la planta ocultaron los puntos fuera de vista. Medí entre dos puntos en ambos visores (1,791 m en CAD) y alterné Medir y Marcar. Simulé 30 MB en data-bytes para verificar el respaldo SVG con la lista y sin Marcar. Capturas locales en `.harness-runs/L010/t85/data/` (plano, fragmento, ifc, planta, respaldo y medir-*).

Pruebas en verde. 400 pruebas aprobadas y 4 omitidas. Incluye tests/test_permisos.py. Sensores locales sin errores. python -m scripts.verificar_bundle produjo los mismos bytes en ambas compilaciones.

Revisar las transformaciones entre escena y dibujo o modelo, y los cortes. El respaldo se forzó en el navegador.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-24). Bloqueantes: ninguno. Revisé las conversiones entre escena, dibujo y modelo, los cortes y la exclusión con Medir. Las huellas de los bundles
coinciden con el manifiesto. Miré la captura del modelo; los demás ensayos en el navegador los tomé de la bitácora. Merge: #140.
