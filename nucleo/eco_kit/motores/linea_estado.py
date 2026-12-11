"""Script de la línea de estado (fase 8b, PLAN 2.8): el motor le pasa por la entrada estándar un JSON que, en las suscripciones
Pro, Max y Ultra, trae `rate_limits.five_hour` y `rate_limits.seven_day` ({used_percentage 0-100, resets_at en segundos Unix};
la documentación de la línea de estado del motor, leída el 27-nov; la URL está en PLAN 2.8). Lo deja en <raíz>/registro/cupo/<cuenta>.json para el medidor y escribe una
línea corta (la sesión no la ve nadie: la app muestra el medidor; con ECO_LINEA_MUDA=1 no escribe nada). No llama a ningún
servicio ni toca el token: solo guarda lo que el motor ya le dio.

Uso (lo pone el perfil del agente en `statusLine`): `eco cupo linea`. La cuenta sale de ECO_CUENTA o, en la sesión de un agente,
de su cuenta activa (ECO_AGENTE y ECO_RAIZ los pone `eco sesion dentro`)."""
import json, os, sys, time

VENTANAS = ("five_hour", "seven_day")


def extraer(datos):
    """Solo las ventanas de cupo, con su porcentaje y su renovación. Nada más del JSON de la sesión."""
    rl = (datos or {}).get("rate_limits") or {}
    res = {}
    for v in VENTANAS:
        w = rl.get(v) or {}
        pct, renueva = w.get("used_percentage"), w.get("resets_at")
        if isinstance(pct, (int, float)) and isinstance(renueva, (int, float)):
            res[v] = {"used_percentage": max(0.0, min(float(pct), 100.0)), "resets_at": int(renueva)}
    return res


def guardar(raiz, cuenta, ventanas, ahora=None):
    d = os.path.join(raiz, "registro", "cupo")
    os.makedirs(d, mode=0o700, exist_ok=True)
    ruta = os.path.join(d, f"{cuenta}.json")
    with open(ruta + ".tmp", "w") as f:
        json.dump({"cuenta": cuenta, "t": ahora or time.time(), "ventanas": ventanas}, f)
    os.replace(ruta + ".tmp", ruta)
    return ruta


def main(argv=None):
    raiz, cuenta = os.environ.get("ECO_RAIZ"), os.environ.get("ECO_CUENTA")
    if raiz and not cuenta and os.environ.get("ECO_AGENTE"):
        try:
            from ..comun import config, cuentas
            cuenta = cuentas.activa(config.cargar(raiz), os.environ["ECO_AGENTE"])[0]
        except Exception:
            cuenta = None
    cuenta = cuenta or "principal"
    try:
        datos = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        datos = {}
    v = extraer(datos)
    if raiz and v and cuenta.replace("-", "").isalnum():
        guardar(raiz, cuenta, v)
    partes = [f"{'5 h' if k == 'five_hour' else 'semana'} {x['used_percentage']:.0f}%" for k, x in v.items()]
    if not os.environ.get("ECO_LINEA_MUDA"):
        print(" · ".join(partes) or "")
    return 0
