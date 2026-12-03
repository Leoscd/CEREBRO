# Revit

<!-- Fuente REVIT-MCP/memory/revit-mcp-bugs-verificar.md -->
Antes de cualquier escritura comprobá el modelo activo, la vista y la copia aprobada. `send_code_to_revit` permanece deshabilitada. Leé por separado después de escribir. `place_viewport` y `create_sheet` pueden responder con el resultado anterior, y para verificar una colocación consultá `Viewports` con número de hoja y nombre de vista.

<!-- Fuente REVIT-ADD-INS/memory/extension-pyrevit-carpinterias.md -->
Descubrí IDs, familias, tipos y rótulos en la copia actual. En Revit 2026 los IDs se leen con `ElementId.Value`. Antes de repetir un lote, verificá qué elementos ya existen y compará conteos y medidas. Probá una vista o un tipo y revisá el resultado visual antes de aplicar al resto.
