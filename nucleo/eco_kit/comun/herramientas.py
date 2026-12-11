"""Catálogo de herramientas (fase 3, PLAN 2.5 y DISENO 7.3): lee herramientas/catalogo.json y resuelve qué habilita
cada herramienta encendida de un agente.

Regla: una herramienta solo RESTRINGE lo que el nivel y la política ya permiten; nunca amplía. Un agente de la
configuración versión 1 (sin la lista `herramientas`) queda como en el kit: todo lo que su rol permite.
"""
import json, os, sys

_cache = {}


def ruta_catalogo():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "herramientas", "catalogo.json")


def catalogo(ruta=None):
    ruta = ruta or ruta_catalogo()
    try:
        m = os.stat(ruta).st_mtime
    except OSError:
        return []
    if _cache.get(ruta, (None,))[0] != m:
        with open(ruta) as f:
            d = json.load(f)
        _cache[ruta] = (m, d.get("herramientas") or [])
    return _cache[ruta][1]


def por_id():
    return {h["id"]: h for h in catalogo()}


def existe(hid):
    return hid in por_id()


def encendidas(a):
    """Ids encendidos del agente, con las fijas siempre; None si el agente es de la versión 1 (sin lista)."""
    lista = a.get("herramientas")
    if not lista:
        return None
    fijas = [h["id"] for h in catalogo() if h.get("fija")]
    return list(dict.fromkeys(fijas + list(lista)))


def resolver(a):
    """{"herramientas": set, "eco": set de tuplas, "archivos": set, "datos": None|"lectura"}; None = sin restricción (v1)."""
    ids = encendidas(a)
    if ids is None:
        return None
    cat = por_id()
    res = {"herramientas": set(), "eco": set(), "archivos": set(), "datos": None}
    for i in ids:
        h = (cat.get(i) or {}).get("habilita") or {}
        res["herramientas"] |= set(h.get("herramientas") or [])
        res["eco"] |= {tuple(x) for x in h.get("eco") or []}
        res["archivos"] |= set(h.get("archivos") or [])
        if h.get("datos"):
            res["datos"] = "lectura"
    return res


# Herramientas del motor que se controlan por catálogo (las demás siguen la política de siempre).
CONTROLADAS = {"WebFetch", "WebSearch", "SendMessage", "ListAgents", "CronCreate", "CronDelete", "CronList", "ScheduleWakeup"}
ECO_CONTROLADOS = {("buscar",), ("decir",), ("tarea",), ("cerebro", "revisar"), ("cerebro", "pendientes")}


def permite_herramienta(a, tool):
    r = resolver(a)
    return r is None or tool not in CONTROLADAS or tool in r["herramientas"]


def permite_eco(a, sub):
    """sub: tupla con el subcomando de eco (por ejemplo ("decir",) o ("cerebro", "revisar"))."""
    r = resolver(a)
    if r is None:
        return True
    clave = next((c for c in ECO_CONTROLADOS if tuple(sub[:len(c)]) == c), None)
    return clave is None or any(tuple(sub[:len(e)]) == e for e in r["eco"])


def listar(cfg, a=None):
    """Filas para la API (/v1/herramientas): el catálogo con si está encendida para el agente."""
    ids = set(encendidas(a) or []) if a else set()
    return [{"id": h["id"], "nombre": h["nombre"], "grupo": h["grupo"], "que_permite": h["que_permite"], "disponible": h.get("disponible", True),
             "solo_lectura": bool(h.get("solo_lectura")), "fija": bool(h.get("fija")), "encendida": (h["id"] in ids) if a else None}
            for h in catalogo()]


def main(argv):
    for h in catalogo():
        print(f"{h['id']:16} {h['grupo']:8} {h['nombre']}")
    return 0
