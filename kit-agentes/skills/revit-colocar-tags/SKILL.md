---
name: revit-colocar-tags
description: "Prepara etiquetas y notas de aberturas, comprueba el tipo de apertura y conserva la revisión visual y tipográfica en Revit."
---

# Revit — Colocar tags y notas de texto

Confirmá con Leo el modelo y el ID de vista. Revit debe estar abierto con el MCP Switch en ON.

## Flujo

### 1. Diagnóstico

- Consultá `get_project_info` y `export_elements_data` para contar aberturas y recuperar categoría, marca, nombre del tipo e identificador cuando estén disponibles. Confirmá el ID de vista con Leo. `get_current_view_info` puede quedar desfasada.
- Para tags de número, comprobá el punto de inserción y la familia de etiqueta. Descubrí los tipos cargados por proyecto, filtrá las categorías Door Tags y Window Tags y verificá que sus símbolos estén activos. Los IDs de otro modelo no sirven.
- Las propiedades tipográficas del tag se configuran en su familia. La ubicación parte del punto de inserción, con un desplazamiento que despeje la abertura.

### 2. Mostrar la clasificación

Agrupá las aberturas por tipo y proponé la leyenda con marca. «corrediz» corresponde a Corrediza, «fijo» a Fijo, «proyectante» a Proyectante y «batiente» a De abrir. Una puerta sin clasificación puede proponerse como De abrir si no hay indicios en contra. Si el nombre solo tiene medidas, falta la marca o la clase es ambigua, preguntá. Ejemplos de leyenda: «P14 · De abrir» y «V9 · Fijo».

### 3. Ejecutar

- Leo coloca los tags reales de puertas y ventanas en Revit. El autoetiquetado de muros y habitaciones tampoco está habilitado en esta sesión.
- Si el pedido permite notas estáticas, usá `create_text_note` para colocar únicamente el texto y la posición aprobados en la vista acordada, según los argumentos que admita la herramienta. Las notas no se actualizan al cambiar el tipo de abertura.
- El estándar tipográfico es Century Gothic de 2 mm en papel. Pedile a Leo que confirme en Windows que la fuente está instalada. Revit puede aceptar un nombre ausente y sustituirlo visualmente. Si hace falta crear o cambiar el tipo de texto, pedile que lo haga en Revit.
- Desplazá las anotaciones y separá tags, notas y cotas en capas visuales. Las cotas de vano suelen ir al interior. Registrá los fallos por elemento y revisá los que ya existen antes de reintentar.

### 4. Verificar

Contá en forma independiente los tags y las notas de texto en la vista y contrastalos con el inventario aprobado. Pedile a Leo verificar tipografía, posición, legibilidad y solapamientos en pantalla.

## Aprobación

Mostrá la clasificación, el texto, la vista y la operación propuesta. Esperá la decisión individual del panel para cada escritura de nota. Los tags y los cambios tipográficos manuales necesitan confirmación de Leo antes de informarlos como hechos.

## Verificación

En el cierre indicá cuántas aberturas se inventariaron y cuántos tags y notas verificó Leo. Diferenciá las notas estáticas de las etiquetas asociadas a un elemento y anotá los casos pendientes.

## Cuándo parar a preguntar

- El ID o el modelo no coincide, el punto de inserción es ambiguo, o la familia de etiqueta no existe o está inactiva.
- El nombre de tipo solo tiene dimensiones, falta marca, o el material visual no permite distinguir la abertura.
- Falta la fuente, la herramienta no permite el tipo requerido, o las anotaciones quedan amontonadas.
- Revit agota el tiempo de espera. Pedile a Leo que revise si hay un diálogo abierto.

## Disponibilidad en la sesión

- `get_project_info` — disponible en la sesión.
- `get_current_view_info` — disponible en la sesión.
- `export_elements_data` — disponible en la sesión.
- `create_text_note` — disponible en la sesión.
- `send_code_to_revit` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `tag_all_walls` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `tag_all_rooms` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `get_available_family_types` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `Add-Type -AssemblyName System.Drawing` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
