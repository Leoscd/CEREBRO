---
name: revit-tipo-piso
description: "Prepara un tipo de suelo a partir de medidas y textura, con patrón a escala real, carga manual de imagen y comprobación en Revit."
---

# Revit — Tipo de piso con textura

Pedile a Leo la medida de la baldosa, espesor, nombre y la imagen JPG o PNG como archivo en disco. Si propone un nombre de oficina, usá «Pavimento - material - espesor cm». Confirmá el proyecto abierto y el MCP Switch en ON.

## Flujo

### 1. Material

Consultá `get_project_info` y `export_elements_data` para identificar el modelo y los materiales o tipos disponibles cuando el inventario los incluya. Proponé crear o reutilizar un material con tono gráfico tomado de la muestra, color de líneas de juntas y relleno sólido de corte. Leo aplica los cambios en Revit.

### 2. Patrón de superficie

Usá como criterio un patrón de modelo a escala real, con dos familias de líneas ortogonales separadas según ambas dimensiones de la baldosa. Comprobá las unidades. En la API original, 250 mm se convierten a pies dividiendo esos milímetros por 304,8.

### 3. Tipo de piso

En Revit, Leo duplica un tipo base válido y ajusta el material, ancho y función de su capa. La receta de una capa usa la función Estructura. Conservá la estructura compuesta heredada. Sustituirla por una estructura nueva de una sola capa puede fallar por la condición EndCap. Si el tipo válido tiene más capas, confirmá el espesor total y qué capa hay que cambiar antes de ejecutar.

### 4. Textura de imagen

La carga de la imagen es manual en Revit:

1. Abrir Editar tipo en el piso.
2. Editar el material, ir a Apariencia y cargar la imagen desde disco.
3. Ajustar ambas medidas de la textura al tamaño real de la baldosa. Revit puede mostrar la conversión a pulgadas.
4. Aplicar los cambios y confirmar.

La edición de la apariencia mediante código es no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

### 5. Verificar en 3D

Pedile a Leo un paño de prueba y una vista 3D. Sombreado con aristas sirve para verificar el color gráfico. Para ver la imagen cargada, elegí Realista. Revisá el tamaño de juntas en planta, donde la grilla de modelo se aprecia con más claridad.

## Aprobación

Mostrá el nombre, el tipo base, el material, las medidas y el modelo de destino. Esperá el OK de Leo antes del relevo manual. Si el panel ofrece una aprobación de una acción habilitada relacionada, revisá el alcance antes de aprobarla.

## Verificación

Pedile a Leo que relea la estructura compuesta del tipo y confirme número de capas, espesor total y material. Contrastá la grilla en planta y la imagen en 3D realista. En el informe marcá por separado las verificaciones pendientes de la textura o del modelo.

## Cuándo parar a preguntar

- Faltan medidas, espesor, archivo de imagen o un tipo base válido para duplicar.
- El nombre ya existe, el espesor no coincide o no está claro qué capa cambiar.
- La imagen sigue ausente en modo Realista, la grilla tiene otra escala o aparece un error EndCap.

## Disponibilidad en la sesión

- `get_project_info` — disponible en la sesión.
- `export_elements_data` — disponible en la sesión.
- `send_code_to_revit` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
