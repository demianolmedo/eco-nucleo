"""Historial de conversaciones (sección Conversaciones de la app; decisión del dueño del 10-dic: la isla muestra las
últimas 5 y "Ver todo" abre la app con el historial completo).

Sale de registro/turnos/<agente>.jsonl (comun/relevo.py), donde queda TODO pedido: los respondidos, los que fallaron,
los que pidieron permiso y los que recibieron "Ahora no", con su canal y su estado. Un pedido que cambió de estado tiene
varias líneas con el mismo "id": acá es una sola fila, con el último estado y su historia. Solo lectura."""
import datetime
from . import relevo

TOPE_LISTA = 160          # caracteres del pedido en la lista (completo al abrir la conversación)


def _iso(t):
    try:
        return datetime.datetime.fromtimestamp(float(t), datetime.timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def conversaciones(cfg, agente=None):
    """[fila], la más nueva primero. Cada fila: {id, agente, nombre_visible, canal, estado, motor, cuando, inicio, dia,
    pedido, respuesta, pasos, error, historia: [{estado, cuando}]}. `id` es "<agente>-<n del primer turno>"."""
    nombres = {a["nombre"]: a["identidad"]["nombre_visible"] for a in cfg.agentes}
    filas = []
    for ag in ([agente] if agente else cfg.nombres()):
        grupos, orden = {}, []
        for t in relevo.turnos(cfg, ag):
            clave = t.get("id") or f"n{t['n']}"
            if clave not in grupos:
                grupos[clave] = []
                orden.append(clave)
            grupos[clave].append(t)
        for clave in orden:
            ts = grupos[clave]
            ultimo, primero = ts[-1], ts[0]
            pedido = ultimo.get("pedido") or primero.get("pedido") or ""
            cuando = ultimo.get("cuando")
            filas.append({
                "id": f"{ag}-{primero['n']}", "agente": ag, "nombre_visible": nombres.get(ag, ag),
                "canal": ultimo.get("canal") or primero.get("canal") or "otro", "estado": ultimo.get("estado", "hecho"),
                "motor": ultimo.get("motor"), "cuando": _iso(cuando), "inicio": _iso(primero.get("inicio") or primero.get("cuando")),
                "dia": (_iso(cuando) or "")[:10], "pedido": pedido, "pedido_corto": pedido[:TOPE_LISTA],
                "respuesta": ultimo.get("respuesta") or "", "pasos": ultimo.get("pasos") or [], "error": ultimo.get("error"),
                "historia": [{"estado": x.get("estado", "hecho"), "cuando": _iso(x.get("cuando"))} for x in ts],
                "_t": cuando or 0,
            })
    filas.sort(key=lambda f: -float(f["_t"] or 0))
    for f in filas:
        f.pop("_t", None)
    return filas


def una(cfg, cid):
    ag, _, n = cid.rpartition("-")
    if ag not in cfg.nombres() or not n.isdigit():
        return None
    return next((f for f in conversaciones(cfg, ag) if f["id"] == cid), None)
