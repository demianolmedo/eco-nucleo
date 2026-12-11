"""Credenciales en el llavero de macOS (fase 3, PLAN 2.2 y S13 de la fase 1).

- Siempre con /usr/bin/security: el mismo binario guarda y lee, así macOS no pregunta (S13, confirmado desde launchd).
- El valor NUNCA va en los argumentos de un proceso (E3): se guarda con `security -i`, que lee la orden por stdin.
- Una entrada por credencial: servicio `agentesnexo.<slug>`, cuenta `<quién>.<clase>`.
- Las pruebas usan un llavero aparte (`pruebas.llavero` en la configuración), nunca el del usuario.
"""
import re, subprocess

SECURITY = "/usr/bin/security"
NO_EXISTE = 44


def servicio(cfg):
    return f"agentesnexo.{cfg.slug}"


def _llavero(cfg):
    return ((cfg.d.get("pruebas") or {}).get("llavero")) or None


def _cuenta(quien, clase):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", quien) or clase not in ("modelo", "bot", "dueno"):
        raise ValueError("credencial: quién o clase no válidos")
    return f"{quien}.{clase}"


def _comillas(v):
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def guardar(cfg, quien, clase, valor):
    if not valor or any(c in valor for c in "\n\r\0"):
        raise ValueError("credencial vacía o con saltos de línea")
    orden = f"add-generic-password -U -a {_comillas(_cuenta(quien, clase))} -s {_comillas(servicio(cfg))} -w {_comillas(valor)}"
    if _llavero(cfg):
        orden += " " + _comillas(_llavero(cfg))
    r = subprocess.run([SECURITY, "-i"], input=orden + "\n", capture_output=True, text=True, timeout=30)
    # `security -i` devuelve 0 aunque falle la orden: se comprueba leyendo
    return leer(cfg, quien, clase) == valor


def leer(cfg, quien, clase):
    """El valor, o '' si no existe. Nunca lo escribe en ningún lado."""
    args = [SECURITY, "find-generic-password", "-a", _cuenta(quien, clase), "-s", servicio(cfg), "-w"]
    if _llavero(cfg):
        args.append(_llavero(cfg))
    r = subprocess.run(args, capture_output=True, text=True, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else ""


def borrar(cfg, quien, clase):
    args = [SECURITY, "delete-generic-password", "-a", _cuenta(quien, clase), "-s", servicio(cfg)]
    if _llavero(cfg):
        args.append(_llavero(cfg))
    return subprocess.run(args, capture_output=True, text=True, timeout=30).returncode == 0
