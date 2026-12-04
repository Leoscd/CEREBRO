---
name: revit-planilla-carpinterias
description: "Planifica una hoja por tipo colocado de puerta o ventana en Revit con frente, planta, cotas, datos y una prueba visual previa."
---

# Revit — Planilla de carpinterías

Confirmá el modelo abierto, la copia acordada y el MCP Switch en ON. La sesión puede inventariar el modelo y comprobar lo que Leo haya armado en Revit.

## Flujo

### 1. Verificar qué existe

- Usá `get_project_info` y `export_elements_data`. Agrupá instancias colocadas por familia y tipo. Distinguí los tipos cargados que no tienen instancias.
- Buscá vistas y hojas de carpintería ya existentes, sus rótulos y viewports. Descubrí los IDs de tipos de sección, planta, estilos y rótulos en cada proyecto. Cuando el símbolo no dé el tamaño, comprobá el ancho y alto en una hoja que ya use ese rótulo.
- Mostrá el inventario y avisá si hay dimensiones nulas, niveles estructurales inesperados o diferencias entre nombre y medida.

### 2. Preguntar

Confirmá escala, una hoja por tipo o agrupación y si los datos van en texto o parámetros. Proponé A3 de 420 × 297 mm, vistas 1:20 y texto de datos en la hoja. Calculá el tamaño en papel como medida real en milímetros dividida por la escala. La respuesta la da Leo.

### 3. Probar con un tipo

Pedile a Leo que arme el tipo de mayor tamaño con frente, planta, hoja, cota y texto. Validá que entre en el A3, y pedí que lo mire antes de repetir el flujo.

### 4. Crear el resto

Estas operaciones son manuales en la sesión actual. Aplicá los siguientes criterios al relevo:

- Frente centrado en la caja envolvente de la carpintería y orientado con la dirección de la propia abertura. Evitá deducirlo de la orientación del muro o del nivel más antepecho.
- Planta como llamada en la planta padre al nivel correspondiente. Recorte alrededor del vano con 15 cm por lado. Recorte de anotación de unos 40 cm por lado. Colocá el frente arriba y la planta abajo. Como referencia, Y de unos 200 mm y 70 mm.
- Ocultá niveles y sus cabezas, ejes y sus cabezas, secciones, cajas de sección, alzados, cámaras, llamadas, marcas, cotas puntuales, líneas de referencia y etiquetas de viewport.
- Revisá también tuberías, accesorios y aislantes, artefactos sanitarios, rociadores, conductos y terminales, equipos mecánicos y eléctricos, luminarias y mandos, conductos eléctricos, bandejas, datos, alarmas y comunicaciones. En mobiliario y exteriores, revisá armarios, equipamiento especial, vegetación, entorno, estacionamiento, topografía y barandas.
- Comprobá que cada categoría admita ocultación. Si se usa plantilla, creala a partir de una vista configurada y dejá el recorte fuera de su control.
- El texto de datos va en la hoja para que el recorte de anotación no agrande el viewport. Descubrí estilos de cota por nombre, por ejemplo Carpintería o 2 mm, y el tipo de texto Century Gothic del proyecto.

### 5. Cotas

- Acotá el ancho con referencias izquierda y derecha. Separá la línea 20 cm del vértice de referencia. En planta, desde el eje sumá medio espesor de muro y 20 cm. En el frente ubicá la línea debajo de la abertura.
- Para cotas de alto, comprobá referencias superior e inferior. Las puertas pueden carecer de referencia inferior. Si una cota queda mal ubicada y falla al moverla, coordiná su recreación. Las referencias de nivel sobre techos inclinados se resuelven manualmente si la API falla.

### 6. Datos de carpintería

- Derivá material de la familia cuando esté indicado: aluminio, placa de madera, madera y vidrio, madera simple o madera pivotante. Si falta, escribí «sin definir» y avisá.
- Para apertura manda el tipo: paño fijo, corrediza, proyectante, pivotante o de abrir. Un tipo Paño fijo puede estar dentro de una familia llamada Proyectante. Consultá cuando los nombres sean insuficientes.
- El indicador geométrico de volteo no determina la mano de la abertura. Dejá ese dato a revisar y usá «—» para fijos y corredizas, donde no aplica.

## Aprobación

Esperá el OK de Leo sobre escala, distribución y datos. Pedile validar en pantalla la hoja de prueba del tipo más grande antes de escalar. Usá el panel para aprobaciones de herramientas habilitadas y pedí confirmación de las operaciones manuales.

## Verificación

- Contá de forma independiente hojas, vistas, viewports y cotas. Comprobá por cada tipo que la abertura se vea en su frente y en su planta.
- Compará el contorno del viewport en papel con el recorte esperado a escala. Si es mucho mayor, revisá categorías largas visibles, plantilla y anotaciones.
- Reportá las diferencias de nivel, medida, visibilidad, mano o material. Pedile a Leo que confirme cualquier corrección de datos de origen.

## Cuándo parar a preguntar

- El modelo ya tiene hojas o vistas que se podrían pisar, o no hay rótulo, escala, región o estilo claro.
- La abertura no se ve, el viewport se infla o el mayor tipo no entra en la hoja de prueba.
- Un dato de origen es inconsistente o ambiguo. Si Revit agota el tiempo, pedile a Leo cerrar el diálogo y dividir la operación en lotes.

## Disponibilidad en la sesión

- `get_project_info` — disponible en la sesión.
- `export_elements_data` — disponible en la sesión.
- `send_code_to_revit` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
