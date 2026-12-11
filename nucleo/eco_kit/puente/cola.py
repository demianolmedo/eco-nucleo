"""Cola de entrada del puente (E14): por agente, con tope de largo; y tope de mensajes por remitente y por hora."""
import json, os, time

COLA_MAX = 100
POR_HORA = 30


def _dir(cfg, agente):
    return cfg.r("registro", "puente", agente)


def _hora(cfg, agente):
    return os.path.join(_dir(cfg, agente), "por-hora.json")


def contar_y_permitir(cfg, agente, uid, ahora=None):
    """True si el remitente no pasó el tope de la hora (y lo cuenta)."""
    ahora = ahora or time.time()
    os.makedirs(_dir(cfg, agente), mode=0o700, exist_ok=True)
    try:
        d = json.load(open(_hora(cfg, agente)))
    except (OSError, ValueError):
        d = {}
    marcas = [t for t in d.get(str(uid), []) if ahora - t < 3600]
    if len(marcas) >= POR_HORA:
        return False
    d[str(uid)] = marcas + [ahora]
    with open(_hora(cfg, agente) + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(_hora(cfg, agente) + ".tmp", _hora(cfg, agente))
    return True


def poner(cfg, agente, m):
    d = os.path.join(_dir(cfg, agente), "cola")
    os.makedirs(d, mode=0o700, exist_ok=True)
    if len(os.listdir(d)) >= COLA_MAX:
        return False
    with open(os.path.join(d, f"{m['update_id']:012d}.json"), "w") as f:
        json.dump(m, f, ensure_ascii=False)
    return True


def pendientes(cfg, agente):
    d = os.path.join(_dir(cfg, agente), "cola")
    try:
        return [os.path.join(d, x) for x in sorted(os.listdir(d)) if x.endswith(".json")]
    except OSError:
        return []
