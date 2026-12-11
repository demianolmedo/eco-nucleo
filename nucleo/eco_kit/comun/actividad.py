"""Acciones del sistema para la pantalla Actividad (además de los mensajes a2a): registro/acciones.jsonl."""
import json, os, time

def anotar(cfg, de, resumen, para="dueno", tipo="accion"):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    linea = json.dumps({"t": time.time(), "de": de, "para": para, "tipo": tipo, "resumen": " ".join(str(resumen).split())[:200]},
                       ensure_ascii=False)
    with open(cfg.r("registro", "acciones.jsonl"), "a") as f:
        f.write(linea + "\n")


def leer(cfg):
    res = []
    try:
        with open(cfg.r("registro", "acciones.jsonl"), errors="ignore") as f:
            for i, l in enumerate(f, 1):
                try:
                    d = json.loads(l)
                    d["n"] = i
                    res.append(d)
                except ValueError:
                    continue
    except OSError:
        pass
    return res
