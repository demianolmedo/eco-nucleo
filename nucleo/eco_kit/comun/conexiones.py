"""Conexiones "de este equipo" (NexOS, ecosistema isla y app, fase 2): lo que el panel de la isla ya sabe y el núcleo solo lee.

El panel escribe `<raíz>/panel/conexiones.json`; el núcleo lo lee, lo valida y lo suma a GET /v1/cuentas, a GET /v1/conexiones
y a la herramienta `ver_conexiones` del MCP. Es de solo lectura: el núcleo nunca escribe ese archivo ni cambia nada por él.
Sin el archivo (la app de escritorio), nada cambia.

Formato, versión 1 (lo único que se acepta; cualquier otra clave invalida la entrada o el archivo):

    {
      "version": 1,
      "elegida": "<id de la conexión que usan los pedidos de la isla>",
      "conexiones": [
        {"id": "<a-z0-9->", "motor": "<motor>", "origen": "equipo" | "incluida" | "servidor",
         "etiqueta": "<hasta 40>", "modelo": "<hasta 80>", "estado": "lista" | "preparando" | "sin-sesion" | "sin-cupo" | "detenida" | "error",
         "avance": <0-100, opcional>}
      ],
      "esperando_ok": ["<agente con una tarjeta de permiso abierta en la isla>"]
    }

- `preparando` (10-dic): el modelo se está bajando en el primer arranque;
  `avance` es el porcentaje (entero de 0 a 100, solo con "preparando"). Cuenta como que todavía no anda (sin-conexion).
- `motor`: uno de los adaptadores del núcleo (motores/*.py) o "servidor" (un servidor de la empresa).
- `origen`: "incluida" va con el motor local (el modelo que viene con NexOS); "servidor", con el motor "servidor"; "equipo",
  con los demás (la sesión iniciada en este equipo con el programa oficial).
- Nunca lleva claves, tokens, direcciones ni rutas: un `modelo` o una `etiqueta` con "://", "@", "/" o "\\" invalida la entrada.
- Hasta 20 conexiones y 64 KB. Un enlace simbólico, un archivo que cualquiera puede escribir o uno ilegible se ignora entero.

Este archivo no importa nada de eco_kit.mac (frontera de comun/).
"""
import json, os, re, stat
from .salida import anotar

VERSION = 1
ORIGENES = ("equipo", "incluida", "servidor")
ESTADOS = ("lista", "preparando", "sin-sesion", "sin-cupo", "detenida", "error")
TIPO_DE_ORIGEN = {"equipo": "equipo", "incluida": "local", "servidor": "servidor"}   # el `tipo` en GET /v1/cuentas
CLAVES = {"id", "motor", "origen", "etiqueta", "modelo", "estado", "avance"}
CLAVES_ARCHIVO = {"version", "elegida", "conexiones", "esperando_ok"}
TOPE_BYTES = 64 * 1024
TOPE_CONEXIONES = 20
RE_ID = r"[a-z0-9][a-z0-9-]{0,30}"
PROHIBIDO = re.compile(r"://|@|/|\\|[\x00-\x1f\x7f]")
_cache = {}


def ruta(cfg):
    return cfg.r("panel", "conexiones.json")


def _motores():
    from ..motores import base as motores
    # los adaptadores (motores/*.py con MOTOR) más los que hoy solo generan su configuración (antigravity, local) y "servidor"
    return tuple(dict.fromkeys(tuple(motores.nombres()) + ("antigravity", "local", "servidor")))


def _texto(x, tope):
    return isinstance(x, str) and 0 < len(x) <= tope and not PROHIBIDO.search(x)


def _origen_valido(motor, origen):
    if motor == "local":
        return origen == "incluida"
    if motor == "servidor":
        return origen == "servidor"
    return origen == "equipo"


def validar(d, nombres_agentes=None):
    """El contenido limpio ({elegida, conexiones, esperando_ok}) y la lista de problemas. Un archivo con otra versión o con
    claves de más devuelve None. Una conexión con algo de más o mal formado se descarta sola (las demás siguen)."""
    if not isinstance(d, dict) or set(d) - CLAVES_ARCHIVO or d.get("version") != VERSION:
        return None, ["el archivo no es de la versión 1 o trae claves que no se conocen"]
    problemas, res, vistos = [], [], set()
    lista = d.get("conexiones")
    if not isinstance(lista, list):
        return None, ["conexiones: una lista"]
    motores_ok = _motores()
    for c in lista[:TOPE_CONEXIONES]:
        if not isinstance(c, dict) or set(c) - CLAVES:
            problemas.append("una conexión trae claves que no se conocen: se ignora")
            continue
        i, m, o, e = c.get("id"), c.get("motor"), c.get("origen"), c.get("estado")
        if not isinstance(i, str) or not re.fullmatch(RE_ID, i) or i in vistos:
            problemas.append(f"conexión con id no válido o repetido: {str(i)[:40]!r}")
            continue
        if m not in motores_ok or o not in ORIGENES or not _origen_valido(m, o) or e not in ESTADOS:
            problemas.append(f"conexión {i}: motor, origen o estado no válidos")
            continue
        if any(k in c and not _texto(c[k], t) for k, t in (("etiqueta", 40), ("modelo", 80))):
            problemas.append(f"conexión {i}: etiqueta o modelo no válidos (sin direcciones, rutas ni @)")
            continue
        av = c.get("avance")
        if av is not None and (e != "preparando" or isinstance(av, bool) or not isinstance(av, int) or not 0 <= av <= 100):
            problemas.append(f"conexión {i}: avance es un entero de 0 a 100, solo con preparando")
            continue
        vistos.add(i)
        res.append({"id": i, "motor": m, "origen": o, "estado": e, "etiqueta": c.get("etiqueta") or "", "modelo": c.get("modelo"),
                    **({"avance": av} if av is not None else {})})
    if len(lista) > TOPE_CONEXIONES:
        problemas.append(f"más de {TOPE_CONEXIONES} conexiones: se toman las primeras")
    elegida = d.get("elegida")
    if elegida is not None and elegida not in vistos:
        problemas.append("elegida: no es ninguna de las conexiones")
        elegida = None
    ok = d.get("esperando_ok") or []
    if not isinstance(ok, list):
        problemas.append("esperando_ok: una lista de agentes")
        ok = []
    ok = [n for n in ok[:200] if isinstance(n, str) and (nombres_agentes is None or n in nombres_agentes)]
    return {"elegida": elegida, "conexiones": res, "esperando_ok": ok}, problemas


