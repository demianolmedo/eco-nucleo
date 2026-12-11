"""Credenciales en el Secret Service de Linux (GNOME Keyring, KWallet...) con `secret-tool` (libsecret). Misma interfaz que
mac/llavero.py: guardar, leer, borrar.

- El valor NUNCA va en los argumentos (E3): `secret-tool store` lo lee por stdin.
- Atributos: servicio `agentesnexo.<slug>`, cuenta `<quién>.<clase>`.
- Sin `secret-tool` o sin Secret Service corriendo (un servidor o una máquina sin sesión gráfica), `disponible()` da False y
  mac/credenciales.py usa el archivo 600 en credenciales/, como en la configuración versión 1."""
import shutil, subprocess
from .. import plataforma
from ..mac.llavero import servicio, _cuenta


def _bin():
    return plataforma.buscar("secret-tool")


def disponible(cfg=None):
    if cfg is not None and ((cfg.d.get("pruebas") or {}).get("llavero_linux") is False):
        return False
    b = _bin()
    if not b:
        return False
    try:  # una búsqueda vacía: devuelve 0 o 1 si el servicio responde; otra cosa (o un error) si no hay Secret Service
        r = subprocess.run([b, "search", "servicio", "agentesnexo.prueba-disponible"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode in (0, 1) and "error" not in (r.stderr or "").lower()


def guardar(cfg, quien, clase, valor):
    if not valor or any(c in valor for c in "\n\r\0"):
        raise ValueError("credencial vacía o con saltos de línea")
    args = [_bin(), "store", f"--label=AgentesNexo {servicio(cfg)} {_cuenta(quien, clase)}",
            "servicio", servicio(cfg), "cuenta", _cuenta(quien, clase)]
    subprocess.run(args, input=valor, capture_output=True, text=True, timeout=30)
    return leer(cfg, quien, clase) == valor


def leer(cfg, quien, clase):
    """El valor, o '' si no existe. Nunca lo escribe en ningún lado."""
    b = _bin()
    if not b:
        return ""
    r = subprocess.run([b, "lookup", "servicio", servicio(cfg), "cuenta", _cuenta(quien, clase)], capture_output=True, text=True, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else ""


def borrar(cfg, quien, clase):
    b = _bin()
    if not b:
        return False
    return subprocess.run([b, "clear", "servicio", servicio(cfg), "cuenta", _cuenta(quien, clase)], capture_output=True, timeout=30).returncode == 0
