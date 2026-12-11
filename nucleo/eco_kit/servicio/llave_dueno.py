"""Llave del dueño (PLAN 2.1, principio 3).

- La genera la ventana y la guarda en el llavero del sistema. El núcleo recibe SOLO su huella (sha256 en hexadecimal),
  una sola vez, en el primer arranque (`eco servicio iniciar --huella <hex>`), y nunca la escribe en claro.
- La huella vive en <raíz>/servicio/llave.huella (600). Los perfiles de los agentes niegan leer servicio/ y servicio.json.
- Cada pedido trae `Authorization: Bearer <llave>`; se compara la huella en tiempo constante (hmac.compare_digest).
- Es de mejor esfuerzo, como en el kit: mismo usuario del sistema. Un agente no tiene la llave.
"""
import hashlib, hmac, os, re

HEX = re.compile(r"[0-9a-f]{64}")


def ruta(cfg):
    return cfg.r("servicio", "llave.huella")


def huella_de(llave):
    return hashlib.sha256(llave.encode()).hexdigest()


def guardar_huella(cfg, huella, reemplazar_con=None):
    """Primer arranque. Si ya hay una huella, solo se cambia presentando la llave vieja (reemplazar_con)."""
    if not HEX.fullmatch(huella or ""):
        raise ValueError("la huella es el sha256 de la llave, en hexadecimal (64 caracteres)")
    if os.path.exists(ruta(cfg)):
        if not (reemplazar_con and es_del_dueno(cfg, reemplazar_con)):
            raise PermissionError("ya hay una llave del dueño: para cambiarla hay que presentar la actual")
    os.makedirs(os.path.dirname(ruta(cfg)), mode=0o700, exist_ok=True)
    os.chmod(os.path.dirname(ruta(cfg)), 0o700)
    fd = os.open(ruta(cfg) + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(huella + "\n")
    os.replace(ruta(cfg) + ".tmp", ruta(cfg))


def huella_guardada(cfg):
    try:
        with open(ruta(cfg)) as f:
            h = f.read().strip()
    except OSError:
        return None
    return h if HEX.fullmatch(h) else None


def es_del_dueno(cfg, llave):
    h = huella_guardada(cfg)
    if not h or not isinstance(llave, str) or not llave or len(llave) > 512:
        hmac.compare_digest("0" * 64, "1" * 64)  # mismo trabajo aunque no haya huella
        return False
    return hmac.compare_digest(huella_de(llave), h)


def de_cabecera(valor):
    """La llave de `Authorization: Bearer <llave>`, o None."""
    if not valor or not valor.startswith("Bearer "):
        return None
    v = valor[7:].strip()
    return v if 16 <= len(v) <= 512 and re.fullmatch(r"[\x21-\x7e]+", v) else None
