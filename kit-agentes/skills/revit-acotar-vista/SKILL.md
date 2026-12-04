---
name: revit-acotar-vista
description: "Revisa y planifica cotas de vanos, parciales y generales de una planta de Revit. Conserva el orden de diagnóstico, prueba y verificación de la oficina."
---

# Revit — Acotar una vista de planta

Trabajá con Revit abierto, el MCP Switch en ON y la vista y el documento acordados con Leo.

## Flujo

### 1. Diagnóstico

- Confirmá el documento con `get_project_info`. Usá `export_elements_data` para inventariar las aberturas y los muros de la vista por ID. Registrá los conteos y verificá los comentarios, las categorías y los espesores disponibles.
- Separá muros reales, tabiques y terminaciones. Los comentarios de revoque indican terminaciones. Un revestimiento de piedra modelado como segunda hoja de fachada cuenta en el espesor general del conjunto, pero no como tabique perpendicular para la cadena.
- Confirmá las referencias izquierda y derecha de cada vano antes de acotarlo. Si el inventario no las expone, pedile a Leo que las compruebe en Revit.

### 2. Mostrar el plan

| Cota | Lado | Distancia desde la cara |
|---|---|---|
| Ancho de vano | Interior | 0,25 m |
| Parcial de replanteo | Exterior | 0,50 m |
| General | Exterior | 1,25 m |

- Tomá la cara como origen. Si partís del eje, sumá la mitad del espesor a la distancia de la tabla. La general queda a 0,75 m de la parcial.
- Para el exterior, preferí el lado sin habitación cuando los datos lo acrediten. En ausencia de habitaciones, contrastá la normal del muro con el vector hacia afuera desde el centroide ponderado por longitud de los muros reales. La orientación del muro por sí sola puede estar invertida.
- En la cadena parcial incluí extremos y muros perpendiculares reales. Excluí las referencias dentro del rango de cada vano, ampliado 0,4 pies a cada lado. Ordená por proyección y deduplicá con una tolerancia aproximada de 0,2 pies.
- En la general agrupá tramos colineales completos. El criterio original usa un producto escalar de magnitud de al menos 0,99 y separación entre ejes de hasta 0,6 pies. Usá los extremos de todos los muros del tramo y cortá al encontrar un quiebre o saliente.
- Buscá estilos lineales por nombre y función en el proyecto. Referencias de oficina: «ESTUDIO 2 MM - DETALLE CON VANOS», «ESTUDIO 2 MM - MUROS» y «ARQ - COTAS GENERALES». Presentá el plan y las dudas.

### 3. Prueba en lote chico

El lote de prueba consta de tres elementos. Pedile a Leo que lo haga en Revit y compruebe en pantalla el lado, las referencias, el estilo y la lectura del plano antes de extenderlo. La creación de cotas mediante la API original es no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.

### 4. Ejecutar

Con la prueba aprobada, aplicá el mismo criterio por elemento y registrá los fallos individuales. Esta etapa queda a cargo de Leo. Si hay cotas anteriores, identificá las que corresponde reemplazar en esa vista, aprobá su retiro y coordiná su recreación en la misma intervención. Acotar dos veces deja duplicados apilados y mover una cota por API puede fallar. En Revit 2026, los IDs se consultan con Value.

### 5. Verificar

Volvé a contar cotas en forma independiente por tipo y vista. Contrastá con el inventario aprobado y buscá duplicados agrupando por muro y valor, con atención a sus referencias. Pedile a Leo el control visual de la posición y los solapamientos.

## Aprobación

Esperá el OK de Leo sobre el plan y la prueba de tres elementos. El panel registra las aprobaciones de acciones que realmente estén habilitadas. Si la acción es manual, pedí que confirme su ejecución y el resultado antes de marcarla como hecha.

## Verificación

Registrá en el cierre la vista, el conteo por tipo, los duplicados detectados y el resultado de la revisión visual. Dejá como pendientes las cotas cuya creación o comprobación todavía requiera intervención.

## Cuándo parar a preguntar

- El modelo o la vista difieren de lo acordado, el lado exterior es dudoso o falta una referencia de un vano.
- Un muro compuesto o revestimiento cambia la cadena, o el arquitecto debe decidir qué acotar.
- Hay cotas existentes que habría que retirar, o la prueba visual deja dudas antes de escalar.
- Revit devuelve un timeout. Pedile a Leo que cierre los diálogos o salga del modo edición antes de reintentar.

## Disponibilidad en la sesión

- `get_project_info` — disponible en la sesión.
- `export_elements_data` — disponible en la sesión.
- `send_code_to_revit` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
- `AskUserQuestion` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta.
