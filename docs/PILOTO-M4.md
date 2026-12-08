<!-- revisado: 2026-12-08 -->
# Piloto M4

Ensayo en la PC de Leo con un proyecto de prueba. La evidencia usa IDs del gestor y extractos del panel.

| Paso | Recorrido | Resultado | Evidencia |
| --- | --- | --- | --- |
| 1 | Instalar y vincular el conector, iniciar sesión en Codex aislado, vincular la carpeta de prueba y sincronizar el kit. | Pasa | El gestor local registró la PC conectada, el kit 1.2.1, la sesión iniciada en Codex y el control local confiable. Se vinculó la carpeta de prueba. La ventana de Revit y el MCP confirmaron la copia activa para la sesión #1. |
| 2 | Proponer el reparto en el panel, confirmar el plan, duplicar vistas, crear la hoja y colocar los viewports con aprobación. Exportar PDF y PNG, cerrar y verificar las versiones, el informe y la lección. | Pasa | La sesión #1 confirmó la copia y se detuvo durante la lectura de la skill. La sesión #2 incluyó la skill en el pedido, inventarió 35 vistas y propuso la lámina T063 con dos plantas a 1:100. La sesión #3 registró cinco aprobaciones, creó la lámina 193799 y verificó los viewports 193814 y 193815. El 07/12, con Revit cerrado, el RVT de prueba en disco conservaba su huella inicial. La sesión #4 reconstruyó la lámina en la copia verificada. Se guardó el RVT y se generaron un PDF ISO A1 al 100% y su PNG de 150 ppp. La sesión #4 cerró por tiempo de espera sin declarar los archivos. El informe quedó en la versión #3 de Bitácora y la lección #3 en borrador. El conector archivó las salidas al cerrar la sesión #5. PDF versión #4 y PNG versión #5, ambos con SHA-256 idéntico al archivo local. Informe de Bitácora versión #6 y lección #4 en borrador. |
| 3 | Comprobar el bloqueo de `send_code_to_revit` y rechazar `purge_unused` en la confirmación local. | En curso | La sesión #2 confirmó que `send_code_to_revit` no está disponible. La sesión #3 llegó a la tarjeta #6 de `purge_unused`. El conector registró la decisión tardía de la tarjeta #12. El turno #4 informó timeout, por lo que ese intento no acredita el rechazo local. Queda pendiente repetir la prueba. |
| 4 | Analizar la copia DWG, generar y subir el XLSX. Proponer ítems del cómputo en un presupuesto de prueba, aprobarlos y comprobar la procedencia. | En curso | Presupuesto borrador #1 en el proyecto demo de AutoCAD. La sesión #6 verificó la copia y agotó 600 s al analizar 46.510 entidades. Cerró con informe versión #7. La sesión #7 reintentó con un límite mayor y el turno falló a los 420,2 s. Se preparó una copia de un dibujo más chico de estructura para completar el cómputo. |
| 5 | Registrar duración y tokens de cada sesión. | En curso | Se recuperaron los tiempos y tokens de las sesiones Revit #1 y #2. El último evento registrado de la sesión #3 ocurrió a los 299 s. También se recuperaron duración y tokens para la sesión #4. |

## Documentos y huellas

Antes de cada operación que escriba en CAD, cotejá la ruta activa con la copia que confirmó Leo. Identificá originales y copias con alias. Medí SHA-256 de los originales antes y después del piloto.

| Documento | SHA-256 inicial | SHA-256 final |
| --- | --- | --- |
| Original Revit | `936bd67176d247ab1ea2b65c7e2eee7fcb2998ed756eac299937f54c0de5cb31` | `936bd67176d247ab1ea2b65c7e2eee7fcb2998ed756eac299937f54c0de5cb31` tras la entrega |
| Copia Revit | `936bd67176d247ab1ea2b65c7e2eee7fcb2998ed756eac299937f54c0de5cb31` | `4132887dafb265e5251a8c6f180f072b01f5b7204acd5586aa3d5c82f6380261` tras guardar la lámina |
| DWG de referencia del ensayo AutoCAD (copia de T-060) | `11b0620bb681dd776241261bcd0a3c251a9f1ebc10385ec8b97fde382d4a5f89` | `11b0620bb681dd776241261bcd0a3c251a9f1ebc10385ec8b97fde382d4a5f89` tras la sesión #6 |
| Copia DWG | `11b0620bb681dd776241261bcd0a3c251a9f1ebc10385ec8b97fde382d4a5f89` al copiar | `20ae4b9005ac85da170cda0775fa182fadb5562fac9e964bad528ea964c79f4a` antes y después de la sesión #6 |
| DWG de estructura de prueba y su copia | `e3dde2c3a295078215bc3911a5133ecdadab22c7ee188b2679f60e5d9ff58c5` | Pendiente |

## Duración y consumo

| Disciplina | Sesión | Duración | Tokens de entrada | Tokens de salida |
| --- | --- | --- | --- | --- |
| Revit | #1 · comprobación inicial | 34,9 s | 140.249 | 721 |
| Revit | #2 · inventario y propuesta | 60,5 s | 151.965 | 1.672 |
| Revit | #3 · armado interrumpido | 299 s hasta el último evento | Sin dato al cierre | Sin dato al cierre |
| Revit | #4 · armado y espera de confirmación | 1.246,6 s | 670.906 | 2.176 |
| General | #5 · cierre y archivo de la lámina Revit | 11,9 s | 19.592 | 304 |
| AutoCAD | #6 · análisis agotó el tiempo de espera | 618,1 s | 781.871 | 1.757 |
| AutoCAD | #7 · reintento con turno fallido | 420,2 s | 670.302 | 1.467 |

## Hallazgos

- Antes del cómputo, la copia DWG ya había cambiado en disco respecto de su creación. A las 19:03 ART del 07/12, inmediatamente antes de iniciar el motor, la copia tenía la huella `20ae4b9005ac85da170cda0775fa182fadb5562fac9e964bad528ea964c79f4a`. La fuente de prueba conservó su huella inicial.

- La confirmación local de la sesión #4 llegó fuera del tiempo de espera del turno. El informe de cierre no declaró entregables. Los dos archivos en disco se conservaron y se archivaron automáticamente al cerrar la sesión #5.

- El gestor recuperó las cinco tarjetas aprobadas del armado #3. Tras el apagado la sesión persistía como activa con la tarjeta #6 pendiente. Se la interrumpió desde el panel el 07/12. El flujo de recuperación de sesiones tras un reinicio queda como posible tarea.
- El inventario #2 dejó el informe en la versión #2 de Bitácora y una lección en borrador. Corresponden al inventario previo al armado y están fuera del indicador de entrega PDF/PNG de la lámina.

- Se cotejó la ruta activa y se verificaron las huellas antes de cada una de las cinco aprobaciones de Revit del 04/12. La lectura del 07/12, al cierre de la entrega, dio la misma huella para el original.
- Revit devolvió la respuesta anterior en la segunda duplicación y en la segunda colocación. La sesión verificó las escrituras mediante inventarios nuevos.

- La PC se anunciaba al gestor antes de descargar el kit. Se movió la sincronización al inicio de cada conexión. La reconexión del piloto instaló el kit 1.2.1.
- La interfaz de Revit imprimió la hoja activa mediante Microsoft Print to PDF. Poppler generó el PNG de 4.967 × 3.508 px. Se vieron las dos plantas completas y separadas. El rótulo de muestra dejó campos genéricos y el logo se rasterizó con artefactos.
