"""Hechos de cada agente despierto, para el supervisor (fase 7): registro/hechos/<agente>.json, escrito de forma atómica.

{"terminado": bool,       # el turno terminó y el agente no está trabajando (el motor lo ve "libre")
 "quieto_desde": epoch,   # última actividad de la sesión (transcripción, subagentes o archivo de estado)
 "pendientes": int,       # mensajes que esperan en su cola
 "ultimo": str,           # el último texto que escribió (de ahí el supervisor busca ESPERANDO:)
 "t": epoch}              # cuándo se escribió
Lo escribe el latido cada minuto. Un agente dormido no tiene hechos (no se supervisa: su cola lo despierta).
Solo lee la sesión: nunca escribe en la memoria del agente."""
import json, os, time
from . import sesion, despiertos
from ..comun import identidad


def _ruta(cfg, n):
    return cfg.r("registro", "hechos", f"{n}.json")


def pendientes(cfg, n):
    d = identidad.dir_cola(cfg, n)
    try:
        return len([x for x in os.listdir(d) if x.endswith(".json")])
    except OSError:
        return 0


def de(cfg, n):
    m = sesion.motor(cfg, n)
    return {"terminado": sesion.estado(cfg, n) == "libre", "quieto_desde": sesion.ultima_actividad(cfg, n) or 0,
            "pendientes": pendientes(cfg, n), "ultimo": (m.ultimo_texto(cfg, n) or "")[-2000:], "t": time.time()}


def escribir(cfg):
    """Escribe los hechos de los despiertos y borra los de los que no tienen sesión. Devuelve {agente: hechos}."""
    os.makedirs(cfg.r("registro", "hechos"), exist_ok=True)
    res = {}
    for n in cfg.nombres():
        ruta = _ruta(cfg, n)
        if not sesion.abierta(cfg, n):
            try:
                os.remove(ruta)
            except OSError:
                pass
            continue
        h = de(cfg, n)
        with open(ruta + ".tmp", "w") as f:
            json.dump(h, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
        res[n] = h
    return res
