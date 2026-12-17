---
name: revit-exportar-vista
description: Exporta el IFC y las láminas PDF de la copia de Revit preparada por el conector.
---

# Revit · Exportar la vista del gestor

## Flujo

### 1. Verificar la copia

Usá la ruta de la copia que figura en el pedido de la sesión. El operador abre esa copia y activa MCP Switch. Confirmá con `get_project_info` que la ruta activa coincide por completo antes de cada exportación.

### 2. Exportar

- Para el IFC llamá `batch_export` con `format` igual a `IFC` y la carpeta `exportacion/ifc` de esta sesión como `exportPath` absoluto.
- Para las láminas llamá `batch_export` con `format` igual a `PDF` y la carpeta `exportacion/pdf` como `exportPath` absoluto. Omití `sheetIds` para exportar las hojas reales disponibles.

### 3. Entregar

En `archivos_salida`, incluí el IFC y los PDF exportados, con sus rutas relativas a la carpeta de trabajo. Conservá la copia RVT en esa carpeta.

## Aprobación

Esperá la aprobación de Leo en el panel para cada exportación.

## Verificación

Comprobá que cada salida listada por el MCP exista en la carpeta esperada. Si el modelo no tiene láminas, dejalo registrado en `pendientes`.

## Cuándo parar a preguntar

Si cambia el documento activo, esperá a que el operador confirme la copia correcta. Si una exportación falla, registrá el mensaje y la carpeta donde ocurrió.

## Disponibilidad en la sesión

Esta lista corresponde al modo de exportación RVT del conector.

- `get_project_info` — disponible en la sesión.
- `batch_export` — disponible en la sesión.
