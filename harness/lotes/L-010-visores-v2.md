---
id: L-010
titulo: M6 — Visores v2 y pantalla única
hito: M6
estado: abierto
etapa_activa: 4        # etapa 1 el 2026-12-16 (#117, #118); etapa 2 el 2026-12-17 (#121-#123); etapa 3 habilitada por Leo el 2026-12-17 y mergeada el 2026-12-18 (#125, #127; T-084 el 2026-12-23, #129); etapa 4 habilitada por Leo el 2026-12-23
---

# Lote L-010 · Visores v2 y pantalla única

Base: la maqueta aprobada por Leo el 2026-12-07 (`docs/diseno/PANTALLA-UNICA.md` y `docs/diseno/maqueta-pantalla-unica.png`, referencia obligatoria para todos los visores) (visor grande + panel con IA, Sesión, Comentarios y Versiones; modos Modelo, Plano, PDF y Láminas).
Pedidos de Leo: modelos 3D con cortes, pisos y propiedades al tocar; planos y láminas del modelo; DWG directo con capas, medir y comentar;
PDF anotable y comparar versiones; todo en una sola pantalla y con un diseño profesional.

Codex: ejecutá las tareas de la etapa activa con la skill `.agents/skills/ejecutar-tarea/SKILL.md` ("Modo lote").

Reglas del lote:
- Cada etapa es una cadena: la primera tarea sale de `main`; cada una de las siguientes sale de la rama de la anterior, con PR contra esa rama.
- Librerías de terceros: **solo** por `frontend-vendor/` (npm con lock y build verificado en CI, T-065) o `app/static/vendor/` (copia exacta de npm). Nunca CDN.
  Licencias MIT, MPL-2.0, Apache-2.0, ISC o Zlib, también en las dependencias indirectas. Si un paquete ofrece varias a elección, se usa la
  permitida y se anota cuál (`jszip`: MIT). Otra licencia → pará y preguntá. GPL y AGPL siguen prohibidas en el bundle.
  Autorización de Leo (2026-12-14), a "¿Sumo ISC y Zlib a las licencias permitidas para destrabar los visores?": "Sí, sumalas".
  Reemplaza su decisión del 2026-12-09 ("Mantener la lista actual"). LibreDWG (GPL) solo como programa aparte en el servidor (T-070).
- Permisos de descarga: los paquetes de npm que lista T-065, `pdfjs-dist` en la versión ya vendorizada y LibreDWG desde el paquete de Debian (T-070). Nada más sin preguntar.
- Toda autorización de Leo que cambie el alcance se copia **textual y con fecha** en la Bitácora; si no la tenés escrita, pará y preguntá.
- Cada visor nuevo se prueba en el navegador con archivos de prueba propios (sin datos de clientes) y se deja la evidencia en la Bitácora.

## Etapa 1 — base (solo si `etapa_activa: 1`)
| Orden | Tarea | Depende de |
|---|---|---|
| 1 | `harness/tareas/T-065-bundle-reproducible-de-frontend.md` | — (sale de `main`) |
| 2 | `harness/tareas/T-066-pantalla-unica-del-archivo.md` | T-065 |

**PARADA 1:** PRs de T-065 y T-066 con CI en verde → pará y reportá (Leo revisa la pantalla antes de seguir).

## Etapa 2 — modelos (solo si `etapa_activa: 2`)
| Orden | Tarea | Depende de |
|---|---|---|
| 3 | `harness/tareas/T-067-visor-de-modelos-con-that-open.md` | — (etapa 1 en `main`) |
| 4 | `harness/tareas/T-068-planos-y-laminas-del-modelo.md` | T-067 |
| 5 | `harness/tareas/T-069-vista-del-rvt-generada-en-la-pc.md` | T-068 (PARADA: Revit con una copia) |

## Etapa 3 — planos CAD (solo si `etapa_activa: 3`)
| Orden | Tarea | Depende de |
|---|---|---|
| 6 | `harness/tareas/T-070-dwg-directo-convertido-en-el-servidor.md` | — (etapa 2 en `main`) |
| 7 | `harness/tareas/T-071-visor-cad-interactivo.md` | T-070 |
| 7b | `harness/tareas/T-084-unidades-reales-al-medir-planos.md` | — (sale de `main`; agregada por la auditoría de T-071) |

## Etapa 4 — colaboración (solo si `etapa_activa: 4`)
| Orden | Tarea | Depende de |
|---|---|---|
| 8 | `harness/tareas/T-072-comentarios-y-marcas-en-los-visores.md` | — (etapa 3 en `main`) |
| 9 | `harness/tareas/T-085-marcas-en-planos-y-modelos.md` | T-072 |
| 10 | `harness/tareas/T-073-pdf-con-anotaciones-y-comparar-versiones.md` | T-085 |
| 11 | `harness/tareas/T-086-comparar-imagenes-y-planos.md` | T-073 |

T-085 y T-086 salen de partir T-072 y T-073 para que cada PR se pueda revisar (2026-12-23). No suman librerías.

**PARADA 4:** PRs de T-072, T-085, T-073 y T-086 con CI en verde → pará y reportá (Leo prueba comentar y comparar).

## Cuándo parar antes
- CI rojo que no lográs arreglar en 3 intentos.
- Una librería necesaria es GPL/AGPL, no está en npm o no se puede fijar su versión.
- El build no da los mismos bytes dos veces seguidas.
- Una tarea pide tocar algo de su "No tocar" o un archivo protegido.
- El auditor dejó **CAMBIOS** en un PR: resolvelos primero y traé el arreglo a las ramas siguientes con `git merge`.
