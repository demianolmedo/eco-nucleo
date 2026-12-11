"""Medición diaria, sin modelo: por agente, tokens del día (leídos de las transcripciones), compactaciones, tamaño del
índice de memoria, antigüedad del handoff y mensajes entre agentes."""
import datetime, glob, json, os, sys, time
from . import config, handoff, avisar


def _del_dia(cfg, n, dia):
    """Suma el uso que figura en las transcripciones del agente con fecha `dia` (AAAA-MM-DD, zona de la empresa)."""
    tz = cfg.zoneinfo()
    tot = {"entrada": 0, "salida": 0, "cache_lectura": 0, "cache_escritura": 0, "compactaciones": 0}
    base = os.path.dirname(cfg.memoria(n))
    for arch in glob.glob(os.path.join(base, "*.jsonl")):
        if datetime.datetime.fromtimestamp(os.path.getmtime(arch), tz).strftime("%Y-%m-%d") < dia:
            continue
        with open(arch, errors="ignore") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                ts = d.get("timestamp")
                if isinstance(ts, str):
                    try:
                        if datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz).strftime("%Y-%m-%d") != dia:
                            continue
                    except ValueError:
                        pass
                if d.get("isCompactSummary") or d.get("subtype") == "compact_boundary":
                    tot["compactaciones"] += 1
                u = (d.get("message") or {}).get("usage") if isinstance(d.get("message"), dict) else None
                if u:
                    tot["entrada"] += u.get("input_tokens", 0)
                    tot["salida"] += u.get("output_tokens", 0)
                    tot["cache_lectura"] += u.get("cache_read_input_tokens", 0)
                    tot["cache_escritura"] += u.get("cache_creation_input_tokens", 0)
    return tot


def medir(cfg, dia=None):
    dia = dia or datetime.datetime.now(cfg.zoneinfo()).strftime("%Y-%m-%d")
    res = {"dia": dia, "agentes": {}}
    try:
        a2a = [l for l in open(cfg.r("registro", "a2a.log")) if l.startswith(dia) and " ACEPTADO " in l]
    except OSError:
        a2a = []
    for n in cfg.nombres():
        m = _del_dia(cfg, n, dia)
        ind = os.path.join(cfg.memoria(n), "MEMORY.md")
        m["indice_lineas"] = sum(1 for _ in open(ind, errors="ignore")) if os.path.exists(ind) else 0
        h = handoff.antiguedad_h(cfg, n)
        m["handoff_h"] = round(h, 1) if h is not None else None
        m["a2a_enviados"] = sum(1 for l in a2a if f" de={n} " in l)
        res["agentes"][n] = m
    d = cfg.r("registro", "medicion")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"{dia}.json"), "w") as f:
        json.dump(res, f, indent=1)
    return res


def resumen(cfg, res):
    lineas = [f"Medición del {res['dia']} ({cfg.nombre}):"]
    for n, m in res["agentes"].items():
        total = m["entrada"] + m["salida"] + m["cache_escritura"]
        lineas.append(f"- {n}: {total / 1000:.0f} mil tokens nuevos, {m['cache_lectura'] / 1000:.0f} mil de caché, {m['compactaciones']} compactaciones, "
                      f"índice {m['indice_lineas']} líneas, handoff de hace {m['handoff_h'] if m['handoff_h'] is not None else '?'} h, {m['a2a_enviados']} mensajes a otros")
    return "\n".join(lineas[:8])


def main(argv):
    cfg = config.cargar()
    res = medir(cfg, argv[0] if argv and argv[0][:2] == "20" else None)
    txt = resumen(cfg, res)
    print(txt)
    if "--avisar" in argv:
        avisar.enviar(cfg, txt)
    return 0
