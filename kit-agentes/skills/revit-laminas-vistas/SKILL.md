---
name: revit-laminas-vistas
description: "Inventaría vistas y planifica láminas de Revit con rótulo y numeración confirmados. Conserva la verificación de cada vista colocada."
---

# Revit — Armar láminas con vistas

Confirmá con Leo que Revit tenga activa la copia autorizada y el MCP Switch en ON. Verificá la ruta completa de la copia antes de cada escritura.

## Flujo

### 1. Leer el inventario

- Confirmá la conexión y el modelo con `get_project_info`. Usá `export_elements_data` para listar Views en CSV con Name, View Name y View Type. Identificá los IDs disponibles. El inventario de referencia usa un máximo inicial de 300 elementos. Revisá si quedó truncado. Recuperá Viewports con Sheet Number, Sheet Name y View Name. La categoría Sheets puede devolver el número vacío.
- Identificá vistas por ID explícito. `get_current_view_info` puede devolver una vista anterior. Si fallan los filtros de nombres o categorías, traé el inventario completo disponible y filtrá después. No confundas un resultado vacío del filtro con una vista inexistente.
- Consultá `get_available_family_types` y confirmá con Leo las carátulas de la categoría Title Blocks, sus tamaños e IDs. El filtro puede devolver otras categorías. Si pasa, contrastá la categoría antes de elegir. Usá `get_current_view_elements` para revisar el contenido de la vista activa cuando haga falta.

### 2. Planificar

Agrupá vistas por tipo para que entren en la hoja. Separá los frentes de las plantas y cortes si conviene para la lectura. Considerá A1 para cinco o más vistas y A2 o A3 para grupos menores según sus dimensiones, escalas y carátulas reales. Deducí el prefijo y el próximo número a partir de los viewports y la convención del proyecto, por ejemplo ARQ o EST.

### 3. Confirmar

Mostrá qué vistas van en cada hoja, con qué rótulo, escala y numeración. Resolvé con Leo las ambigüedades antes de pasar al armado.

### 4. Ejecutar

Con el plan aprobado, usá `duplicate_view` con detalle y sufijo distintivo, `create_sheet` con el nombre, número y rótulo acordados y `place_viewport` para ubicar cada vista. Verificá la ruta activa y esperá la aprobación del panel para cada escritura. Una vista solo puede estar en una hoja. Comprobá los IDs de los duplicados en un inventario nuevo por sufijo. Para A1 la grilla de referencia usa centros aproximados X 180, 420, 660 mm e Y 450, 290, 130 mm desde el origen de la hoja, ajustados a las vistas reales.

Los comandos originales de creación, duplicación y colocación podían devolver el resultado de la llamada anterior. Contrastá cada tanda con el inventario de `export_elements_data` antes de considerar la operación realizada.

### 5. Verificar

Leé Viewports con los campos de número de hoja, nombre de hoja y nombre de vista. Compará la lista por hoja con el plan. Pedile a Leo verificar el layout, la escala y los solapamientos en pantalla, y refrescar el navegador de hojas si falta el resultado en la interfaz.

## Aprobación

Esperá el OK explícito de Leo sobre el reparto, el rótulo y los números. Registrá en el panel cualquier aprobación de escritura que el conector llegue a solicitar. Si cambia el documento activo o se rechaza una operación, frená el armado y reportalo.

## Verificación

Reportá números de hoja, las vistas encontradas y cualquier vista faltante o de más. Cuando todas las vistas coincidan, pedí el visto bueno visual. Exportá PDF y PNG desde Revit por la interfaz con la copia verificada. Incluí los archivos del proyecto en `archivos_salida` y comprobá que el panel los muestre como versiones al cerrar.

## Cuándo parar a preguntar

- Hay una vista ambigua o ya colocada y Leo aún no confirmó qué duplicar.
- El rótulo, escala, prefijo o número no se deduce del modelo.
- El inventario por ID no coincide con la respuesta de una operación, faltan viewports o hay solapamientos.

## Disponibilidad en la sesión

- `get_project_info` — disponible en la sesión.
- `get_current_view_info` — disponible en la sesión.
- `export_elements_data` — disponible en la sesión.
- `create_sheet` — disponible en la sesión.
- `duplicate_view` — disponible en la sesión.
- `place_viewport` — disponible en la sesión.
- `get_available_family_types` — disponible en la sesión.
- `get_current_view_elements` — disponible en la sesión.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
