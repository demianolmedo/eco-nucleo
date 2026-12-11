"""Estado vigente: única fuente en cerebro/estado_vigente.md; se publica al índice de memoria de cada agente."""
import os, re, sys, time
from . import config

INI, FIN = "<!-- eco:estado:inicio -->", "<!-- eco:estado:fin -->"
ASUNTO = re.compile(r"^\s*-\s*\[(verde|amarillo|rojo)\]\s*(.+)$", re.I)


def leer(cfg):
    """Devuelve [(nivel, texto)] del estado vigente."""
    try:
        lineas = open(cfg.r("cerebro", "estado_vigente.md"), errors="ignore").read().splitlines()
    except OSError:
        return []
    return [(m.group(1).lower(), m.group(2).strip()) for m in map(ASUNTO.match, lineas) if m]


def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t.lower())
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())


def reemplazar(cfg, asunto, nivel, texto, hoy=None):
    """Reemplaza la línea del asunto (la que empieza con `asunto`, sin tildes ni mayúsculas) por `- [nivel] texto (fecha)`.
    Si no hay ninguna, la agrega después del último asunto. Si hay más de una, no toca nada (ValueError): el asunto tiene que
    nombrar una sola línea. Después publica el bloque al índice de cada agente. Devuelve ("reemplazada"|"agregada", línea)."""
    nivel = nivel.lower()
    if nivel not in ("verde", "amarillo", "rojo"):
        raise ValueError("el nivel es verde, amarillo o rojo")
    clave, texto = _norm(asunto), " ".join(texto.split())
    if not clave or not texto:
        raise ValueError("faltan el asunto o el texto")
    ruta = cfg.r("cerebro", "estado_vigente.md")
    try:
        lineas = open(ruta, errors="ignore").read().splitlines()
    except OSError:
        lineas = ["# Estado vigente", "", "## Asuntos"]
    nueva = f"- [{nivel}] {texto} ({hoy or time.strftime('%Y-%m-%d')})"
    coinciden = [i for i, l in enumerate(lineas) if (m := ASUNTO.match(l)) and _norm(m.group(2)).startswith(clave)]
    if len(coinciden) > 1:
        raise ValueError(f"el asunto coincide con {len(coinciden)} líneas: nombrá una sola")
    if coinciden:
        lineas[coinciden[0]], que = nueva, "reemplazada"
    else:
        ultimos = [i for i, l in enumerate(lineas) if ASUNTO.match(l)]
        lineas.insert(ultimos[-1] + 1 if ultimos else len(lineas), nueva)
        que = "agregada"
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w") as f:
        f.write("\n".join(lineas) + "\n")
    os.replace(ruta + ".tmp", ruta)
    publicar(cfg)
    return que, nueva


def bloque(cfg):
    asuntos = leer(cfg)
    atencion = [(n, t) for n, t in asuntos if n != "verde"]
    verdes = sum(1 for n, _ in asuntos if n == "verde")
    cuerpo = [f"## Estado (publicado el {time.strftime('%Y-%m-%d %H:%M')}; fuente: cerebro/estado_vigente.md)"]
    cuerpo += [f"- [{n}] {t}" for n, t in sorted(atencion, key=lambda x: x[0] != "rojo")] or ["- Sin asuntos en amarillo ni en rojo."]
    if verdes:
        cuerpo.append(f"- En verde: {verdes} (detalle en la fuente).")
    return INI + "\n" + "\n".join(cuerpo) + "\n" + FIN


def publicar(cfg):
    nuevo, hechos = bloque(cfg), []
    for n in cfg.nombres():
        ind = os.path.join(cfg.memoria(n), "MEMORY.md")
        if not os.path.exists(ind):
            continue
        txt = open(ind, errors="ignore").read()
        if INI in txt and FIN in txt:
            a, b = txt.index(INI), txt.index(FIN) + len(FIN)
            txt = txt[:a] + nuevo + txt[b:]
        else:
            partes = txt.split("\n", 1)
            txt = partes[0] + "\n\n" + nuevo + "\n" + (partes[1] if len(partes) > 1 else "")
        with open(ind + ".tmp", "w") as f:
            f.write(txt)
        os.replace(ind + ".tmp", ind)
        hechos.append(n)
    return hechos


def main(argv):
    if argv[:1] != ["publicar"]:
        print("uso: eco estado publicar", file=sys.stderr)
        return 2
    print("estado publicado en el índice de:", ", ".join(publicar(config.cargar())))
    return 0
