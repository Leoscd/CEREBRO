# Revit

<!-- Fuente REVIT-MCP/memory/revit-mcp-bugs-verificar.md -->
Antes de cualquier escritura comprobá el modelo activo, la vista y la copia aprobada. `send_code_to_revit` permanece deshabilitada. Leé por separado después de escribir. `place_viewport` y `create_sheet` pueden responder con el resultado anterior, y para verificar una colocación consultá `Viewports` con número de hoja y nombre de vista.

<!-- Fuente REVIT-ADD-INS/memory/extension-pyrevit-carpinterias.md -->
Descubrí IDs, familias, tipos y rótulos en la copia actual. En Revit 2026 los IDs se leen con `ElementId.Value`. Antes de repetir un lote, verificá qué elementos ya existen y compará conteos y medidas. Probá una vista o un tipo y revisá el resultado visual antes de aplicar al resto.

## Láminas

Usá `get_available_family_types` y `get_current_view_elements` para inventariar la copia. Para cada `duplicate_view`, `create_sheet` y `place_viewport`, cotejá la ruta activa con la copia y esperá la aprobación del panel. Contrastá el resultado con un inventario nuevo.

## Cómputo para Presupuestos

Guardá la salida de cómputo como `computo.json` en la carpeta de la sesión y declarala en `archivos_salida` con su ruta real, tipo `json` y descripción. Usá UTF-8 y el formato de `app/sesiones/esquema_computo.json`.

```json
{"elementos": [{"rubro": "Muros", "item": "Tabique", "unidad": "m²", "cantidad": 12.3456}]}
```

Informá hasta 1.000 filas y 4 MB. Usá hasta 120 caracteres para rubro, 240 para ítem y 40 para unidad. La cantidad es un número finito mayor o igual a cero. Conservá la precisión medida y verificá unidades y conteos en la copia antes de cerrar la sesión.
