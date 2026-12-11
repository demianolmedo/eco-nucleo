"""1.2.3b: convierte en avisos los archivos que dejan los servicios de root (copias, claves, pf, espejo, updater).

Cada entrada de avisos.vigilar en config.json:
  {"clave": "root-copias", "tipo": "existe", "archivo": "/ruta/ALERTA-copias.txt"}
      -> si el archivo existe y no está vacío: problema(clave, primeras líneas); si no: bien(clave).
  {"clave": "root-pf", "tipo": "log", "archivo": "/var/log/x.log", "patron": "regex"}
      -> líneas NUEVAS (desde la última pasada) que coinciden con el patrón: problema; si no hay nuevas que coincidan: bien.
  "nueva": "regex" (opcional, tipo existe): las líneas que coinciden se avisan aparte con la clave <clave>-nueva... no: con
      la clave fija "root-tapada-nueva" (crítica), para que lo nuevo llegue también a avisos.criticos_a.
Solo lee: nunca escribe en los archivos de root. Lo que no se puede leer se anota en avisos.log una vez por día.
"""
import json, os, re, time
from ..comun import avisar
from ..comun.salida import anotar


def _primeras(ruta, n=4, tope=600):
    with open(ruta, errors="replace") as f:
        t = "".join(f.readline() for _ in range(n))
    return t.strip().replace("\n", " | ")[:tope]


def revisar(cfg):
    vig = (cfg.d.get("avisos") or {}).get("vigilar") or []
    if not vig:
        return 0
    est_r = cfg.r("registro", "vigia-root.json")
    try:
        est = json.load(open(est_r))
    except (OSError, ValueError):
        est = {}
    n = 0
    for v in vig:
        clave, ruta, tipo = v["clave"], v["archivo"], v["tipo"]
        try:
            if tipo == "existe":
                if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
                    texto = _primeras(ruta)
                    avisar.problema(cfg, clave, f"{v.get('titulo', clave)}: {texto}")
                    n += 1
                    pn = v.get("nueva")
                    if pn:
                        nuevas = [l.strip() for l in open(ruta, errors="replace") if re.search(pn, l)]
                        if nuevas:
                            avisar.problema(cfg, "root-tapada-nueva", "Clave nueva tapada en la revisión de copias: " + " | ".join(nuevas[:5])[:600])
                        else:
                            avisar.bien(cfg, "root-tapada-nueva")
                else:
                    avisar.bien(cfg, clave)
                    if v.get("nueva"):
                        avisar.bien(cfg, "root-tapada-nueva")
            elif tipo == "log":
                st = os.stat(ruta)
                pos = est.get(clave, {}).get("pos", 0)
                if pos > st.st_size or est.get(clave, {}).get("ino") != st.st_ino:
                    pos = 0 if est.get(clave) else st.st_size  # primera vez: desde el final (no se avisa lo viejo)
                with open(ruta, errors="replace") as f:
                    f.seek(pos)
                    nuevas = f.read(200000)
                    pos = f.tell()
                est[clave] = {"pos": pos, "ino": st.st_ino}
                malas = [l.strip() for l in nuevas.splitlines() if re.search(v["patron"], l)]
                if malas:
                    avisar.problema(cfg, clave, f"{v.get('titulo', clave)}: " + " | ".join(malas[-3:])[:600])
                    n += 1
                elif nuevas.strip():
                    avisar.bien(cfg, clave)
        except OSError as ex:
            hoy = time.strftime("%Y-%m-%d")
            if est.get("_err", {}).get(clave) != hoy:
                est.setdefault("_err", {})[clave] = hoy
                anotar(cfg.r("registro", "avisos.log"), f"VIGÍA ROOT no pudo leer {ruta} ({type(ex).__name__})")
    with open(est_r + ".tmp", "w") as f:
        json.dump(est, f)
    os.replace(est_r + ".tmp", est_r)
    return n
