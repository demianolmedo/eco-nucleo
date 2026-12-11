"""Busca textos con forma de credencial. Nunca devuelve el valor: solo archivo, línea y clase."""
import os, re

PATRONES = [
    ("llave de Anthropic", re.compile(r"sk-" r"ant-[A-Za-z0-9_-]{20,}")),
    ("token de bot de Telegram", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    ("clave de Google", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("token de GitHub", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("clave de AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("token de Meta", re.compile(r"\bEAA[A-Za-z0-9]{40,}")),             # 1.2.0
    ("token de Google OAuth", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}")),  # 1.2.0
    ("llave de OpenAI", re.compile(r"\bsk-(?:proj-|svcacct-)[A-Za-z0-9_-]{20,}")),  # 1.2.0
]
EXT_TEXTO = (".md", ".json", ".jsonl", ".txt", ".log", ".py", ".sh", ".plist", ".yaml", ".yml", ".env", "")


def clase_de(texto):
    """Devuelve la clase de credencial que aparece en el texto, o None."""
    for nombre, pat in PATRONES:
        if pat.search(texto or ""):
            return nombre
    return None


def escanear(rutas, saltar=()):
    """Recorre archivos y carpetas. Devuelve [(archivo, línea, clase)]."""
    hallazgos = []
    saltar = tuple(os.path.realpath(s) for s in saltar)

    def uno(arch):
        if os.path.splitext(arch)[1].lower() not in EXT_TEXTO:
            return
        try:
            if os.path.getsize(arch) > 20 * 1024 * 1024:
                return
            with open(arch, errors="ignore") as f:
                for n, linea in enumerate(f, 1):
                    c = clase_de(linea)
                    if c:
                        hallazgos.append((arch, n, c))
        except OSError:
            pass

    for r in rutas:
        r = os.path.realpath(r)
        if os.path.isfile(r):
            uno(r)
            continue
        for base, dirs, archs in os.walk(r):
            dirs[:] = [d for d in dirs if d != ".git" and not os.path.join(base, d).startswith(saltar or ("\0",))]
            for a in archs:
                uno(os.path.join(base, a))
    return hallazgos
