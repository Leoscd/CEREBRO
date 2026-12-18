---
id: T-082
titulo: Carpeta espejo en la PC
estado: lista
rama: codex/T-082-carpeta-espejo-en-la-pc
creada: 2026-12-17
depende: T-081
pr:
---

## Objetivo
Que la PC tenga, por cada proyecto marcado, una carpeta normal de Windows con las carpetas del gestor y la última versión de cada archivo, que se actualiza sola.
Cualquiera la abre sin entrar al sistema, y lo que se hizo en el gestor ya está ahí.

## Contexto mínimo
- Pedido de Leo (2026-12-17), lote L-011. Servidor: T-081 (`/conector/espejo`, índice y descarga).
- Conector: `conector/conector_gsp/config.py` (`Config`, `ConfigLocal`), `bandeja.py` (menú), `canal.py` (`al_conectar`), `kit_sync.py` (patrón de descarga verificada),
  `archivos.py`, `registro.py`. Las sesiones de trabajo usan otra carpeta (`config.carpetas`) y **no se mezclan** con el espejo.
- Regla del kit: nunca escribir sobre un original. Acá el espejo es una copia que administra el conector: puede reemplazar sus propios archivos, nunca uno que el usuario cambió.

## Alcance
- Tocar: un módulo nuevo `conector/conector_gsp/espejo.py`, `config.py` (carpeta base del espejo), `bandeja.py` ("Sincronizar ahora", "Abrir carpeta espejo",
  último resultado), `__main__.py` o `canal.py` (sincronizar al conectar y cada 10 minutos), `conector/README.md`, `tests/test_espejo_pc.py` (nuevo).
- No tocar: `seguridad.py`, `aprobaciones.py`, `sesion.py`, el servidor (salvo un arreglo chico de T-081 si hace falta, anotado en la Bitácora).

## Diseño pedido
- Carpeta base configurable, por defecto `Documentos\GSP` (cada proyecto en `<código> <nombre>\`). El usuario puede cambiarla desde la bandeja.
- Estado local `.gsp-espejo.json` por proyecto con el SHA-256 de lo que el conector escribió. Al sincronizar:
  - Archivo nuevo o con versión nueva en el servidor y **sin cambios locales** → bajar a temporal, verificar SHA-256, reemplazar de forma atómica.
    La versión que se reemplaza va a `_versiones\<ruta>\<nombre>_v<N>.<ext>`.
  - Si el usuario cambió el archivo local → no pisarlo: bajar la del servidor como `<nombre> (gestor v<N>).<ext>` y contarlo como conflicto.
  - Archivo abierto o bloqueado (Revit, AutoCAD, Office) → reintentar en la próxima vuelta, sin error.
  - Archivo que el servidor apartó (papelera) → moverlo a `_papelera\`, nunca borrarlo.
  - Archivos que el usuario agregó al espejo → no tocarlos; contarlos como "sin subir" (los sube T-083).
- Bandeja: "Espejo: al día", "Espejo: 3 conflictos", etc., y el log con el detalle. Nada de tokens ni rutas del servidor en el log.

## Criterios de aceptación
- [ ] CA1 Con un servidor falso: la primera sincronización arma el árbol; una versión nueva reemplaza el archivo y guarda la anterior en `_versiones`.
- [ ] CA2 Un archivo cambiado a mano no se pisa y aparece la copia `(gestor vN)`; un archivo bloqueado se reintenta; uno apartado va a `_papelera`.
- [ ] CA3 Un SHA-256 distinto en la descarga deja el archivo anterior intacto y no actualiza el estado.
- [ ] CA4 **Con Leo:** marcar un proyecto de prueba en su PC, ver la carpeta en `Documentos\GSP`, subir una versión nueva desde la web y verla aparecer sola
  (registro en la Bitácora). Hacé todo lo demás primero y pedíselo con el PR en borrador.
- [ ] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Subir cambios locales (T-083), sincronización en tiempo real, espejo en otras plataformas que no sean Windows.

## Bitácora del ejecutor

## Dictamen del auditor
