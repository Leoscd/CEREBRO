"""Controles locales de rutas, comandos y herramientas aprobables."""
import json
import os
import re
import shlex
import sys
from pathlib import Path, PureWindowsPath

if __package__:
    from .carpetas import dentro
else:
    from carpetas import dentro

REVIT_LECTURA = frozenset({
    "get_project_info", "get_current_view_info", "export_elements_data",
    "get_available_family_types", "get_current_view_elements",
})
REVIT_EDICION = frozenset({
    "create_text_note", "delete_elements", "purge_unused",
    "create_sheet", "duplicate_view", "place_viewport",
})
REVIT_EXPORTACION = frozenset({"get_project_info", "batch_export"})
AUTOCAD_LECTURA = frozenset({"analizar", "computo"})
_NOMBRES_CAD_DEL_HOOK = {"revit_mcp": "revit-mcp", "motor_autocad": "motor-autocad"}
BORRADOS = frozenset({"delete_elements", "purge_unused"})
_COMANDO = re.compile(r"(?:Get-Content|Get-ChildItem|Test-Path) -LiteralPath '([^'\r\n]+)'", re.IGNORECASE)
_TEXTO = re.compile(
    r"Set-Content -NoNewline -LiteralPath '([A-Za-z0-9_-][A-Za-z0-9_.-]{0,90}\.txt)'"
    r" -Value '[ A-Za-z0-9_,.:-]{1,160}'", re.IGNORECASE,
)
_CAMBIO = re.compile(r"\*\*\* (Add File|Update File|Delete File|Move to): (.+)")
_ESPECIALES = {".git", ".codex", ".agents", ".env", ".gsp-sesiones"}
_CAD = {".rvt", ".rfa", ".dwg", ".dxf", ".skp"}


class Politica:
    def __init__(self, raiz, disciplina, *, exportacion=None):
        self.raiz = Path(raiz).resolve(strict=True)
        self.disciplina = disciplina
        self.exportacion = dentro(self.raiz, exportacion, existe=True) if exportacion is not None else None

    def _archivo_editable(self, ruta):
        local = dentro(self.raiz, ruta)
        if (any(p.casefold() in _ESPECIALES for p in local.relative_to(self.raiz).parts)
                or local.suffix.casefold() in _CAD):
            raise ValueError("La operación no admite editar ese archivo.")
        return local

    def parche(self, cambios, grant_root):
        if self.exportacion is not None or not isinstance(cambios, list) or not cambios:
            return None
        try:
            if grant_root is not None:
                dentro(self.raiz, grant_root)
            rutas = []
            borrar = False
            for cambio in cambios:
                modo = cambio["kind"]
                tipo = modo["type"]
                if tipo not in ("add", "update", "delete"):
                    return None
                rutas.append(str(self._archivo_editable(cambio["path"])))
                if modo.get("movePath") is not None:
                    rutas.append(str(self._archivo_editable(modo["movePath"])))
                borrar |= tipo == "delete"
        except (KeyError, OSError, RuntimeError, TypeError, ValueError):
            return None
        return {"ruta": "\n".join(rutas)}, borrar

    def comando(self, comando, cwd):
        if not isinstance(comando, str):
            return None
        crear = _TEXTO.fullmatch(comando)
        if crear and self.exportacion is not None:
            return None
        m = crear or _COMANDO.fullmatch(comando)
        if not m:
            return None
        try:
            base = dentro(self.raiz, cwd, existe=True)
            if crear:
                ruta = self._archivo_editable(base / m[1])
                if PureWindowsPath(m[1]).is_reserved() or ruta.exists():
                    return None
            else:
                ruta = dentro(self.raiz, base / m[1])
        except (OSError, RuntimeError, ValueError):
            return None
        return {"comando": comando, "ruta": str(ruta)}, False

    def mcp(self, servidor, herramienta, argumentos):
        if not isinstance(argumentos, dict):
            return None
        if self.exportacion is not None:
            if self.disciplina != "revit" or servidor != "revit-mcp" or herramienta not in REVIT_EXPORTACION:
                return None
            if herramienta == "batch_export":
                if set(argumentos) - {"format", "exportPath", "sheetIds"}:
                    return None
                formato = argumentos.get("format")
                if formato not in ("IFC", "PDF"):
                    return None
                ids = argumentos.get("sheetIds", [])
                if not isinstance(ids, list) or any(type(id_) is not int or id_ <= 0 for id_ in ids):
                    return None
                if formato == "IFC" and ids:
                    return None
                try:
                    destino = dentro(self.exportacion, argumentos.get("exportPath"), existe=True)
                except (OSError, RuntimeError, ValueError):
                    return None
                if destino != self.exportacion / formato.lower() or not destino.is_dir():
                    return None
            return {"herramienta": herramienta, "objetivo": str(self.raiz), "argumentos": argumentos}, False
        if self.disciplina == "revit" and servidor == "revit-mcp":
            if herramienta in REVIT_LECTURA | REVIT_EDICION:
                return {"herramienta": herramienta, "objetivo": str(self.raiz), "argumentos": argumentos}, (
                    herramienta in BORRADOS
                )
        if (self.disciplina == "autocad" and servidor == "motor-autocad"
                and herramienta in AUTOCAD_LECTURA and not argumentos):
            return {"herramienta": herramienta, "objetivo": str(self.raiz), "argumentos": argumentos}, False
        return None


