---
name: revit-exportar-vista
description: Exporta el IFC y las láminas PDF de la copia de Revit preparada por el conector.
---

# Revit · Exportar la vista del gestor

Usá la ruta de la copia que figura en el pedido de la sesión. El operador abre esa copia y activa MCP Switch. Confirmá con `get_project_info` que la ruta activa coincide por completo antes de cada exportación.

- Para el IFC llamá `batch_export` con `format` igual a `IFC` y la carpeta `exportacion/ifc` de esta sesión como `exportPath` absoluto.
- Para las láminas llamá `batch_export` con `format` igual a `PDF` y la carpeta `exportacion/pdf` como `exportPath` absoluto. Omití `sheetIds` para exportar las hojas reales disponibles.
- Usá las aprobaciones del panel para autorizar cada exportación. Si el documento activo cambia, esperá a que el operador confirme la copia correcta.

Verificá que cada salida listada por el MCP exista en la carpeta esperada. En `archivos_salida`, incluí únicamente el IFC y los PDF exportados, con sus rutas relativas a la carpeta de trabajo. Si el modelo no tiene láminas, dejalo registrado en `pendientes`. Si falla una exportación, registrá el mensaje y la carpeta donde ocurrió. Conservá la copia RVT en la carpeta de trabajo.
