"""Cuentas y modelos (fase 8b, PLAN 2.8): qué cuenta usa cada agente ahora, alta y baja, y el estado para la API.

- La configuración guarda `cuentas[]` (id, tipo, etiqueta, motor: nunca la credencial) y, por agente, `respaldo[]`: la lista
  ordenada de pares {cuenta, modelo}. La primera es el plan A (la principal); las demás, el orden de respaldo.
- La cuenta activa de cada agente vive en registro/cuentas/activa.json (la cambia solo comun/cambio_cuenta.py, entre turnos).
- Una suscripción inicia sesión con el flujo oficial del motor en su carpeta propia (la app no ve la contraseña ni el token).
  Una clave va al llavero, una entrada por cuenta (E19). Quitar una cuenta borra esa entrada y saca la cuenta de los respaldos.
"""
import json, os, time



def es_clave(tipo):
    """Los tipos los declara cada adaptador (TIPOS_CUENTA); los de clave de API empiezan con "clave-" (PLAN 2.8)."""
    return str(tipo).startswith("clave-")


def es_suscripcion(tipo):
    from . import config
    return tipo in config.tipos_cuenta() and not es_clave(tipo) and config.tipos_cuenta()[tipo] != tipo


def _ruta(cfg):
    return cfg.r("registro", "cuentas", "activa.json")


def leer_activas(cfg):
    try:
        return json.load(open(_ruta(cfg)))
    except (OSError, ValueError):
        return {}


def guardar_activa(cfg, n, cuenta, modelo, motivo, vuelve=None):
    d = leer_activas(cfg)
    d[n] = {"cuenta": cuenta, "modelo": modelo, "desde": time.time(), "motivo": motivo, "vuelve": vuelve}
    os.makedirs(os.path.dirname(_ruta(cfg)), mode=0o700, exist_ok=True)
    with open(_ruta(cfg) + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(_ruta(cfg) + ".tmp", _ruta(cfg))


def orden(cfg, n):
    """El orden del agente: [(cuenta, modelo)], solo con cuentas que existen."""
    ids = {c["id"] for c in cfg.cuentas}
    return [(r["cuenta"], r.get("modelo")) for r in cfg.agente(n).get("respaldo") or [] if r.get("cuenta") in ids]


def activa(cfg, n):
    """(cuenta, modelo) con la que corre el agente ahora: la del estado si sigue en su orden; si no, la principal. (None, None)
    si el agente no tiene orden de respaldo (usa la configuración de siempre del motor)."""
    o = orden(cfg, n)
    if not o:
        return None, None
    a = leer_activas(cfg).get(n)
    if a and (a["cuenta"], a.get("modelo")) in o:
        return a["cuenta"], a.get("modelo")
    return o[0]


def es_principal(cfg, n):
    o = orden(cfg, n)
    return not o or activa(cfg, n) == o[0]


def motor_de_cuenta(cfg, cuenta):
    from . import config
    t = next((c["tipo"] for c in cfg.cuentas if c["id"] == cuenta), None)
    return config.tipos_cuenta().get(t)


def quitar_de_datos(d, cuenta):
    """Sobre los datos de la configuración (lo usa el plan cuenta-quitar): saca la cuenta y la saca de cada respaldo. Devuelve
    los agentes que la tenían."""
    d["cuentas"] = [c for c in d.get("cuentas") or [] if c["id"] != cuenta]
    tocados = []
    for a in d.get("agentes") or []:
        r = a.get("respaldo") or []
        if any(x.get("cuenta") == cuenta for x in r):
            a["respaldo"] = [x for x in r if x.get("cuenta") != cuenta]
            tocados.append(a["nombre"])
    return tocados


def cambiar_en_datos(d, cuenta, etiqueta=None, principal=False):
    """Renombrar y Hacer principal. "Principal" es la primera de cuentas[] (la que la app propone para un agente nuevo) y, en
    el orden de cada agente que ya la tiene, pasa a ser su plan A (primera de su respaldo, con el modelo que ya tenía)."""
    c = next(x for x in d.get("cuentas") or [] if x["id"] == cuenta)
    if etiqueta is not None:
        c["etiqueta"] = etiqueta
    if principal:
        d["cuentas"] = [c] + [x for x in d["cuentas"] if x["id"] != cuenta]
        for a in d.get("agentes") or []:
            r = a.get("respaldo") or []
            suya = [x for x in r if x.get("cuenta") == cuenta]
            if suya:
                a["respaldo"] = suya[:1] + [x for x in r if x is not suya[0]]
    return d


def borrar_credencial(cfg, cuenta):
    """E19: al quitar una cuenta se borra su entrada del llavero (o su archivo 600). Devuelve True si había algo."""
    from .. import plataforma
    return plataforma.modulo("credenciales").borrar_de_cuenta(cfg, cuenta)


def _por_borrar_ruta(cfg):
    return cfg.r("registro", "cuentas", "por-borrar.json")


def marcar_para_borrar(cfg, cuenta):
    try:
        d = json.load(open(_por_borrar_ruta(cfg)))
    except (OSError, ValueError):
        d = {}
    d[cuenta] = time.time()
    os.makedirs(os.path.dirname(_por_borrar_ruta(cfg)), mode=0o700, exist_ok=True)
    with open(_por_borrar_ruta(cfg), "w") as f:
        json.dump(d, f)


def limpiar_quitadas(cfg):
    """Lo corre el latido: las cuentas que se pidió quitar y que el plan ya sacó de la configuración pierden su credencial
    (E19) y su registro de cupo. Las que siguen en la configuración (plan sin aprobar) esperan; a los 30 días se olvida el pedido."""
    try:
        d = json.load(open(_por_borrar_ruta(cfg)))
    except (OSError, ValueError):
        return []
    ids, hechas = {c["id"] for c in cfg.cuentas}, []
    for cuenta, t in list(d.items()):
        if cuenta not in ids:
            borrar_credencial(cfg, cuenta)
            for f in (f"{cuenta}.json", f"{cuenta}.uso.jsonl"):
                try:
                    os.remove(cfg.r("registro", "cupo", f))
                except OSError:
                    pass
            hechas.append(cuenta)
            d.pop(cuenta)
        elif time.time() - t > 30 * 86400:
            d.pop(cuenta)
    with open(_por_borrar_ruta(cfg), "w") as f:
        json.dump(d, f)
    return hechas


def estado(cfg, ahora=None):
    """Para GET /v1/cuentas: cada cuenta con su medidor y los agentes que la usan ahora."""
    from . import cupo, config
    ahora = ahora or time.time()
    act = {n: activa(cfg, n)[0] for n in cfg.nombres()}
    res = []
    for i, c in enumerate(cfg.cuentas):
        m = cupo.medir(cfg, c["id"], ahora, agotada=cupo.agotada(cfg, c["id"], ahora))
        res.append({"id": c["id"], "tipo": c["tipo"], "etiqueta": c.get("etiqueta", c["id"])[:40], "motor": config.tipos_cuenta()[c["tipo"]],
                    "suscripcion": es_suscripcion(c["tipo"]),
                    "cupo": {"medido": m["medido"], "estimado": m["estimado"], "agotada": m["agotada"],
                             "pct": None if m["pct"] is None else round(m["pct"], 1),
                             "ventanas": {k: {"pct": round(w["pct"], 1), "renueva": w["renueva"]} for k, w in m["ventanas"].items()},
                             "renueva": m["renueva"]},
                    "agentes": sorted(n for n, x in act.items() if x == c["id"])})
    return res
