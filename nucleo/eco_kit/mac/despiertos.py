"""Agentes sin tope, despiertos con tope (fase 3, PLAN 2.6; decisión del dueño).

- `despiertos_max` sesiones abiertas a la vez como máximo (4 por defecto en la configuración versión 2; en la versión 1
  todos los agentes quedan siempre despiertos, como en el kit).
- Despierto: su sesión está abierta. Dormido: su sesión está cerrada, con el handoff guardado y verificado.
- Dormir: se le pide guardar el handoff (skill guardar-handoff), se verifica con handoff.revisar_uno y recién entonces se
  cierra. Nunca a mitad de un turno: solo si el motor lo ve "libre".
- Despertar: se abre su sesión; el hook de arranque del kit (`eco handoff inyectar`) le devuelve su contexto; recién
  entonces se entrega el mensaje.
- Sin lugar: se duerme al despierto que lleva más tiempo quieto (nunca a uno siempre despierto). Si no se puede, el
  mensaje queda en la cola (mac/decir.py) y lo reintenta el latido.
"""
import json, os, time
from ..comun import handoff, sesiones
from ..comun.salida import anotar

ESPERA_HANDOFF_S = 180
PEDIDO = ("[ECO dormir] Te voy a dormir para hacer lugar a otro agente. Guarda ahora tu handoff con la skill guardar-handoff "
          "(reescríbelo completo) y verifícalo con `eco handoff revisar`. Cuando te despierte vas a recibir ese handoff.")


def _ruta(cfg):
    return cfg.r("registro", "despiertos.json")


