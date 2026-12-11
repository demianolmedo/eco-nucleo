"""Modo web del servicio (NexOS, pedido 5 de la sección 10g): la misma interfaz de la app, servida por el propio servicio en
su puerto, para abrirla en una ventana de Chromium sin Tauri. Así el origen de la página es el servicio mismo y no hay que
aceptar orígenes de afuera.

La llave del dueño nunca llega a la página ni a la URL:
1. El lanzador (el panel de NexOS, con la identidad del dueño en su máquina) corre `eco servicio pase [--ruta /equipo/x]`.
   Sale una dirección http://127.0.0.1:<puerto>/abrir?pase=<pase>: un pase de un solo uso que vence a los 30 segundos.
   En el disco solo queda su huella (servicio/pases.json, 600; los agentes no leen servicio/).
2. El navegador abre esa dirección. El servicio comprueba el pase, lo borra, crea una sesión y la deja en una cookie HttpOnly
   (el código de la página no la ve) con SameSite=Strict, y redirige a la interfaz. El pase no llega al código de la página.
3. Desde ahí cada pedido lleva la cookie. Un pedido que cambia algo tiene que venir del mismo origen (cabecera Origin).
Un pase usado o vencido no entra (criterio 41). La sesión vive en la memoria del servicio: si el servicio se apaga, se
vuelve a abrir desde el escritorio.
"""
import hashlib, json, mimetypes, os, secrets, threading, time, urllib.parse

PASE_S = 30
SESION_S = 12 * 3600          # sin uso durante 12 horas, la sesión vence
COOKIE = "eco_sesion"
META = '<meta name="eco-servicio" content="web">'
_candado = threading.Lock()


def _huella(t):
    return hashlib.sha256(t.encode()).hexdigest()


def _ruta_pases(cfg):
    return cfg.r("servicio", "pases.json")


def _leer_pases(cfg):
    try:
        with open(_ruta_pases(cfg)) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar_pases(cfg, d):
    os.makedirs(cfg.r("servicio"), mode=0o700, exist_ok=True)
    fd = os.open(_ruta_pases(cfg) + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f)
    os.replace(_ruta_pases(cfg) + ".tmp", _ruta_pases(cfg))


def ruta_valida(ruta):
    """Una ruta de la interfaz para abrir directo (pedido 8): /equipo, /equipo/<agente>, /equipo/<agente>/borrador..."""
    import re
    return bool(ruta) and len(ruta) <= 120 and re.fullmatch(r"/[a-z0-9][a-z0-9/_-]*", ruta) is not None and ".." not in ruta


def nuevo_pase(cfg, ruta=None, ahora=None):
    """Crea un pase de un solo uso. Devuelve el pase (texto); en el disco queda solo su huella."""
    if ruta is not None and not ruta_valida(ruta):
        raise ValueError("ruta inválida")
    ahora = ahora or time.time()
    pase = secrets.token_urlsafe(32)
    with _candado:
        d = {h: x for h, x in _leer_pases(cfg).items() if isinstance(x, dict) and x.get("vence", 0) > ahora}
        d[_huella(pase)] = {"vence": ahora + PASE_S, "ruta": ruta}
        _guardar_pases(cfg, d)
    return pase


def usar_pase(cfg, pase, ahora=None):
    """Devuelve la ruta pedida ("" si ninguna) y borra el pase; None si no existe, ya se usó o venció."""
    if not isinstance(pase, str) or not 20 <= len(pase) <= 100:
        return None
    ahora = ahora or time.time()
    with _candado:
        d = _leer_pases(cfg)
        x = d.pop(_huella(pase), None)
        d = {h: y for h, y in d.items() if isinstance(y, dict) and y.get("vence", 0) > ahora}
        _guardar_pases(cfg, d)
    if not isinstance(x, dict) or x.get("vence", 0) <= ahora:
        return None
    return x.get("ruta") or ""


class SesionVerificada:
    """La marca que el servidor le pasa a aprobar y deshacer cuando el pedido llegó con una sesión web válida (en lugar de la
    llave). Solo la crea servidor.py después de comprobar la cookie."""
    __slots__ = ()


def es_sesion(x):
    return isinstance(x, SesionVerificada)


class Sesiones:
    """Las sesiones de la ventana web, solo en memoria (por huella)."""
    def __init__(self):
        self.d, self.c = {}, threading.Lock()

    def nueva(self, ahora=None):
        t = secrets.token_urlsafe(32)
        with self.c:
            self.d[_huella(t)] = (ahora or time.time()) + SESION_S
        return t

    def valida(self, t, ahora=None):
        if not t:
            return False
        ahora = ahora or time.time()
        h = _huella(t)
        with self.c:
            v = self.d.get(h)
            if not v or v <= ahora:
                self.d.pop(h, None)
                return False
            self.d[h] = ahora + SESION_S
            return True


def cookie_de(cabecera):
    for parte in (cabecera or "").split(";"):
        k, _, v = parte.strip().partition("=")
        if k == COOKIE:
            return v
    return None


def archivo(interfaz, ruta):
    """(ruta absoluta, tipo) del archivo de la interfaz que corresponde a la ruta pedida; las rutas de la interfaz sin
    extensión (/equipo/x) devuelven index.html. None si no existe o sale de la carpeta."""
    rel = urllib.parse.unquote(ruta).lstrip("/") or "index.html"
    if "\x00" in rel:
        return None
    destino = os.path.realpath(os.path.join(interfaz, rel))
    if destino != interfaz and not destino.startswith(interfaz + os.sep):
        return None
    if not os.path.isfile(destino):
        if "." in os.path.basename(rel):
            return None
        destino = os.path.join(interfaz, "index.html")
        if not os.path.isfile(destino):
            return None
    tipo = mimetypes.guess_type(destino)[0] or "application/octet-stream"
    if destino.endswith(".js") or destino.endswith(".mjs"):
        tipo = "text/javascript"
    if destino.endswith(".woff2"):
        tipo = "font/woff2"
    return destino, tipo


TEMA = '<link rel="stylesheet" href="/tema.css">'


def con_meta(html, tema=False):
    """index.html con la marca del modo web (la lee cliente.ts para hablar con este mismo origen y con la cookie) y, con
    `--tema`, la hoja de la instalación al final del <head>: redefine los tokens de tokens.css (NexOS: Noche y naranja)."""
    h = html.replace("<head>", "<head>\n    " + META, 1) if "<head>" in html else META + html
    if tema:
        h = h.replace("</head>", "    " + TEMA + "\n  </head>", 1) if "</head>" in h else h + TEMA
    return h
