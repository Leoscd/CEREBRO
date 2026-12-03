---
id: T-057
titulo: Cierre de sesión con informe y versiones
estado: hecha
rama: codex/T-057-cierre-de-sesion-con-informe-y-versiones
creada: 2026-12-02
depende: T-056
pr: #88
---

## Objetivo
Cuando termina una sesión de trabajo, el trabajo queda documentado en el gestor sin que nadie lo cargue a mano: los archivos
de salida suben como versiones nuevas, el informe de la sesión queda en PDF en la carpeta "Bitácora", aparece en la bitácora
del proyecto y en la búsqueda, y las lecciones propuestas esperan la aprobación del admin.

## Contexto mínimo
- Plan → "Cierre de sesión (documentar el trabajo)", puntos 1 a 6, y el `outputSchema`.
- Esquema ya probado en S0: `spikes/s0-codex/informe.schema.json`.
- T-056: `sesiones_trabajo`, manejador de `sesion_fin`, `dispositivo_actual` (T-054).
- Versiones: `app/routers/archivos.py` → `_registrar_version` (T-042) y `_crear_version`; `origen='sesion'` ya existe en `versiones_archivo` (migración 0002).
- PDF y carpeta Bitácora: `app/services/pdf_parte.py` (fpdf2) y `app/services/partes.py` → `archivar_adjunto`. Bitácora: `app/services/bitacora.py`.
- Biblioteca: `biblioteca_documentos` con estado `borrador` (migración 0004) y `app/routers/admin.py` (aprobar/retirar).
- Redes (opcional): `app/services/redes/contenidos.py` y `permite_difusion`.

## Alcance
- Tocar: `app/sesiones/esquema_informe.json` (copia del de S0), `app/services/sesiones.py`, `app/services/cierre_sesion.py` (nuevo), `app/routers/conector.py`
  (`POST /conector/sesiones/{id}/archivos`), `app/routers/archivos.py` (solo si hace falta exponer `_registrar_version` como función de servicio),
  `app/worker.py` (job `sesion.cierre` si el PDF y el indexado van en segundo plano), `app/templates/sesiones/`, `tests/test_cierre_sesion.py` (nuevo).
- No tocar: `app/permisos.py`, migraciones existentes (si hace falta, migración `0023`), `scripts/checks/**`.
- **Excepción de CSRF:** `POST /conector/sesiones/{id}/archivos` se autentica con el token del dispositivo. El auditor ya dejó `conector.py:subir_archivo_sesion` en `post_sin_csrf.txt`.

## Diseño pedido
- `POST /conector/sesiones/{id}/archivos` (multipart, `dispositivo_actual`): solo para una sesión de **ese** dispositivo, en estado activo; mismo tope de tamaño
  que las subidas; con `archivo_id` destino (debe ser del proyecto de la sesión) → versión nueva `origen='sesion'`; sin destino → archivo nuevo en la carpeta
  "Salidas de sesión". Devuelve `{archivo_id, version_id}`. Encola lo mismo que una subida (analizar, vista, indexar).
- `sesion_fin` (por el WebSocket): valida `informe` contra el esquema (inválido → sesión `fallida` con el motivo); cada `archivos_salida[].ruta` tiene que
  corresponder a un archivo ya subido en esa sesión (si no, se lista como "no subido" en el informe, no se inventa).
- Cierre (en la transacción o en un job): informe markdown → PDF en "Bitácora" (versión `origen='sesion'`), entrada en la bitácora del proyecto, tokens en la sesión,
  `lecciones_propuestas` → `biblioteca_documentos` en estado `borrador` (tipo lección, con la sesión de origen), y si el proyecto tiene `permite_difusion` y
  hay PNG de salida, un contenido de redes **borrador** con esas imágenes. Auditoría `sesion.cerrada`.
- El panel de la sesión muestra el informe, los archivos subidos con enlace y las lecciones propuestas.

## Criterios de aceptación
- [ ] CA1 Con el conector falso: sube un PDF y un PNG, manda `sesion_fin` con un informe válido → dos versiones `origen='sesion'`, PDF del informe en "Bitácora",
  entrada en la bitácora, una lección `borrador` en la biblioteca y (con difusión) un contenido de redes borrador.
- [ ] CA2 Informe inválido → sesión `fallida` con el motivo; no se crean versiones nuevas por el cierre.
- [ ] CA3 Subir a una sesión de otro dispositivo, terminada, o con `archivo_id` de otro proyecto → 404/409 y nada cambia.
- [ ] CA4 Sin difusión → no se crea contenido de redes; la búsqueda encuentra el texto del informe solo para miembros del proyecto.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Cómputo → ítems de presupuesto (etapa 3). Actualizar avance de tareas del cronograma (después). La app de la PC (etapa 2).

## Bitácora del ejecutor

- 2026-12-02 · La migración 0023 liga cada ruta informada a una versión subida por la misma sesión, y deja una referencia de origen en las lecciones. Un reintento de la misma salida conserva los IDs.
- El cierre valida el esquema de S0 con el validador JSON ya instalado. Guarda el informe como PDF privado y encola el análisis y el indexado. El borrador de redes requiere difusión habilitada y un PNG disponible del proyecto.
- Se verificaron el PDF, la búsqueda con aislamiento entre empresas y usuarios, el límite de subida y el rechazo de informes inválidos con un conector falso.
- 2026-12-03 · Leo autorizó el ajuste de `app/services/bitacora.py` limitado a mostrar la sesión cerrada con enlace a su informe.

> si te autorizo, continua

- La bitácora muestra la fecha local de cierre calculada con el conversor de la aplicación y enlaza la primera versión del informe en PDF.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-03). Subidas atadas a sesión, dispositivo y proyecto con reintento idempotente; informe validado contra el esquema de S0 (inválido → fallida); cierre en transacción: PDF en Bitácora, bitácora, lecciones en borrador y redes solo con difusión. `bitacora.py` con autorización citada. Usaba `jsonschema` sin declararlo (llegaba por `mcp`): el auditor lo fijó en requirements.txt. Merge: #88.
