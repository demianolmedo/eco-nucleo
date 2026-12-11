"""Supervisor de agentes quietos (fase 7). No es un agente: mira hechos y no gasta modelo, salvo el turno del recordatorio.

Cada 10 minutos (eco supervisor revisar, desde el latido o una tarea fija), por agente:
  - si terminó su turno, lleva 25 minutos quieto, tiene trabajo pendiente y su último mensaje NO trae una línea
    `ESPERANDO: <qué> (<a quién>)`, le escribe un recordatorio (como máximo uno cada 50 minutos);
  - si su último mensaje trae `ESPERANDO:`, no lo molesta: en la app se ve "Esperando tu respuesta";
  - a los 3 recordatorios sin avance (su último mensaje no cambió), avisa al dueño una vez.
El reloj y las fuentes de hechos se inyectan (las pruebas no esperan de verdad). Estado: registro/supervisor.json."""
import hashlib, json, os, re, sys, time

QUIETO_MIN = 25
ENTRE_RECORDATORIOS_MIN = 50
TOPE_SIN_AVANCE = 3
ESPERANDO = re.compile(r"^\s*ESPERANDO:\s*\S.*\(\s*\S[^)]*\)\s*$", re.M)
TEXTO = ("[supervisor] Terminaste tu turno hace {min} minutos y tienes {n} tarea(s) pendiente(s). Si estás esperando algo, "
         "escribe una línea `ESPERANDO: <qué> (<a quién>)`. Si no, sigue con la próxima tarea.")


def _ruta(cfg):
    return cfg.r("registro", "supervisor.json")


def _leer_estado(cfg):
    try:
        with open(_ruta(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, d):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(_ruta(cfg) + ".tmp", "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(_ruta(cfg) + ".tmp", _ruta(cfg))


def _huella(t):
    return hashlib.sha256((t or "").encode()).hexdigest()[:16]


def hechos_por_defecto(cfg, agente):
    """Hechos de un agente: {terminado, quieto_desde, pendientes, ultimo}. Los deja el anfitrión de sesiones (fase 4) en
    registro/hechos/<agente>.json; sin ese archivo, el agente no se supervisa (no se inventa nada)."""
    try:
        with open(cfg.r("registro", "hechos", f"{agente}.json")) as f:
            h = json.load(f)
        return {"terminado": bool(h.get("terminado")), "quieto_desde": float(h.get("quieto_desde") or 0),
                "pendientes": int(h.get("pendientes") or 0), "ultimo": str(h.get("ultimo") or "")}
    except (OSError, ValueError, TypeError):
        return None


def revisar(cfg, ahora=None, hechos=None, decir=None, avisar_dueno=None):
    """Una pasada. Devuelve la lista de lo que hizo: [(agente, "recordatorio", n) | (agente, "aviso-dueno", n) | (agente, "esperando", 0)]."""
    ahora = ahora if ahora is not None else time.time()
    hechos = hechos or hechos_por_defecto
    from . import avisar
    if decir is None:  # comun/ no importa mac/: la entrega a2a la conecta despacho.py (avisar.a2a = mac.decir.decir)
        if not avisar.a2a:
            raise RuntimeError("supervisor: falta la función de entrega a2a")
        decir = lambda a, t: avisar.a2a(cfg, a, t, "sistema", marca="[ECO supervisor]", espera_s=5)  # noqa: E731
    if avisar_dueno is None:
        avisar_dueno = lambda t: avisar.enviar(cfg, t)  # noqa: E731
    est, hecho = _leer_estado(cfg), []
    for agente in cfg.nombres():
        h = hechos(cfg, agente)
        s = est.setdefault(agente, {"recordatorios": 0, "ultimo_recordatorio": 0, "huella": "", "avisado": False, "esperando": False})
        if not h or not h["terminado"] or h["pendientes"] <= 0:
            s.update(recordatorios=0, avisado=False, esperando=False)
            continue
        if ESPERANDO.search(h["ultimo"]):
            s.update(recordatorios=0, avisado=False, esperando=True)
            hecho.append((agente, "esperando", 0))
            continue
        s["esperando"] = False
        if ahora - h["quieto_desde"] < QUIETO_MIN * 60:
            continue
        if s["huella"] and s["huella"] != _huella(h["ultimo"]):
            s.update(recordatorios=0, avisado=False)  # hubo avance desde el último recordatorio
        if ahora - s["ultimo_recordatorio"] < ENTRE_RECORDATORIOS_MIN * 60:
            continue
        decir(agente, TEXTO.format(min=int((ahora - h["quieto_desde"]) // 60), n=h["pendientes"]))
        s.update(recordatorios=s["recordatorios"] + 1, ultimo_recordatorio=ahora, huella=_huella(h["ultimo"]))
        hecho.append((agente, "recordatorio", s["recordatorios"]))
        if s["recordatorios"] >= TOPE_SIN_AVANCE and not s["avisado"]:
            avisar_dueno(f"{agente} lleva {s['recordatorios']} recordatorios sin avanzar y tiene {h['pendientes']} tarea(s) pendiente(s).")
            s["avisado"] = True
            hecho.append((agente, "aviso-dueno", s["recordatorios"]))
    _guardar(cfg, est)
    return hecho


def esperando_respuesta(cfg, agente):
    """Para la app: True si el último mensaje del agente traía `ESPERANDO:` (estado "Esperando tu respuesta")."""
    return bool(_leer_estado(cfg).get(agente, {}).get("esperando"))


def main(argv):
    from . import config
    cfg = config.cargar()
    if argv[:1] != ["revisar"]:
        print("uso: eco supervisor revisar", file=sys.stderr)
        return 2
    for a, que, n in revisar(cfg):
        print(f"{a}: {que} {n or ''}".rstrip())
    return 0
