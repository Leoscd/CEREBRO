---
name: presentar
description: "Prepara una lámina de una planta seleccionada en AutoCAD, verifica un ensayo en copia y espera su aprobación antes del armado final."
---

# Presentar una planta en lámina

## Flujo

### 0. Antes de empezar

- Leé [proceso](../../criterios/proceso.md) y [presentación](../../criterios/presentacion.md), incluidos los valores de oficina y las preguntas abiertas.
- Dentro de la sesión, abrí estos mismos archivos desde `../criterios/` relativo a esta skill.
- Confirmá con Leo el DWG activo, guardado, la copia de prueba y qué planta seleccionó. Decile qué archivo se va a presentar.
- La selección se hace en AutoCAD con una ventana sobre una sola planta y sin comandos activos. Si falta, pedí que Leo la marque.

### 1. Parámetros

Partí de «PLANTA» a escala 1:100, norte a 0°, carátula municipal a la izquierda, cotas interiores y exteriores y ocultación de las cotas existentes en la ventana gráfica. Elegí la hoja más chica entre A3 y A0 en la que quepa a escala. Consultá los parámetros que difieran y cualquier duda de los criterios que afecte esa planta.

### 2. Ensayo sobre una copia

Pedile a Leo que haga el ensayo sobre la copia del DWG guardado y entregue el PDF y su imagen. Anotá las coordenadas de la zona que usó. Revisá primero la imagen:

- Tamaño y orientación de hoja, escala y posición de carátula.
- Título, escala gráfica y norte.
- Cotas libres interiores sin mobiliario ni espesores, cadena exterior y total. Controlá cruces con textos, carpinterías y otras cotas.
- Cercos y zonas descubiertas que la herramienta haya interpretado como locales. Registrá el aviso de unidades cuando aparezca.

Mostrá la imagen o el PDF, hoja, escala, cantidad de cotas y locales y las dudas. Esperá la respuesta sobre ese ensayo. Registrá lo que falte entregar en el informe si la sesión no puede mostrarlo.

### 3. Correcciones

Si cambia un parámetro, pedile repetir el ensayo con el nuevo valor. Si cambia qué se acota o qué capa usa, dejá la regla como lección propuesta. Las actualizaciones del estándar, del motor y su prueba de verificación se hacen fuera de la sesión. Volvé a mostrar el ensayo corregido y pedí otro OK.

### 4. Lámina real

Con el OK de Leo, pedile que ejecute la presentación en el archivo autorizado con los parámetros del ensayo y el PDF final. Si perdió la selección, usá las coordenadas de la misma zona impresa en el ensayo. Si ya existe un layout de esa escala, el flujo crea otro con «(2)». La eliminación del anterior requiere una decisión separada de Leo.

### 5. Verificar y cerrar

Revisá el PDF final como imagen y comparalo con el ensayo aprobado. Comprobá layout, escala y cotas, e informá dónde quedó el PDF. El guardado del DWG queda a cargo de Leo. Registrá las salidas verificadas en `archivos_salida` y las lecciones generales en el informe.

## Aprobación

La aprobación del ensayo se refiere al archivo, zona y parámetros mostrados. Esperá el OK de Leo antes de aplicar el flujo externo al DWG definitivo. Registrá en el panel cualquier aprobación de herramienta disponible que se solicite. Pedí confirmación de las operaciones manuales.

## Verificación

Confirmá que la lámina final corresponda a la selección y coincida con el ensayo en hoja, escala, orientación, rótulo y criterios de acotado. Anotá los cambios que requieren otra revisión.

## Cuándo parar a preguntar

- No hay selección o incluye varias plantas. El DWG sin guardar impide reproducir el ensayo.
- Las unidades declaradas difieren de las reales, o hay dudas sobre escala, título, norte o carátula.
- El acotado toma cercos, piletas, decks o garajes abiertos, o ya hay una lámina cuya eliminación se propone.

## Disponibilidad en la sesión

- `motor/presentar.py --ensayo` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor/presentar.py --pdf` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor/presentar.py --ventana` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor/acotar.py` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor.verificar prueba` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `motor/estandar_oficina.json` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `SendUserFile` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `pymupdf` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
