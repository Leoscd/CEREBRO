---
id: T-065
titulo: Bundle reproducible de frontend
estado: hecha
rama: codex/T-065-bundle-reproducible-de-frontend
creada: 2026-12-07
depende: —
pr: #117
---

## Objetivo
Poder usar librerías de visores que necesitan empaquetarse (That Open, el visor CAD) sin perder la garantía de H-009: lo que sirve el
gestor tiene que salir, byte a byte, de paquetes de npm fijados y de un build que CI puede repetir.

## Contexto mínimo
- Decisión de Leo (2026-12-07, maqueta aprobada): visores v2 con That Open para modelos y un visor CAD interactivo. En L-005 se evitó el bundle por H-009.
- Hoy: `scripts/verificar_vendor.py` compara `app/static/vendor/*/ORIGEN.json` contra tarballs de npm.
- CI: el auditor ya agregó en `.github/workflows/ci.yml` `setup-node@v4` (Node 22) y el paso `python -m scripts.verificar_bundle`, que corre solo si existe `frontend-vendor/package-lock.json`.

## Alcance
- Tocar: `frontend-vendor/` (nuevo: `package.json`, `package-lock.json`, `build.mjs`, `entradas/*.js`, `README.md`), `app/static/bundles/` (nuevo, salida del build),
  `scripts/verificar_bundle.py` (nuevo), `tests/test_verificar_bundle.py` (nuevo), `.gitattributes` solo si hace falta `-text` para la salida (pedilo en la Bitácora: lo agrega el auditor).
- No tocar: `app/static/vendor/**` (sigue igual), `.github/`.
- **Permiso de descarga** (npm, con versión exacta en el lock): `esbuild`, `three`, `@thatopen/components`, `@thatopen/components-front`, `@thatopen/fragments`,
  `web-ifc`, `dxf-viewer` y sus dependencias. Nada más sin pedir permiso. Licencias: MIT, MPL-2.0, Apache-2.0, ISC o Zlib
  (ISC y Zlib autorizadas por Leo el 2026-12-14, cita en el lote L-010). `jszip` (MIT o GPL, a elección) se usa bajo **MIT** y así figura en el
  manifiesto. Cualquier otra licencia, incluida una versión nueva de un paquete que la haya cambiado: pará y reportá.

## Diseño pedido
- `frontend-vendor/build.mjs`: esbuild con configuración fija (sin fechas, sin rutas absolutas en la salida, `legalComments: "linked"`), una entrada por visor
  (`modelo.js`, `cad.js`), salida en `app/static/bundles/<nombre>/` con un `MANIFIESTO.json` (versión de cada paquete y SHA-256 de cada archivo generado) y las licencias.
- `scripts/verificar_bundle.py`: `npm ci --ignore-scripts` en una copia temporal de `frontend-vendor/`, corre `build.mjs` y compara byte a byte con `app/static/bundles/`.
  Cualquier diferencia → falla con el archivo distinto. Las entradas pueden ser mínimas en esta tarea (importar y exponer las clases); los visores reales son T-067 y T-071.
- Los WASM que necesita web-ifc se copian del paquete al bundle y se verifican igual.

## Criterios de aceptación
- [ ] CA1 `python -m scripts.verificar_bundle` pasa en CI y en la PC con Node 22.
- [ ] CA2 Cambiar un byte de un archivo de `app/static/bundles/` hace fallar la verificación (prueba con una copia temporal).
- [ ] CA3 El build corrido dos veces seguidas da los mismos bytes.
- [ ] CA4 `MANIFIESTO.json` lista versión y licencia de cada paquete (directo o indirecto) y la verificación falla si alguna no está en la lista permitida.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Los visores en sí (T-067, T-071).

## Bitácora del ejecutor

- 2026-12-09. Se resolvió un lock de metadatos sin instalar código. El árbol incluye `earcut`, `inherits` y `lru-cache` (ISC), `pako` (MIT y Zlib) y `jszip` (MIT o GPL, con elección MIT). Se pidió autorización para las excepciones transitivas. T-066 depende de esta decisión.

- 2026-12-09. Leo decidió conservar la lista de licencias del lote.

  > Mantener la lista actual

  `earcut` es ISC tanto en la versión 3.0.0 como en la versión resuelta del lock. Lo declaran versiones de `@thatopen/components-front` de las series 2 y 3 y también `@thatopen/fragments` 3.4.0. El bundle queda detenido en la barrera de licencias.

- 2026-12-13. Se contrastaron las versiones estables publicadas en npm. Las 83 versiones 2.x de `@thatopen/components-front` declaran `earcut`. Las 14 de la serie 3.x que omiten esa dependencia directa requieren `@thatopen/fragments` 3.1.x o 3.2.x. Las 21 versiones estables de esas dos líneas incluyen dependencias fuera de la lista. La única versión 1.x, 1.5.0, contiene solo `package.json` y carece de su punto de entrada. Sigue vigente la decisión de licencias y queda bloqueada la etapa 1.

- 2026-12-14. Leo autorizó ISC y Zlib en L-010: «Sí, sumalas». Sustituye la decisión del 09/12. jszip bajo MIT y ambas licencias de pako.
- 2026-12-16. Leo: «Ejecutá el lote harness/lotes/L-010-visores-v2.md. El freno de licencias de T-065 está resuelto en main: traé main a tu rama y seguí.» Integrado main a1f5d17. Node 22.14.0, npm 10.9.2. Dos compilaciones idénticas, comparación byte a byte y prueba de alteración temporal. Sin CDN. El import opcional de potree-core queda eliminado por esbuild y se rechazan imports residuales.
- Solicitud al auditor: agregar `app/static/bundles/** -text` en .gitattributes para checkouts nuevos con autocrlf=true. Hasta entonces usar checkout LF. No se tocó ese archivo. Ver README para atribuciones y actualización.

## Dictamen del auditor

DICTAMEN: APROBAR (Claude, 2026-12-16). El CI rearma el bundle desde el lock dos veces y lo compara byte a byte; la lista de licencias se verifica contra todo el árbol; todo sale del registro de npm con integridad. `app/static/bundles/** -text` agregado en #119. Merge: #117.
