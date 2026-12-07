---
id: T-062
titulo: Cómputo a ítems de presupuesto
estado: hecha
rama: codex/T-062-computo-a-items-de-presupuesto
creada: 2026-12-04
depende: — (etapa 2 de L-009 en main)
pr: #100
---

## Objetivo
El agente de Presupuestos puede leer el cómputo que dejó una sesión de trabajo (AutoCAD o Revit) y proponer los ítems con esas
cantidades en un presupuesto en borrador. Los ítems quedan marcados con su origen y la sesión de la que salieron, y nada se
agrega sin aprobación.

## Contexto mínimo
- Plan → "Dos formas de ejecutar agentes" (un agente web delega en una sesión y "el resultado vuelve como ítems de presupuesto para aprobar") y M4 ("Cómputo de Revit o AutoCAD → ítems de presupuesto").
- Cómputo de AutoCAD: `D:\APLICACIONES\AUTOCAD-PYTHON\motor\computo.py` (solo lectura) escribe `<dibujo>_computo.xlsx` con la hoja **"Resumen"** y columnas
  `Rubro, Ítem, Unidad, Neto, Desperdicio, Con desperdicio` (líneas 484-495). Lo sube la sesión como versión (`sesion_archivos`, T-057).
- Ítems: `items_presupuesto.origen_cantidad` ya admite `manual | revit | autocad` (migración 0009). Agente: `app/agentes/herramientas_presupuestos.py`
  (`Item`, `NuevosItems`, `_validar_items`, `_agregar_items`, que hoy fija `origen_cantidad: "manual"`, línea ~304) y `app/services/presupuestos.py` (`guardar_item`).
- Excel: `openpyxl` ya está en `requirements.txt`. Sesiones: `sesiones_trabajo` y `sesion_archivos` (migraciones 0022 y 0023).

## Alcance
- Tocar: `app/services/computo_sesion.py` (nuevo), `app/sesiones/esquema_computo.json` (nuevo), `app/agentes/herramientas_presupuestos.py`,
  `app/db/migraciones/0024_origen_sesion_items.sql` (nuevo: `items_presupuesto.origen_sesion_id` con FK a la sesión), `kit-agentes/disciplinas/revit/AGENTS.md`
  y `kit-agentes/VERSION` (solo para documentar el formato neutro), `tests/test_computo_sesion.py` (nuevo).
- No tocar: `D:\APLICACIONES\AUTOCAD-PYTHON`, `conector/`, `app/permisos.py`, migraciones existentes.

## Diseño pedido
- `computo_sesion.leer(db, usuario, proyecto, sesion_id)`: sesión **terminada** del mismo proyecto y visible para el usuario; busca entre sus salidas:
  - un `*_computo.xlsx` del motor → lee solo la hoja "Resumen" con `openpyxl` (`read_only=True`, `data_only=True`, tope de filas y de tamaño), toma `Con desperdicio`
    como cantidad y devuelve filas `{rubro, item, unidad, cantidad, origen: "autocad"}`;
  - un `computo.json` según `esquema_computo.json` (formato neutro para Revit: `{"elementos": [{"rubro","item","unidad","cantidad"}]}`) → `origen: "revit"`.
  Archivo ausente, hoja o columnas distintas → error claro, sin adivinar. Cantidades como `Decimal`, finitas y ≥ 0.
- Herramienta de lectura `computo_de_sesion(sesion_id)` para el agente de Presupuestos (devuelve las filas y el archivo de origen).
- La herramienta de escritura existente de agregar ítems acepta, opcional, `origen_sesion_id`: si viene, valida que la sesión sea del mismo proyecto que el presupuesto
  y esté terminada, fija `origen_cantidad` según el cómputo y guarda `origen_sesion_id`; las cantidades propuestas tienen que coincidir con las del cómputo
  (el agente puede elegir qué filas, no cambiar su cantidad). Precio por APU o precio unitario como hoy (el agente busca en el catálogo).
- `kit-agentes/disciplinas/revit/AGENTS.md`: cómo dejar `computo.json` en `archivos_salida` con el formato neutro. Subí la versión menor del kit.

## Criterios de aceptación
- [x] CA1 Con un `*_computo.xlsx` de prueba armado con `openpyxl` (hoja "Resumen" con las columnas del motor) subido a una sesión terminada: `computo_de_sesion` devuelve las filas;
  el agente (modelo falso) propone 2 ítems → aprobación pendiente; aprobar → ítems con `origen_cantidad='autocad'` y `origen_sesion_id`.
- [x] CA2 Una propuesta con una cantidad distinta de la del cómputo, o de una sesión de otro proyecto o no terminada → rechazada sin aprobación pendiente.
- [x] CA3 `computo.json` válido → `origen_cantidad='revit'`; inválido según el esquema → error claro.
- [x] CA4 Aislamiento: una sesión de otra empresa o de un proyecto sin acceso → "no encontrada".
- [x] `tests/test_permisos.py` sigue pasando y `python -m scripts.checks.fast` no imprime nada.

## Fuera de alcance
- Que la sesión genere el cómputo de Revit (eso se prueba en el piloto, T-063). Lanzar la sesión desde el agente web (`lanzar_sesion_trabajo`, después).

## Bitácora del ejecutor

- 2026-12-04. Autorización textual de Leo: «si». Pregunta: «¿Autorizás que T-062 también toque `app/services/presupuestos.py` para guardar el origen en la escritura existente, conservarlo al versionar y quitar el vínculo si se edita la cantidad? El archivo figura en el contexto de T-062 y quedó fuera de su lista de archivos a tocar.»

- 2026-12-04. Se reutilizó el alcance por dueño del panel de sesiones. El lector devuelve el archivo y la versión subidos por esa sesión. Si hay dos salidas de cómputo, pide resolver la ambigüedad.
- 2026-12-04. Las pruebas fallaron antes de la implementación y después pasaron los 12 casos de T-062. Se verifica la coincidencia exacta de rubro, ítem, unidad y cantidad tanto al proponer como al ejecutar la aprobación. Los cambios de precio y las nuevas versiones mantienen el vínculo. Editar datos de la fila de cómputo lo elimina.
- 2026-12-04. La migración 0024 agrega una FK acotada a la empresa. El servicio valida que sesión y presupuesto pertenezcan al mismo proyecto. La versión menor del kit pasa a 1.2.0.

- 2026-12-04. Sensores rápidos sin salida y suite completa de pytest en verde, incluida la prueba de permisos. PR #100 contra `main`.

## Dictamen del auditor
DICTAMEN: APROBAR (Claude, 2026-12-04). Cómputo del motor (hoja Resumen, solo lectura y con tope) o computo.json validado; los ítems tienen que coincidir exactamente en rubro, ítem, unidad y cantidad al proponer y al aprobar; origen_cantidad y origen_sesion_id guardados; sesión del mismo proyecto y terminada. presupuestos.py con autorización citada (pregunta y respuesta). Límite: solo quien lanzó la sesión importa su cómputo. Merge: #100.
