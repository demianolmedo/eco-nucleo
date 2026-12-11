"""Conversaciones como fuente del buscador (fase 7, PLAN 3.4).

Lo hablado con cada agente, pasado a texto, queda en <raíz>/conversaciones/<agente>/<AAAA-MM-DD>.md y entra al buscador con
la fuente "conversacion": siempre DESPUÉS de las notas (una conversación dice lo que se habló, no lo que quedó decidido).
Se apaga con el interruptor de Ajustes (registro/ajustes.json, `conversaciones_en_buscador`). Solo de este equipo: nada sale
de la máquina."""
import json, os, time

FUENTE = "conversacion"
AJUSTES_POR_DEFECTO = {"conversaciones_en_buscador": True}


def ajustes(cfg):
    try:
        with open(cfg.r("registro", "ajustes.json")) as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    return {**AJUSTES_POR_DEFECTO, **{k: v for k, v in d.items() if k in AJUSTES_POR_DEFECTO}}


def guardar_ajustes(cfg, cambios):
    d = ajustes(cfg)
    for k, v in cambios.items():
        if k in AJUSTES_POR_DEFECTO and isinstance(v, type(AJUSTES_POR_DEFECTO[k])):
            d[k] = v
    os.makedirs(cfg.r("registro"), exist_ok=True)
    ruta = cfg.r("registro", "ajustes.json")
    with open(ruta + ".tmp", "w") as f:
        json.dump(d, f, ensure_ascii=False)
    os.chmod(ruta + ".tmp", 0o600)
    os.replace(ruta + ".tmp", ruta)
    return d


def activas(cfg):
    return bool(ajustes(cfg)["conversaciones_en_buscador"])


def carpeta(cfg):
    return cfg.r("conversaciones")


def anotar(cfg, agente, quien, texto, cuando=None, base=None):
    """Agrega un renglón a la conversación del día de ese agente. `quien`: "dueño" o el nombre de un agente. `base`: otra
    carpeta (lo que Nexo contestó con la bitácora del equipo va a la fuente "maquina", no a las conversaciones)."""
    if agente not in cfg.nombres():
        raise ValueError("agente desconocido")
    t = time.localtime(cuando or time.time())
    d = os.path.join(base or carpeta(cfg), agente)
    os.makedirs(d, mode=0o700, exist_ok=True)
    ruta = os.path.join(d, time.strftime("%Y-%m-%d", t) + ".md")
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a") as f:
        if nuevo:
            f.write(f"# Conversación con {agente}, {time.strftime('%Y-%m-%d', t)}\n\n")
        f.write(f"## {time.strftime('%H:%M', t)} {quien}\n{' '.join(texto.split())[:4000]}\n\n")
    return ruta
