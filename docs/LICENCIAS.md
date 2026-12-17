# Conversión de DWG

La imagen compila [GNU LibreDWG 0.15](https://ftp.gnu.org/gnu/libredwg/libredwg-0.15.tar.xz) sin modificar sus fuentes, bajo GPL-3.0-or-later. El Dockerfile verifica el SHA-256 `0be320387464f1ef272cd0fdfe89ef3cebe2f9e01de53371a98e4baf6e7784ac`.

El worker ejecuta `dwg2dxf` como programa independiente. Intercambia archivos DWG y DXF por disco y aplica límites de memoria y tiempo. En Linux el proceso usa seccomp para impedir la apertura de sockets. La compilación usa `dxf2dwg` para generar un plano de prueba. El navegador recibe el DXF y usa el visor local.

Si se redistribuye la imagen, incluir la licencia y el código fuente correspondiente de LibreDWG conforme a su GPL.