def leer(cfg):
    try:
        with open(_ruta(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, d):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(_ruta(cfg) + ".tmp", "w") as f:
        json.dump(d, f, indent=1)
    os.replace(_ruta(cfg) + ".tmp", _ruta(cfg))


def _marcar(cfg, n, estado, **extra):
    d = leer(cfg)
    d[n] = {"estado": estado, "desde": time.time(), **extra}
    _guardar(cfg, d)
    anotar(cfg.r("registro", "despiertos.log"), f"{n}: {estado}" + (f" ({extra})" if extra else ""))


def abiertos(cfg):
    from . import sesion
    vivas = set(sesiones.lista(cfg))
    # una sesión con nombre (Claude Code) o un agente que su motor da por despierto sin proceso (Codex)
    return [n for n in cfg.nombres() if cfg.sesion(n) in vivas or (_sin_sesion(cfg, n) and sesion.abierta(cfg, n))]


def _sin_sesion(cfg, n):
    from . import sesion
    return not sesion.motor(cfg, n).capacidades().get("sesion_viva", True)


def dormido(cfg, n):
    from . import sesion
    return leer(cfg).get(n, {}).get("estado") in ("dormido", "durmiendo") and not sesion.abierta(cfg, n)


def deben_estar_despiertos(cfg):
    """Los que el latido mantiene abiertos: los siempre despiertos y los que están despiertos y no se durmieron."""
    d = leer(cfg)
    res = [a["nombre"] for a in cfg.agentes if a["siempre_despierto"]]
    res += [n for n in cfg.nombres() if n not in res and d.get(n, {}).get("estado") == "despierto"]
    return res[:max(cfg.despiertos_max, len([a for a in cfg.agentes if a["siempre_despierto"]]))]


def _quieto_desde(cfg, n):
    from . import sesion
    return sesion.ultima_actividad(cfg, n) or 0


def candidato(cfg, menos=()):
    """El despierto que lleva más tiempo quieto y se puede dormir ahora (libre, no siempre despierto)."""
    from . import sesion
    libres = []
    for n in abiertos(cfg):
        if n in menos or cfg.agente(n)["siempre_despierto"]:
            continue
        if sesion.estado(cfg, n) == "libre":
            libres.append((_quieto_desde(cfg, n), n))
    return min(libres)[1] if libres else None


def dormir(cfg, n, espera_s=None, pedido=None, forzar=False):
    """Duerme al agente: handoff guardado y verificado, después cierra. Devuelve (ok, detalle). Nunca a mitad de un turno.
    Fase 8b: el cambio de cuenta lo usa con un pedido de handoff corto y `forzar` (también a un siempre despierto, que se
    vuelve a abrir enseguida con la otra cuenta)."""
    from . import sesion, candado
    espera_s = ESPERA_HANDOFF_S if espera_s is None else espera_s
    if not sesion.abierta(cfg, n):
        _marcar(cfg, n, "dormido")
        return True, "ya estaba cerrado"
    if cfg.agente(n)["siempre_despierto"] and not forzar:
        return False, f"{n} está siempre despierto"
    if sesion.estado(cfg, n) not in (("libre", "sin-cupo") if forzar else ("libre",)):
        return False, f"{n} está trabajando: no se duerme a mitad de un turno"
    st = leer(cfg).get(n, {})
    texto = pedido or PEDIDO
    pedido = st.get("pedido") if st.get("estado") == "durmiendo" else None
    if not pedido:
        pedido = time.time()
        try:
            with candado.de(cfg, n, espera_s=10):
                if not sesion.teclear(cfg, n, texto):
                    return False, "no le pude pedir el handoff"
        except TimeoutError:
            return False, "su sesión está tomada"
        _marcar(cfg, n, "durmiendo", pedido=pedido)
    ruta = handoff.ruta(cfg, n)
    limite = time.time() + espera_s
    while True:
        nuevo = os.path.exists(ruta) and os.path.getmtime(ruta) >= pedido - 1
        if nuevo and not handoff.revisar_uno(cfg, n) and sesion.estado(cfg, n) in ("libre", "sin-cupo"):
            try:
                with candado.de(cfg, n, espera_s=10):
                    sesion.cerrar(cfg, n)
            except TimeoutError:
                return False, "su sesión está tomada"
            _marcar(cfg, n, "dormido", handoff=os.path.getmtime(ruta))
            return True, "dormido con su handoff verificado"
        if time.time() >= limite:
            return False, "todavía no guardó un handoff verificado: sigue despierto"
        time.sleep(1)


def hacer_lugar(cfg, n, espera_s=None):
    """Antes de abrir a n: si no hay lugar, duerme al más quieto. Devuelve (ok, detalle)."""
    from . import sesion
    if sesion.abierta(cfg, n):
        return True, "ya despierto"
    for _ in range(len(cfg.nombres()) + 1):
        if len(abiertos(cfg)) < cfg.despiertos_max:
            return True, "hay lugar"
        c = candidato(cfg, menos=(n,))
        if not c:
            return False, f"sin lugar: hay {len(abiertos(cfg))} de {cfg.despiertos_max} despiertos y ninguno se puede dormir ahora"
        ok, det = dormir(cfg, c, espera_s)
        if not ok:
            return False, f"sin lugar: no pude dormir a {c} ({det})"
    return False, "sin lugar"


def despertar(cfg, n, espera_s=None):
    """Abre la sesión de n (haciendo lugar si hace falta). El hook de arranque le devuelve su handoff."""
    from . import sesion
    if sesion.abierta(cfg, n):
        return True, "ya despierto"
    ok, det = hacer_lugar(cfg, n, espera_s)
    if not ok:
        return False, det
    ok, det = sesion.abrir(cfg, n, con_lugar=False)
    if ok:
        _marcar(cfg, n, "despierto")
    return ok, det


def estado_de(cfg, n):
    """despierto, dormido o cerrado (para la API y el mapa)."""
    from . import sesion
    if sesion.abierta(cfg, n):
        return "despierto"
    return "dormido" if leer(cfg).get(n, {}).get("estado") in ("dormido", "durmiendo") else "cerrado"


def resumen(cfg):
    ab = abiertos(cfg)
    return {"despiertos": len(ab), "max": cfg.despiertos_max, "abiertos": ab}
