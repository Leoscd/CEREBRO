"""Guarda el token con el backend de Credential Manager de Windows."""

SERVICIO = "GSP-Conector"


class CredencialesWindows:
    def _almacen(self):
        from keyring.backends.Windows import WinVaultKeyring

        return WinVaultKeyring()

    def leer(self, servidor):
        return self._almacen().get_password(SERVICIO, servidor)

    def guardar(self, servidor, token):
        self._almacen().set_password(SERVICIO, servidor, token)

    def borrar(self, servidor):
        almacen = self._almacen()
        if almacen.get_password(SERVICIO, servidor) is not None:
            almacen.delete_password(SERVICIO, servidor)
