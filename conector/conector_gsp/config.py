"""Preferencias locales. El token se administra por separado."""
import json
import os
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit, urlunsplit


def normalizar_servidor(url):
    url = url.strip()
    if any(c.isspace() or c == "\\" for c in url):
        raise ValueError("Ingresá la URL del gestor sin espacios ni una ruta adicional.")
    p = urlsplit(url)
    if (not p.hostname or p.username is not None or p.password is not None
            or p.path not in ("", "/") or p.query or p.fragment):
        raise ValueError("Ingresá solo la URL base del gestor.")
    local = p.hostname in {"localhost", "127.0.0.1", "::1"}
    if p.scheme != "https" and (p.scheme != "http" or not local):
        raise ValueError("Usá HTTPS para el gestor. HTTP se permite en el servidor local de pruebas.")
    if p.port == 0:
        raise ValueError("Ingresá un puerto válido.")
    host = f"[{p.hostname}]" if ":" in p.hostname else p.hostname
    netloc = f"{host}:{p.port}" if p.port is not None else host
    return urlunsplit((p.scheme, netloc, "", "", ""))


@dataclass(frozen=True)
class Config:
    servidor: str
    nombre: str
    carpetas: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "servidor", normalizar_servidor(self.servidor))
        nombre = self.nombre.strip()
        if not nombre or len(nombre) > 120 or not nombre.isprintable():
            raise ValueError("Ingresá un nombre de equipo de hasta 120 caracteres.")
        object.__setattr__(self, "nombre", nombre)
        if (not isinstance(self.carpetas, dict)
                or any(not isinstance(k, str) or not isinstance(v, str) for k, v in self.carpetas.items())):
            raise ValueError("Las carpetas vinculadas no tienen un formato válido.")

    @property
    def websocket(self):
        return "ws" + self.servidor[4:] + "/conector/ws"


def directorio_local():
    appdata = os.environ.get("APPDATA")
    return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "GSP-Conector"


class ConfigLocal:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.archivo = self.ruta / "config.json"
        self.log = self.ruta / "conector.log"

    def leer(self):
        try:
            datos = json.loads(self.archivo.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if not isinstance(datos, dict) or any(not isinstance(datos.get(k), str) for k in ("servidor", "nombre")):
            raise ValueError("La configuración del conector no es válida.")
        return Config(datos["servidor"], datos["nombre"], datos.get("carpetas", {}))

    def vincular_carpeta(self, codigo, ruta):
        codigo = codigo.strip()
        if not codigo or len(codigo) > 100 or not codigo.isprintable():
            raise ValueError("Ingresá el código del proyecto.")
        carpeta = Path(ruta).resolve(strict=True)
        if not carpeta.is_dir() or carpeta == carpeta.parent:
            raise ValueError("Elegí una carpeta de proyecto específica.")
        config = self.leer()
        if config is None:
            raise ValueError("Vinculá primero este equipo al gestor.")
        self.guardar(replace(config, carpetas=config.carpetas | {codigo: str(carpeta)}))

    def guardar(self, config):
        self.ruta.mkdir(parents=True, exist_ok=True)
        datos = json.dumps(asdict(config), ensure_ascii=False, indent=2)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.ruta, delete=False) as temporal:
            ruta = Path(temporal.name)
            try:
                temporal.write(datos + "\n")
                temporal.close()
                ruta.replace(self.archivo)
            finally:
                ruta.unlink(missing_ok=True)
