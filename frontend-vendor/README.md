# Bibliotecas de los visores

Usar Node 22 y un checkout con LF. Desde la raíz, ejecutar
`python -m scripts.verificar_bundle`. Instala el lock en un temporal sin
scripts, compila dos veces y compara todos los bytes con los publicados.

Para regenerar, copiar frontend-vendor sin node_modules a un directorio de
trabajo vacío, conservando el nombre de la carpeta. Dentro de la copia correr
`npm ci --ignore-scripts --no-audit --no-fund` y `node build.mjs`. Revisar
y reemplazar los dos árboles completos desde ../app/static/bundles.
No versionar node_modules. Toda actualización requiere revisar el lock,
las licencias y los avisos antes de publicar.

Cada manifiesto cubre todo el lock (incluye herramientas y binarios
opcionales de esbuild, que comparten MIT), no solo el código usado por
esa entrada. Las rutas distinguen versiones anidadas. Los hashes SHA-256
cubren los archivos de salida excepto el propio manifiesto. Se distribuyen
los WASM de navegador, no el de Node. La entrada de modelos no usa nubes
de puntos: se verifica que no quede ningún import externo tras el build.

Los avisos salen de los paquetes npm. Para isarray se usa el README.
Los tres paquetes de That Open y @nodable/entities declaran MIT sin incluir
LICENSE: se usa el texto MIT de three con el autor declarado por cada uno.
Se elige MIT para jszip. Para pako se adjunta además el aviso Zlib del fuente.
