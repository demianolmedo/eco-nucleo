"""Limpieza nocturna: en la franja quieta, un agente por vez guarda su handoff, se verifica y recién entonces /clear.
El hook SessionStart le devuelve su handoff (confirmado en la etapa 0). Sin handoff verificado, no se limpia."""
import datetime, json, os, time
from ..comun import handoff
from ..comun.salida import anotar
from . import sesion, candado, decir

ESPERA_HANDOFF_S = 30 * 60


def en_franja(cfg, ahora=None):
    dt = datetime.datetime.fromtimestamp(ahora or time.time(), cfg.zoneinfo())
    hm, (ini, fin) = dt.strftime("%H:%M"), cfg.franja
    return (ini <= hm < fin) if ini <= fin else (hm >= ini or hm < fin)


def _leer(cfg):
    try:
        with open(cfg.r("registro", "limpieza.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def paso(cfg, forzar=False):
    """Avanza un paso la limpieza de esta noche. Devuelve [(agente, qué pasó)] y la lista de problemas."""
    if not (forzar or en_franja(cfg)):
        return [], []
    hoy = datetime.datetime.now(cfg.zoneinfo()).strftime("%Y-%m-%d")
    st, hechos, problemas = _leer(cfg), [], []
    for a in cfg.agentes:
        n = a["nombre"]
        e = st.get(n) or {}
        if not a["limpieza_nocturna"] or (e.get("fecha") == hoy and e.get("fase") == "hecho"):
            continue
        if e.get("fecha") != hoy:
            e = {"fecha": hoy, "fase": "inicio"}
        from . import despiertos
        if not sesion.abierta(cfg, n):
            if despiertos.dormido(cfg, n):  # fase 3: un dormido ya tiene el contexto limpio; no frena a los demás
                st[n] = {"fecha": hoy, "fase": "hecho", "dormido": True}
                continue
        estado = sesion.estado(cfg, n)
        if e["fase"] == "inicio":
            if estado != "libre":
                break  # un agente por vez: se espera a que este quede libre
            r, _ = decir.decir(cfg, n, "Limpieza nocturna: guarda ahora tu handoff con la skill guardar-handoff (reescríbelo completo) y verifícalo con "
                                       "`eco handoff revisar`. Después se va a limpiar tu contexto y vas a recibir ese handoff.", "sistema",
                               marca="[ECO limpieza]", espera_s=5)
            e.update(fase="pedido", pedido=time.time())
            hechos.append((n, f"pedido de handoff ({r})"))
        elif e["fase"] == "pedido":
            ruta = handoff.ruta(cfg, n)
            nuevo = os.path.exists(ruta) and os.path.getmtime(ruta) >= e["pedido"]
            if nuevo and estado == "libre" and not handoff.revisar_uno(cfg, n):
                try:
                    with candado.de(cfg, n, espera_s=5):
                        sesion.motor(cfg, n).limpiar_contexto(cfg, n)
                    e["fase"] = "hecho"
                    hechos.append((n, "contexto limpio"))
                    anotar(cfg.r("registro", "limpieza.log"), f"{n}: handoff verificado y /clear")
                except TimeoutError:
                    pass
            elif time.time() - e["pedido"] > ESPERA_HANDOFF_S:
                e["fase"] = "hecho"
                motivo = "; ".join(handoff.revisar_uno(cfg, n)) or "no lo reescribió"
                problemas.append((f"limpieza-{n}", f"Limpieza nocturna: no se limpió el contexto de {n} porque su handoff no quedó verificado ({motivo})."))
                anotar(cfg.r("registro", "limpieza.log"), f"{n}: sin handoff verificado, no se limpió ({motivo})")
        st[n] = e
        if e["fase"] != "hecho":
            break
    with open(cfg.r("registro", "limpieza.json"), "w") as f:
        json.dump(st, f, indent=1)
    return hechos, problemas