def agentes_con_motor(cfg, motor, a_pedido):
    """Los agentes que piensan con ese motor: los que lo tienen en su configuración (o el de fábrica) y, a pedido, todos si
    la conexión elegida del panel es de ese motor (los pedidos de la isla corren con la elegida)."""
    from ..motores import base as motores
    res = {a["nombre"] for a in cfg.agentes if (a.get("motor") or motores.por_defecto()) == motor}
    p = leer(cfg)
    e = elegida(p) if p else None
    if a_pedido and e is not None and e.get("motor") == motor:
        res |= set(cfg.nombres())
    return sorted(res)


def id_publico(c):
    """El id con que la app ve una conexión del panel (GET /v1/conexiones y /v1/cuentas): "<origen>-<id>"."""
    return f"{c['origen']}-{c['id']}"[:40]


def panel_trae(cfg, motor):
    """¿El panel trae una conexión de ese motor? (panel/conexiones.json)"""
    p = leer(cfg)
    return bool(p) and any(c.get("motor") == motor for c in p["conexiones"])


def leer(cfg):
    """Lo que dejó el panel, validado, o None si no hay archivo (o no sirve). Se relee solo si el archivo cambió."""
    r = ruta(cfg)
    try:
        st = os.lstat(r)
    except OSError:
        return None
    clave = (r, st.st_mtime_ns, st.st_size, st.st_ino)
    if r in _cache and _cache[r][0] == clave:
        return _cache[r][1]
    res, problemas = None, []
    if not stat.S_ISREG(st.st_mode):
        problemas = ["no es un archivo común (¿un enlace?): se ignora"]
    elif st.st_mode & stat.S_IWOTH:
        problemas = ["cualquiera puede escribirlo: se ignora"]
    elif st.st_size > TOPE_BYTES:
        problemas = ["pasa de 64 KB: se ignora"]
    else:
        try:
            fd = os.open(r, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, encoding="utf-8") as f:
                res, problemas = validar(json.load(f), set(cfg.nombres()))
        except (OSError, ValueError) as ex:
            problemas = [f"no se pudo leer: {type(ex).__name__}"]
    if problemas:
        try:
            anotar(cfg.r("registro", "conexiones.log"), "PANEL " + "; ".join(problemas)[:500])
        except OSError:
            pass
    _cache[r] = (clave, res)
    return res


def elegida(p):
    """La conexión que usan los pedidos de la isla (la predeterminada), o None."""
    if not p:
        return None
    return next((c for c in p["conexiones"] if c["id"] == p.get("elegida")), None)


def anda(p):
    """True si la conexión que usan los agentes anda; None si no se sabe (sin archivo del panel)."""
    if not p:
        return None
    e = elegida(p)
    if e is not None:
        return e["estado"] == "lista"
    return any(c["estado"] == "lista" for c in p["conexiones"])


def esperando_ok(cfg, p=None):
    """Agentes con algo esperando el OK del dueño: un pedido abierto del núcleo (permiso o propuesta) o una tarjeta de la isla."""
    res = set((p or {}).get("esperando_ok") or [])
    try:
        with open(cfg.r("registro", "permisos.json")) as f:
            ped = json.load(f).get("pedidos", {})
        res |= {x.get("agente") for x in ped.values() if isinstance(x, dict) and x.get("estado") == "abierto" and x.get("agente")}
    except (OSError, ValueError, AttributeError):
        pass
    return res


def publicas(cfg, a_pedido):
    """Las conexiones del panel con la forma de GET /v1/cuentas (sin cupo: lo que el núcleo no mide no se inventa).
    `agentes`: a pedido, los pedidos de la isla corren con la elegida, así que la usan todos ("Igual que Nexo")."""
    p = leer(cfg)
    if not p:
        return []
    e = elegida(p)
    res = []
    for c in p["conexiones"]:
        es_ella = e is not None and c["id"] == e["id"]
        usan = sorted(cfg.nombres()) if es_ella and a_pedido else []
        res.append({"id": id_publico(c), "tipo": TIPO_DE_ORIGEN[c["origen"]], "etiqueta": (c["etiqueta"] or c["id"])[:40],
                    "motor": c["motor"], "origen": c["origen"], "estado": c["estado"], "modelo": c["modelo"], **({"avance": c["avance"]} if "avance" in c else {}),
                    "papel": "principal" if es_ella else "respaldo", "elegida": es_ella, "en_uso": bool(usan), "agentes": usan,
                    "suscripcion": False, "solo_lectura": True})
    return res
