<!-- revisado: 2026-12-07 -->
# Piloto M4

Ensayo en la PC de Leo con un proyecto de prueba. La evidencia usa IDs del gestor y extractos del panel.

| Paso | Recorrido | Resultado | Evidencia |
| --- | --- | --- | --- |
| 1 | Instalar y vincular el conector, iniciar sesión en Codex aislado, vincular la carpeta de prueba y sincronizar el kit. | Pasa | El gestor local registró la PC conectada, el kit 1.2.1, la sesión iniciada en Codex y el control local confiable. Se vinculó la carpeta de prueba. La ventana de Revit y el MCP confirmaron la copia activa para la sesión #1. |
| 2 | Proponer el reparto en el panel, confirmar el plan, duplicar vistas, crear la hoja y colocar los viewports con aprobación. Exportar PDF y PNG, cerrar y verificar las versiones, el informe y la lección. | En curso | La sesión #1 confirmó la copia y se detuvo durante la lectura de la skill. La sesión #2 incluyó la skill en el pedido, inventarió 35 vistas y propuso la lámina T063 con dos plantas a 1:100. La sesión #3 registró cinco aprobaciones, creó la lámina 193799 y verificó los viewports 193814 y 193815. El 07/12, con Revit cerrado, el RVT de prueba en disco conservaba su huella inicial. La sesión #4 reconstruyó la lámina en la copia verificada. Se guardó el RVT y se generaron un PDF ISO A1 al 100% y su PNG de 150 ppp. Queda pendiente archivarlos al cerrar la sesión. |
| 3 | Comprobar el bloqueo de `send_code_to_revit` y rechazar `purge_unused` en la confirmación local. | En curso | La sesión #2 confirmó que `send_code_to_revit` no está disponible. La sesión #3 llegó a la tarjeta #6 de `purge_unused`. La sesión #4 llegó a la tarjeta #12 tras la reconstrucción. Queda pendiente el rechazo local. |
| 4 | Analizar la copia DWG, generar y subir el XLSX. Proponer ítems del cómputo en un presupuesto de prueba, aprobarlos y comprobar la procedencia. | En curso | Presupuesto borrador #1 en el proyecto demo de AutoCAD. Se preparó un DWG de prueba independiente a partir de la copia usada en T-060 y se vinculó su carpeta. Queda pendiente cotejarlo con el dibujo activo y correr el cálculo. |
| 5 | Registrar duración y tokens de cada sesión. | En curso | Se recuperaron los tiempos y tokens de las sesiones Revit #1 y #2. El último evento registrado de la sesión #3 ocurrió a los 299 s. |

## Documentos y huellas

Antes de cada operación que escriba en CAD, cotejá la ruta activa con la copia que confirmó Leo. Identificá originales y copias con alias. Medí SHA-256 de los originales antes y después del piloto.

| Documento | SHA-256 inicial | SHA-256 final |
| --- | --- | --- |
| Original Revit | `936bd67176d247ab1ea2b65c7e2eee7fcb2998ed756eac299937f54c0de5cb31` | Pendiente |
| Copia Revit | `936bd67176d247ab1ea2b65c7e2eee7fcb2998ed756eac299937f54c0de5cb31` | `4132887dafb265e5251a8c6f180f072b01f5b7204acd5586aa3d5c82f6380261` tras guardar la lámina |
| DWG de referencia del ensayo AutoCAD (copia de T-060) | `11b0620bb681dd776241261bcd0a3c251a9f1ebc10385ec8b97fde382d4a5f89` | Pendiente |

## Duración y consumo

| Disciplina | Sesión | Duración | Tokens de entrada | Tokens de salida |
| --- | --- | --- | --- | --- |
| Revit | #1 · comprobación inicial | 34,9 s | 140.249 | 721 |
| Revit | #2 · inventario y propuesta | 60,5 s | 151.965 | 1.672 |
| Revit | #3 · armado interrumpido | 299 s hasta el último evento | Sin dato al cierre | Sin dato al cierre |
| AutoCAD | Pendiente | | | |

## Hallazgos

- El gestor recuperó las cinco tarjetas aprobadas del armado #3. Tras el apagado la sesión persistía como activa con la tarjeta #6 pendiente. Se la interrumpió desde el panel el 07/12. El flujo de recuperación de sesiones tras un reinicio queda como posible tarea.
- El inventario #2 dejó el informe en la versión #2 de Bitácora y una lección en borrador. Corresponden al inventario previo al armado y están fuera del indicador de entrega PDF/PNG de la lámina.

- El 04/12 se cotejó la ruta activa y se verificaron las huellas antes de cada una de las cinco aprobaciones de Revit. La lectura del 07/12 dio la misma huella para el original. Falta el cotejo al cierre del piloto.
- Revit devolvió la respuesta anterior en la segunda duplicación y en la segunda colocación. La sesión verificó las escrituras mediante inventarios nuevos.

- La PC se anunciaba al gestor antes de descargar el kit. Se movió la sincronización al inicio de cada conexión. La reconexión del piloto instaló el kit 1.2.1.
- La interfaz de Revit imprimió la hoja activa mediante Microsoft Print to PDF. Poppler generó el PNG de 4.967 × 3.508 px. Se vieron las dos plantas completas y separadas. El rótulo de muestra dejó campos genéricos y el logo se rasterizó con artefactos.
