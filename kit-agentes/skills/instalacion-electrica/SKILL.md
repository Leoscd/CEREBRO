---
name: instalacion-electrica
description: "Organiza el borrador, corregido, aprobación, dibujo en copia y cómputo de la instalación eléctrica de una vivienda."
---

# Instalación eléctrica de vivienda

Usá los [criterios eléctricos](../../criterios/electrica.md) completos, con parámetros provisorios, preguntas abiertas y fuentes. El proyecto, su revisión y su firma corresponden a un profesional eléctrico matriculado.
Dentro de la sesión, el mismo archivo está en `../criterios/` relativo a esta skill.

## Flujo

### 0. Antes de empezar

- Confirmá con Leo qué DWG guardado va a leer y cuál será la copia para el dibujo. Acordá un nombre corto de obra para identificar los archivos del flujo externo.
- Consultá antes de avanzar si hay más de una planta, local comercial u oficina, suministro trifásico o más de 63 A. Confirmá los valores de AEA 770, DPMS, simultaneidad e Iz que apliquen al caso.
- Planificá dos intervenciones de AutoCAD, una para la lectura inicial y otra para el dibujo aprobado. Las correcciones intermedias se revisan sobre imágenes del borrador.

### 1. Leer la planta

Pedile a Leo que seleccione una sola planta con ventana en AutoCAD, fuera de cualquier comando activo. Si usa coordenadas, acordá la misma zona delimitada. El lector eléctrico original trabaja sobre esa selección o zona. El análisis general de AutoCAD no reemplaza esa lectura por zona. Pedile el análisis, el inventario y los trazos de arquitectura exportados para seguir.

### 2. Borrador

Pedile a Leo que genere el borrador a partir de la base. Revisá una imagen general y uno o dos recortes por vuelta, con estas comprobaciones:

- Destino de locales y equipamiento. Confirmá cama, mesada, isla, cocina, heladera, lavarropas, lavatorio, inodoro y escritorio. Señalá los bloques nuevos que requieran actualizar el catálogo.
- Llaves del lado del picaporte, accesibles con la hoja abierta y fuera de zonas mojadas. Dibujá el contorno real de los semicubiertos y distribuí sus bocas por la estructura.
- Tomas en mesas de luz, mesadas e isla. Revisá las tomas de 20 A previstas para anafe u horno eléctricos y aire acondicionado según el equipamiento confirmado. Para el aire, revisá que la pared sea exterior y la colocación no afecte la fachada.
- Recorridos de tomas por muro, en línea llena y desde la caja del local. Iluminación y aire por cielorraso, en trazos. Verificá rótulos sin superposiciones.
- Tablero, diagrama unifilar, circuitos, cajas y planilla de cargas. Dejá visible qué valores son provisorios y pedí validación de Ib ≤ In ≤ Iz y del cálculo de potencia.

Mostrá el borrador por capas. Revisá primero bocas de iluminación, después puntos de encendido, tomas, especiales y corrientes débiles, y por último circuitos, tablero, cañerías y cálculo. Numerá los elementos y explicá su motivo. Esperá el OK de Leo sobre cada capa antes de pasar a la siguiente.

### 3. Correcciones de Leo

- Si una corrección es general, registrala como lección propuesta con contexto sin datos privados. Si es de la obra, dejala en los datos del borrador y en el informe. Leo aplica el cambio al código o a los criterios fuente fuera de la sesión.
- Para convertir una marca de una captura a coordenadas, calibrá con dos elementos conocidos, por ejemplo el tablero seccional y una boca. Identificá el tipo de cambio, como llave, tablero, boca, semicubierto o equipamiento. Conservá punto o contorno, motivo y, cuando corresponda, columnas y bocas.
- Pedile que regenere el borrador con los datos corregidos y mostrá solo los cambios. Mantené la imagen general para el control de conjunto.

### 4. Aprobación

Esperá el OK explícito sobre la última versión. Leo debe congelar ese borrador con la aprobación del flujo original antes del dibujo. Registrá en el panel las aprobaciones de herramientas habilitadas y la versión que aprobó.

### 5. Dibujo en AutoCAD

Leo ejecuta una pasada sobre una copia. Verificá que la salida preserve bloques ELE, XData, capas ELE en rojo de 0,50 mm, recorridos ocultos y cuadros según los criterios. El layout de referencia es PRES 1-50 listo para imprimir. Si hace falta un control visual, una impresión de verificación en temporales alcanza. Pedí una autorización separada antes de llevar el resultado al original.

### 6. Cómputo

Pedile el Excel calculado sobre el DWG eléctrico dibujado y sus correcciones manuales. Revisá cañería, cables por sección y color, cajas, mecanismos, artefactos y tablero. Dejá identificados los supuestos provisorios de alturas, caño, colores y desperdicio. El cómputo estructural del adaptador de AutoCAD tiene otro alcance.

### 7. Cierre

Entregá los archivos comprobados en `archivos_salida` y el informe con fecha, evidencia y lecciones propuestas. El registro de la obra y de los criterios fuente se actualiza fuera de la sesión. Dejále a Leo los pendientes de tablero principal, medidor y acometida, puesta a tierra, corrientes débiles, caída de tensión y verificación de AEA 770 según corresponda.

## Aprobación

Mostrá el borrador y todo cambio material antes de pedir el OK de Leo. Registrá en el panel las decisiones que la sesión pueda presentar. El dibujo externo empieza con el borrador aprobado y la copia identificada. Si cambian la zona, los datos o el esquema, pedí otra confirmación.

## Verificación

Contrastá la copia y el layout con lo aprobado, los rótulos y recorridos con los criterios, y el Excel con los elementos dibujados. Aclarale al profesional matriculado qué datos siguen pendientes de validación y firma.

## Cuándo parar a preguntar

- Falta la selección de una planta, el uso de un local, un símbolo nuevo o un dato de equipamiento que cambia el borrador.
- El caso excede el alcance habitacional, hay datos de demanda o canalización que falta validar, o un circuito incumple Ib ≤ In ≤ Iz.
- Falta confirmar cambios, el borrador aprobado difiere de la copia o se propone tocar el original.

## Disponibilidad en la sesión

- `electrica_proceso.py leer` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py borrador` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py aprobar` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py autocad` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py computo` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py estado` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py --seleccion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py --zona` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `electrica_proceso.py --verificar` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `pruebas/electrica_borrador.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `actualización del PLAN.md de la fuente` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
