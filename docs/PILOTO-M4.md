<!-- revisado: 2026-12-04 -->
# Piloto M4

Ensayo en la PC de Leo con un proyecto de prueba. Registrá los IDs de GSP y extractos del panel sin nombres ni rutas de clientes.

| Paso | Recorrido | Resultado | Evidencia |
| --- | --- | --- | --- |
| 1 | Instalar y vincular el conector, iniciar sesión en Codex aislado, vincular la carpeta de prueba y sincronizar el kit. | En curso | La PC piloto se vinculó al gestor local y descargó el kit 1.2.1. Quedan pendientes el acceso a Codex y la vinculación de las copias confirmadas. |
| 2 | Proponer el reparto en el panel, confirmar el plan, duplicar vistas, crear la hoja y colocar los viewports con aprobación. Exportar PDF y PNG, cerrar y verificar las versiones, el informe y la lección. | Pendiente | |
| 3 | Comprobar el bloqueo de `send_code_to_revit` y rechazar `purge_unused` en la confirmación local. | Pendiente | |
| 4 | Analizar la copia DWG, generar y subir el XLSX. Proponer ítems del cómputo en un presupuesto de prueba, aprobarlos y comprobar la procedencia. | Pendiente | |
| 5 | Registrar duración y tokens de cada sesión. | Pendiente | |

## Documentos y huellas

Antes de cada operación que escriba en CAD, cotejá la ruta activa con la copia que confirmó Leo. Identificá originales y copias con alias. Medí SHA-256 de los originales antes y después del piloto.

| Documento | SHA-256 inicial | SHA-256 final |
| --- | --- | --- |
| Original Revit | Pendiente | Pendiente |
| Original AutoCAD | Pendiente | Pendiente |

## Duración y consumo

| Disciplina | Sesión | Duración | Tokens de entrada | Tokens de salida |
| --- | --- | --- | --- | --- |
| Revit | Pendiente | | | |
| AutoCAD | Pendiente | | | |

## Hallazgos

- La PC se anunciaba al gestor antes de descargar el kit. Se movió la sincronización al inicio de cada conexión. La reconexión del piloto instaló el kit 1.2.1.
- El MCP instalado permite inventariar vistas, carátulas y viewports con los comandos habilitados. Para la salida PDF/PNG, el recorrido previsto usa la exportación de Revit desde la interfaz.