def confirmar_borrado(objetivo):
    if os.name != "nt":
        return False
    from ctypes import windll

    return windll.user32.MessageBoxW(
        None, f"¿Confirmás el borrado en {objetivo}?", "Confirmación local de GSP", 0x34 | 0x100,
    ) == 6


def comando_hook():
    argumentos = [sys.executable, "-B", str(Path(__file__).resolve())]
    if os.name != "nt":
        return shlex.join(argumentos)
    return "& " + " ".join("'" + a.replace("'", "''") + "'" for a in argumentos)


def instalar_hook(casa):
    ruta = casa / "hooks.json"
    datos = {"hooks": {"PreToolUse": [{"matcher": ".*", "hooks": [{
        "type": "command", "command": comando_hook(), "timeout": 10,
    }]}]}}
    if ruta.is_symlink():
        raise ValueError("El archivo de controles locales no puede ser un enlace.")
    if ruta.is_file():
        if json.loads(ruta.read_text(encoding="utf-8")) != datos:
            raise ValueError("El perfil aislado ya tiene controles distintos. Revisalos en Codex.")
    else:
        with ruta.open("x", encoding="utf-8") as salida:
            json.dump(datos, salida, ensure_ascii=False, indent=2)
    return ruta


def politica_hook(evento, raiz, disciplina, exportacion=None):
    politica = Politica(raiz, disciplina, exportacion=exportacion)
    cwd = str(dentro(politica.raiz, evento.get("cwd"), existe=True))
    nombre = evento.get("tool_name")
    datos = evento.get("tool_input")
    if not isinstance(datos, dict):
        return False
    if nombre == "Bash":
        return bool(politica.comando(datos.get("command"), cwd))
    if nombre == "apply_patch":
        comando = datos.get("command")
        if not isinstance(comando, str):
            return False
        lineas = comando.splitlines()
        if len(lineas) < 3 or lineas[0] != "*** Begin Patch" or lineas[-1] != "*** End Patch":
            return False
        cambios = []
        for linea in lineas[1:-1]:
            if m := _CAMBIO.fullmatch(linea):
                if m[1] not in ("Add File", "Update File"):
                    return False
                cambios.append({"path": m[2], "kind": {"type": "add" if m[1] == "Add File" else "update"}})
        return bool(politica.parche(cambios, None))
    if isinstance(nombre, str) and nombre.startswith("mcp__"):
        _, _, herramienta = nombre.partition("mcp__")
        servidor, _, herramienta = herramienta.partition("__")
        servidor = _NOMBRES_CAD_DEL_HOOK.get(servidor, servidor)
        return bool(politica.mcp(servidor, herramienta, datos))
    return False


def _hook():
    try:
        entrada = json.load(sys.stdin)
        permitido = politica_hook(entrada, os.environ["GSP_RAIZ_SESION"], os.environ["GSP_DISCIPLINA"],
                                  os.environ.get("GSP_EXPORTACION_RVT"))
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        permitido = False
    if not permitido:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "Acción fuera de la política local del conector.",
        }}))


if __name__ == "__main__":
    _hook()
