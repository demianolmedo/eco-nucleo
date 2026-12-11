"""Verificador de handoffs y reinyección del handoff al limpiar el contexto."""
import os, re, sys, time
from . import config
from .credenciales_escaneo import clase_de

SECCIONES = {"hecho": r"hecho", "pendiente": r"pendiente", "falla": r"falla|roto|bloquead", "decisiones": r"decisi",
             "conversación en curso": r"conversaci", "archivos": r"archivos"}
MAX_KB, VIEJO_H = 10, 48


def ruta(cfg, n):
    return os.path.join(cfg.memoria(n), "handoff_latest.md")


def revisar_uno(cfg, n):
    """Devuelve la lista de problemas del handoff de un agente."""
    r = ruta(cfg, n)
    if not os.path.exists(r):
        return ["no existe"]
    return revisar_texto(open(r, errors="ignore").read())


def revisar_texto(txt):
    """Los problemas de un texto de handoff (lo usa también la herramienta `handoff` del MCP antes de guardar)."""
    p = []
    kb = len(txt.encode()) / 1024
    if kb > MAX_KB:
        p.append(f"pesa {kb:.0f} KB (máximo {MAX_KB}): acumula historia")
    titulos = [t.lower() for t in re.findall(r"^##\s+(.+)$", txt, re.M)]
    for nombre, pat in SECCIONES.items():
        if not any(re.search(pat, t) for t in titulos):
            p.append(f"falta la sección {nombre}")
    if not re.search(r"^description:\s*\S", txt, re.M):
        p.append("falta la línea description:")
    c = clase_de(txt)
    if c:
        p.append(f"contiene un texto con forma de credencial ({c})")
    return p


def antiguedad_h(cfg, n):
    try:
        return (time.time() - os.path.getmtime(ruta(cfg, n))) / 3600
    except OSError:
        return None


def inyectar(cfg, n, origen="clear"):
    """Texto que el hook SessionStart le devuelve al agente después de /clear, de una compactación o (fase 3, PLAN 2.6)
    al despertarlo: es el "despertar liviano"."""
    try:
        txt = open(ruta(cfg, n), errors="ignore").read()
    except OSError:
        return "[ECO handoff] No hay handoff guardado."
    if origen in ("startup", "resume"):
        cab = "[ECO handoff] Te despertaron. Este es tu handoff: retoma desde aquí antes de leer el mensaje que sigue."
    else:
        cab = "[ECO handoff] Tu contexto se limpió. Este es tu handoff: retoma desde aquí."
    return cab + " No releas otras memorias salvo que el tema lo pida.\n\n" + txt[: MAX_KB * 1024 * 2]


def main(argv):
    cfg = config.cargar()
    yo = os.environ.get("ECO_AGENTE")
    if argv[:1] == ["inyectar"]:
        if yo in cfg.nombres():
            try:
                import json
                origen = (json.loads(sys.stdin.read() or "{}") or {}).get("source", "clear") if not sys.stdin.isatty() else "clear"
            except ValueError:
                origen = "clear"
            print(inyectar(cfg, yo, origen))
        return 0
    if argv[:1] == ["revisar"]:
        quienes = argv[1:] or ([yo] if yo in cfg.nombres() else cfg.nombres())
        mal = 0
        for n in quienes:
            cfg.agente(n)
            p = revisar_uno(cfg, n)
            h = antiguedad_h(cfg, n)
            edad = f"{h:.0f} h" if h is not None else "-"
            print(f"{n}: {'BIEN' if not p else 'PROBLEMAS: ' + '; '.join(p)} (última vez: hace {edad})")
            mal += bool(p)
        return 1 if mal else 0
    print("uso: eco handoff revisar [agente...] | eco handoff inyectar", file=sys.stderr)
    return 2
