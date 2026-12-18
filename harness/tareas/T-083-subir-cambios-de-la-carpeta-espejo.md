---
id: T-083
titulo: Subir cambios de la carpeta espejo
estado: lista
rama: codex/T-083-subir-cambios-de-la-carpeta-espejo
creada: 2026-12-17
depende: T-082
pr:
---

## Objetivo
Si alguien trabaja un archivo directamente en la carpeta espejo (lo abre en AutoCAD, lo edita y guarda), poder subirlo al gestor como versión nueva
con un clic, sin pisar el trabajo de otro.

## Contexto mínimo
- Pedido de Leo (2026-12-17), lote L-011. Espejo y su estado local: T-082 (`conector/conector_gsp/espejo.py`, `.gsp-espejo.json`). Servidor: T-081.
- Subida con token de dispositivo: patrón de `subir_archivo_sesion` (`app/routers/conector.py`) y `registrar_version` (`app/routers/archivos.py`).
- Permisos: el dueño del dispositivo tiene que poder escribir en el proyecto (`puede_escribir_en_proyecto`).

## Alcance
- Tocar: `conector/conector_gsp/espejo.py`, `bandeja.py`, `app/routers/conector.py` (ruta nueva de subida), `scripts/checks/post_sin_csrf.txt` **solo** si la ruta lo necesita
  (lo agrega el auditor: pedilo en la Bitácora), `tests/test_espejo.py` y `tests/test_espejo_pc.py`.
- No tocar: `app/permisos.py`, `seguridad.py`, `sesion.py`.

## Diseño pedido
- La bandeja muestra "Cambios para subir (N)" con la lista: archivos cambiados localmente y archivos nuevos. El usuario elige y confirma; no se sube nada solo.
- Archivo cambiado: se sube como versión nueva **solo si** la versión vigente en el servidor sigue siendo la que el espejo tenía (se manda la versión base).
  Si otro subió una versión mientras tanto → 409 y queda como conflicto, sin pisar a nadie.
- Archivo nuevo: se crea en la carpeta del gestor que corresponde a su ruta (creando subcarpetas, como T-079).
- `origen = 'subida'`, autor = dueño del dispositivo, auditoría `archivo.version` / `archivo.subir` con `"desde_espejo": true`. Después de subir, el estado local se actualiza.
- Los archivos `(gestor vN)` de un conflicto no se ofrecen para subir.

## Criterios de aceptación
- [ ] CA1 Editar un archivo del espejo y subirlo crea la versión nueva con el autor correcto; la siguiente sincronización no lo marca como cambiado.
- [ ] CA2 Si el servidor tiene una versión más nueva que la base → 409, el archivo local queda intacto y se informa el conflicto.
- [ ] CA3 Un archivo nuevo en `03 Proyecto\Estructura\` se crea en esa carpeta del gestor.
- [ ] CA4 Aislamiento: usuario sin permiso de escritura → 403; proyecto no marcado para esa PC, otra empresa o dispositivo revocado → 404 o 401.
- [ ] CA5 **Con Leo:** editar un PDF o DWG de prueba en el espejo, subirlo desde la bandeja y verlo como v2 en la web (registro en la Bitácora).
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Subir automáticamente sin confirmación, fusionar cambios de dos personas, borrar en el gestor lo que se borra en la PC.

## Bitácora del ejecutor

## Dictamen del auditor
