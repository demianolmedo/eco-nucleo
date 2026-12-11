"""Capacidades (NexOS, ecosistema isla y app, sección 4c, fase C1): skills, conectores y apps que informa la isla, más las
herramientas de fábrica del núcleo. Solo lectura: el núcleo no instala, prende ni apaga nada.

El panel escribe `<raíz>/panel/capacidades.json`; el núcleo lo lee y lo da por GET /v1/capacidades y por la herramienta
`capacidades` del MCP. Mismo trato que `panel/conexiones.json` (comun/conexiones.py): un enlace simbólico o un archivo que
cualquiera puede escribir se ignora entero. Distinto de conexiones: una entrada inválida se descarta y las demás siguen, y
los campos que el núcleo no conoce se dejan afuera sin invalidar nada (el panel puede ser más nuevo).

Formato, versión 1:

    {"version": 1, "catalogo_fecha": "AAAA-MM-DD",
     "capacidades": [{"id", "tipo": "skill"|"conector"|"app", "nombre", "nivel", "de"?, "puede": [frases], "estado",
                      "version"?, "version_nueva"?, "peso_mb"?, "fija", "para": "todos", "ultimo_uso"?}],
     "esperando_ok": ["<id>"]}

- `nivel`: nexos, fabricante, revisado, sin_revisar, persona u otro_programa. `estado`: disponible, prendida, apagada o
  con_problemas. `id`: ^[a-z0-9][a-z0-9._-]{0,60}$, único.
- Ningún texto con "://", "@", "/", "\\" ni caracteres de control: la entrada que lo traiga se descarta.
- Hasta 500 entradas y 512 KB. Otra `version`: no se lee y se informa ("version_distinta").
- Más de 15 minutos sin tocarse (el panel lo reescribe, o le actualiza la hora, cada 5 minutos mientras corre): "sin_datos".
  Sin datos de la isla, la lista trae solo las de fábrica.

Fases C2 y C4 (a quién se le da cada una): el núcleo es el dueño de las asignaciones. Viven en la configuración
(`capacidades_para: {"<id>": "todos" | ["<agente>", ...]}`), cambian solo por un plan que aprueba el dueño con su llave
(rutas PUT /v1/capacidades/{id}/agentes; nunca por el MCP ni por la ficha, que el MCP también edita) y quedan en la
auditoría (registro/capacidades-cambios.jsonl y Actividad). Sin elección del dueño vale la regla de fábrica
(REGLA_FABRICA): las skills y las apps, para todos; un conector, solo para el coordinador (Nexo), y el dueño lo extiende;
lo que viene fijo con NexOS, para todos y sin cambio.

El camino inverso: el núcleo escribe `<raíz>/compartido/capacidades-asignadas.json` (versión 1, formato en
`documento_asignadas`) y el panel lo lee al lanzar cada turno, para darle a cada agente solo lo suyo.

Por programa ("todo es un ecosistema junto"). Campos opcionales de la versión 1 (un
núcleo anterior los deja afuera sin descartar la entrada):

    "programa": "<id>"        a qué programa pertenece una skill, un conector o una app (por ejemplo "blender"); una app
                              sin este campo es su propio programa (su id)
    "control_pantalla": "comprobado" | "sin_probar" | "no_anda"
                              solo en apps: si se comprobó que el control de apps la maneja por la pantalla. Sin el campo,
                              "sin_probar": el núcleo nunca afirma lo que no se comprobó
    "rol": "control_apps"     en la skill o el conector que abre y maneja las apps por la pantalla (uno solo)
    "nivel": "sistema"        "viene instalada en el sistema" (Firefox, Archivos...: las apps del menú, del inventario de
                              .desktop). Es una app como las demás: regla de fábrica para todos, el dueño la quita por agente

Fase I1 (spec 4d, criterios 46-48 y 53): qué está instalado lo dice el sistema; el registro del núcleo guarda lo demás.
Campos opcionales más de la versión 1:

    "instalada_por": "nexos" | "por_fuera" | "sistema"
                              por dónde entró: la tarjeta de NexOS, sin pasar por NexOS (una app nueva del inventario o
                              una skill puesta a mano) o con la imagen
    "aprobo": "<texto>", "desde": "<ISO>"
                              con "nexos": quién dijo que sí y cuándo
    "huella": "<sha256 hex>"  en las skills: si cambia, una skill de afuera vuelve a pedir el OK

El núcleo escribe `<raíz>/compartido/capacidades-registro.json` (versión 1; solo él) y lo compara con cada lectura al día
(`conciliar`): lo nuevo entra con su puerta, lo que ya no está sale y queda en el historial. Una skill "por_fuera" sin
aceptar (o con otra huella) no la usa nadie: va en el archivo del panel como `[]` hasta que el dueño la acepta desde la
app, con su llave; ahí sigue la regla de fábrica (para todos). `compartido/capacidades-refrescar.json` le pide al panel
que vuelva a mirar el sistema (al abrir la sección).

Agrupado (`programas`): un renglón por programa con sus partes (la app, su skill y su conector). Una skill o un conector
sin "programa" se une a la app cuyo id sea el suyo sin el sufijo (-conector, -skill, -mcp...) o cuyo nombre sea el mismo
sin "(conector)", "skill", etc.; si no hay ninguna, va con las generales. Lo de fábrica, en las generales. Un renglón con
todas sus partes "disponibles" va a "Para instalar".

Este archivo no importa nada de eco_kit.mac (frontera de comun/).
"""
import datetime, json, os, re, stat, time, unicodedata
from . import herramientas
from .salida import anotar

VERSION = 1
TIPOS = ("skill", "conector", "app", "motor")   # "motor": Claude Code o Codex, a pedido (se muestra en Cuentas, no aquí)

NIVELES = ("nexos", "fabricante", "revisado", "sin_revisar", "persona", "otro_programa", "sistema")
CONTROL = ("comprobado", "sin_probar", "no_anda")
INSTALADA_POR = ("nexos", "por_fuera", "sistema")
# permiso por herramienta de un conector: "importante" (de fábrica: pregunta solo lo marcado importante), "siempre"
# (pregunta cada vez) o "apagada" (el panel no la ofrece a ningún motor y rechaza la llamada)
NIVELES_HERRAMIENTA = ("importante", "siempre", "apagada")
ESTADOS = ("disponible", "prendida", "apagada", "con_problemas")
TOPE_BYTES = 512 * 1024      # con las apps del sistema (inventario de .desktop)
TOPE_ENTRADAS = 500
VIEJO_S = 15 * 60
RE_ID = r"[a-z0-9][a-z0-9._-]{0,60}"
PROHIBIDO = re.compile(r"://|@|/|\\|[\x00-\x1f\x7f]")
RE_FECHA = r"\d{4}-\d{2}-\d{2}"
RE_ISO = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})"
_cache = {}
# frases que el panel suma a `puede` y que no son parte de la descripción: van aparte, como avisos (marcas en la app)
AVISOS = {"usa comandos": "usa_comandos", "nombra direcciones de internet": "nombra_direcciones"}
REGLA_FABRICA = {"skill": "todos", "app": "todos", "conector": "coordinador"}
VERSION_ASIGNADAS = 1


def ruta(cfg):
    return cfg.r("panel", "capacidades.json")


def _texto(x, tope, vacio=False):
    return isinstance(x, str) and (vacio or len(x) > 0) and len(x) <= tope and not PROHIBIDO.search(x)


def _entrada(c, vistos):
    """La entrada limpia (solo los campos conocidos) o None si no cumple."""
    if not isinstance(c, dict):
        return None
    i = c.get("id")
    if not isinstance(i, str) or not re.fullmatch(RE_ID, i) or i in vistos:
        return None
    if c.get("tipo") not in TIPOS or c.get("nivel") not in NIVELES or c.get("estado") not in ESTADOS:
        return None
    if c["tipo"] == "motor":
        from ..motores import base as motores      # solo los adaptadores nombran a un motor
        if c.get("motor") not in motores.nombres():
            return None
    if not _texto(c.get("nombre"), 60) or ("de" in c and c["de"] is not None and not _texto(c["de"], 80)):
        return None
    puede = c.get("puede", [])
    if not isinstance(puede, list) or len(puede) > 6 or not all(_texto(p, 120) for p in puede):
        return None
    # Los opcionales: un texto con una dirección, una ruta o un correo descarta la entrada (28b); un valor de otro tipo o
    # con otro formato solo se deja afuera (el panel puede ser más nuevo, como con los campos que no conoce).
    ver = {}
    for k in ("version", "version_nueva"):
        x = c.get(k)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            x = str(x)
        if isinstance(x, str) and PROHIBIDO.search(x):
            return None
        ver[k] = x if isinstance(x, str) and 0 < len(x) <= 30 else None
    peso = c.get("peso_mb")
    if peso is not None and (isinstance(peso, bool) or not isinstance(peso, (int, float)) or not 0 <= peso <= 10 ** 6):
        peso = None
    if not isinstance(c.get("fija", False), bool) or c.get("para", "todos") != "todos":
        return None
    uso = c.get("ultimo_uso")
    if uso is not None and not (isinstance(uso, str) and re.fullmatch(RE_ISO, uso)):
        uso = None
    if c["nivel"] == "sistema" and (c["tipo"] != "app" or c.get("fija")):
        return None
    prog = c.get("programa")
    prog = prog if isinstance(prog, str) and re.fullmatch(RE_ID, prog) else None
    ctrl = c.get("control_pantalla")
    ctrl = ctrl if ctrl in CONTROL else None
    rol = c.get("rol")
    rol = rol if rol == "control_apps" and c["tipo"] != "app" else None
    por = c.get("instalada_por")
    por = por if por in INSTALADA_POR else None
    aprobo = c.get("aprobo")
    if isinstance(aprobo, str) and PROHIBIDO.search(aprobo):
        return None
    aprobo = aprobo[:60] if por == "nexos" and isinstance(aprobo, str) and aprobo else None
    desde = c.get("desde")
    desde = desde if por == "nexos" and isinstance(desde, str) and re.fullmatch(RE_ISO, desde) else None
    huella = c.get("huella")
    huella = huella.lower() if isinstance(huella, str) and re.fullmatch(r"(?i)[0-9a-f]{64}", huella) else None
    # fase C3, para la tarjeta: peso medido, a qué accede, sus herramientas en palabras y si NexOS la sabe quitar
    medidas = {}
    for k in ("descarga_mb", "disco_mb"):
        x = c.get(k)
        medidas[k] = x if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 10 ** 6 else None
    acc = c.get("accede")
    accede = None
    if isinstance(acc, dict):
        casa, red, esc = acc.get("casa"), acc.get("red"), acc.get("escribe_en")
        if isinstance(esc, list) and any(isinstance(e, str) and PROHIBIDO.search(e) for e in esc):
            return None
        accede = {"casa": casa if casa in ("nada", "solo_lectura", "completa") else None,
                  "red": red if red in ("ninguna", "local", "internet") else None,
                  "escribe_en": [e[:40] for e in esc if isinstance(e, str) and e][:10] if isinstance(esc, list) else []}
    herr = c.get("herramientas")
    herramientas = None
    if isinstance(herr, list):
        herramientas = []
        for h in herr[:30]:
            if isinstance(h, dict) and _texto(h.get("nombre"), 60) and _texto(h.get("que"), 160, vacio=True):
                herramientas.append({"nombre": h["nombre"], "que": h.get("que") or "", "importante": h.get("importante") is True,
                                     "nivel": h.get("nivel") if h.get("nivel") in NIVELES_HERRAMIENTA else "importante"})
            elif isinstance(h, dict) and any(isinstance(h.get(k), str) and PROHIBIDO.search(h[k]) for k in ("nombre", "que")):
                return None
    se_quita = c.get("se_quita") if isinstance(c.get("se_quita"), bool) else None
    avisos = [AVISOS[p.strip().lower()] for p in puede if p.strip().lower() in AVISOS]
    puede = [p for p in puede if p.strip().lower() not in AVISOS]
    return {"id": i, "tipo": c["tipo"], "nombre": legible(c["nombre"], i), "nivel": c["nivel"], "de": c.get("de"), "puede": list(puede), "avisos": avisos,
            "estado": c["estado"], "version": ver["version"], "version_nueva": ver["version_nueva"],
            "peso_mb": peso, "fija": bool(c.get("fija", False)), "para": "todos", "ultimo_uso": uso,
            "programa": prog, "control_pantalla": (ctrl or "sin_probar") if c["tipo"] == "app" else None, "rol": rol,
            "instalada_por": por, "aprobo": aprobo, "desde": desde, "huella": huella,
            "descarga_mb": medidas["descarga_mb"], "disco_mb": medidas["disco_mb"], "accede": accede, "herramientas": herramientas,
            "se_quita": se_quita, **({"motor": c["motor"]} if c["tipo"] == "motor" else {})}


def legible(nombre, i):
    """El nombre para mostrar: si el panel mandó el id como nombre ("control-total"), uno legible ("Control total")."""
    if nombre.strip().lower() != i.lower() and not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", nombre.strip()):
        return nombre
    t = re.sub(r"[-_.]+", " ", nombre.strip()).strip()
    return (t[:1].upper() + t[1:])[:60] if t else nombre


def validar(d):
    """({estado, catalogo_fecha, capacidades, esperando_ok, descartadas}, problemas). estado: "ok" o "version_distinta"."""
    if not isinstance(d, dict):
        return {"estado": "sin_datos", "capacidades": [], "esperando_ok": [], "descartadas": 0, "catalogo_fecha": None}, ["no es un objeto"]
    if d.get("version") != VERSION:
        return {"estado": "version_distinta", "capacidades": [], "esperando_ok": [], "descartadas": 0, "catalogo_fecha": None}, \
            [f"versión {str(d.get('version'))[:10]!r}: el núcleo lee la 1"]
    lista = d.get("capacidades")
    if not isinstance(lista, list):
        lista = []
    res, vistos, descartadas = [], set(), 0
    for c in lista[:TOPE_ENTRADAS]:
        e = _entrada(c, vistos)
        if e is None:
            descartadas += 1
            continue
        vistos.add(e["id"])
        res.append(e)
    descartadas += max(0, len(lista) - TOPE_ENTRADAS)
    ok = d.get("esperando_ok") or []
    ok = [x for x in ok if isinstance(x, str) and x in vistos] if isinstance(ok, list) else []
    fecha = d.get("catalogo_fecha")
    fecha = fecha if isinstance(fecha, str) and re.fullmatch(RE_FECHA, fecha) else None
    problemas = [f"{descartadas} entradas descartadas"] if descartadas else []
    # los motores van aparte: no son capacidades de un agente (no se dan, no se listan en Capacidades); se ven en Cuentas
    return {"estado": "ok", "catalogo_fecha": fecha, "capacidades": [c for c in res if c["tipo"] != "motor"],
            "motores": [c for c in res if c["tipo"] == "motor"], "esperando_ok": ok, "descartadas": descartadas}, problemas


def leer(cfg, ahora=None):
    """Lo que dejó el panel: {estado: "ok"|"sin_datos"|"version_distinta", actualizado, catalogo_fecha, capacidades,
    esperando_ok, descartadas}. Se relee solo si el archivo cambió."""
    vacio = {"estado": "sin_datos", "actualizado": None, "catalogo_fecha": None, "capacidades": [], "esperando_ok": [], "descartadas": 0}
    r = ruta(cfg)
    try:
        st = os.lstat(r)
    except OSError:
        return vacio
    clave = (r, st.st_mtime_ns, st.st_size, st.st_ino)
    if r in _cache and _cache[r][0] == clave:
        res = _cache[r][1]
    else:
        res, problemas = None, []
        if not stat.S_ISREG(st.st_mode):
            problemas = ["no es un archivo común (¿un enlace?): se ignora"]
        elif st.st_mode & stat.S_IWOTH:
            problemas = ["cualquiera puede escribirlo: se ignora"]
        elif st.st_size > TOPE_BYTES:
            problemas = ["pasa de 512 KB: se ignora"]
        else:
            try:
                fd = os.open(r, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(fd, encoding="utf-8") as f:
                    res, problemas = validar(json.load(f))
            except (OSError, ValueError) as ex:
                problemas = [f"no se pudo leer: {type(ex).__name__}"]
        if problemas:
            try:
                anotar(cfg.r("registro", "capacidades.log"), "PANEL " + "; ".join(problemas)[:500])
            except OSError:
                pass
        _cache[r] = (clave, res)
    if res is None:
        return vacio
    actualizado = datetime.datetime.fromtimestamp(st.st_mtime, datetime.timezone.utc).isoformat(timespec="seconds")
    if res["estado"] == "ok" and (ahora or time.time()) - st.st_mtime > VIEJO_S:
        return {**vacio, "actualizado": actualizado}    # el panel no lo tocó en 15 minutos: no está corriendo
    return {**res, "actualizado": actualizado}


def de_fabrica():
    """Las herramientas de fábrica del núcleo (herramientas/catalogo.json), con la forma de una capacidad."""
    res = []
    for h in herramientas.catalogo():
        res.append({"id": "fabrica." + h["id"], "tipo": "fabrica", "nombre": h["nombre"][:60], "nivel": "nexos", "de": None,
                    "puede": [h.get("que_permite", "")[:120]] if h.get("que_permite") else [],
                    "estado": "prendida" if h.get("disponible", True) else "apagada", "version": None, "version_nueva": None,
                    "peso_mb": None, "fija": True, "para": "todos", "ultimo_uso": None, "avisos": []})
    return res


def hay_isla(cfg):
    """True en NexOS: a pedido o con algún archivo del panel. En la app de escritorio, False (la sección no se muestra)."""
    from . import apedido
    return apedido.activo() or os.path.lexists(ruta(cfg)) or os.path.lexists(cfg.r("panel", "conexiones.json"))


def lista(cfg, ahora=None):
    """(capacidades, isla): las de fábrica más las de la isla, con `pide_ok` y `hay_actualizacion`; e `isla`, el estado del
    archivo para la sección ("Sin datos de la isla" o "la isla es más nueva")."""
    p = leer(cfg, ahora)
    ok = set(p["esperando_ok"])
    fab = de_fabrica()
    for c in fab:   # las de fábrica se dan por la ficha (herramientas de cada agente)
        hid = c["id"].split(".", 1)[1]
        usan = [a["nombre"] for a in cfg.agentes if hid in herramientas_de(cfg, a)]
        c["para"] = "todos" if len(usan) == len(cfg.agentes) else usan
    isla_items = []
    no_of = no_ofrecer(cfg)
    for c in p["capacidades"]:
        x = {**c, "pide_ok": c["id"] in ok, "hay_actualizacion": bool(c["version_nueva"]), "no_ofrecer": c["id"] in no_of}
        x["para"] = para_de(cfg, c) if c["estado"] in ("prendida", "con_problemas") else []   # apagada o disponible: nadie la usa
        isla_items.append(x)
    items = fab + isla_items
    for c in items:
        c["usan"] = len(cfg.agentes) if c["para"] == "todos" else len(c["para"])
        c.setdefault("pide_ok", False)
        c.setdefault("no_ofrecer", False)
        c.setdefault("hay_actualizacion", False)
        c.setdefault("programa", None)
        c.setdefault("control_pantalla", None)
        c.setdefault("rol", None)
        c.setdefault("instalada_por", None)
        c["revisar"] = revisar(cfg, c) if c["tipo"] != "fabrica" else None
        c["se_da"] = se_da(c) and not c["revisar"]
        c["puede_texto"] = ". ".join(c["puede"])[:800]
    grupo = {}
    for fila in _agrupar(cfg, items):
        for parte in fila["partes"]:
            grupo[parte["id"]] = (fila["grupo"], fila["id"])
    for c in items:
        c["grupo"], c["programa_de"] = grupo.get(c["id"], ("general", None))
    isla = {"estado": p["estado"], "hay_isla": hay_isla(cfg), "actualizado": p["actualizado"],
            "catalogo_fecha": p["catalogo_fecha"], "descartadas": p["descartadas"]}
    return items, isla


def se_da(c):
    """Si el dueño puede darla o quitarla a cada agente: lo de la isla instalado, que no sea fijo ni de otro programa."""
    return c["tipo"] != "fabrica" and not c.get("fija") and c.get("nivel") != "otro_programa" and c["estado"] != "disponible"


def control_apps(cfg, ahora=None):
    """La skill o el conector que abre y maneja las apps por la pantalla (marcado por el panel con rol "control_apps")."""
    p = leer(cfg, ahora)
    if p["estado"] != "ok":
        return None
    return next((c for c in p["capacidades"] if c.get("rol") == "control_apps" and c["estado"] != "disponible"), None)


# ---------------- por programa ----------------
SUFIJO = re.compile(r"[-_.](conector|connector|skill|mcp|app|plugin)$")
PALABRAS_SOBRAN = {"app", "aplicacion", "conector", "connector", "skill", "mcp", "plugin", "de", "del", "para"}
ORDEN_TIPO = {"app": 0, "skill": 1, "conector": 2, "fabrica": 3}


def clave_nombre(n):
    """"Blender (conector)" -> "blender"; "Conector de Blender" -> "blender". Para unir por nombre lo que no trae programa."""
    t = "".join(ch for ch in unicodedata.normalize("NFD", n or "") if unicodedata.category(ch) != "Mn").lower()
    t = re.sub(r"\(.*?\)", " ", t)
    return "-".join(w for w in re.findall(r"[a-z0-9]+", t) if w not in PALABRAS_SOBRAN)


def _nombre_programa(c):
    t = re.sub(r"\s*\(.*?\)\s*", " ", c["nombre"]).strip()
    t = re.sub(r"(?i)^(conector|skill|app)\s+(de|del|para)\s+", "", t).strip()
    return (t[:1].upper() + t[1:]) if t else c["nombre"]


def formas(partes, control):
    """Qué pueden hacer los agentes con un programa, por vía, solo con lo comprobado: [{via, estado, control?}].
    pantalla: comprobado | sin_probar | no_anda | sin_instalar | app_apagada | app_con_problemas (y `control`: prendido |
    apagado | sin_dato); skill y conector: el estado de la parte; si no hay ni skill ni conector conocidos, "nada_conocido"."""
    res = []
    for c in partes:
        if c["tipo"] == "app":
            if c["estado"] == "disponible":
                res.append({"via": "pantalla", "estado": "sin_instalar"})
            elif c["estado"] in ("apagada", "con_problemas"):
                res.append({"via": "pantalla", "estado": "app_" + c["estado"]})
            else:
                res.append({"via": "pantalla", "estado": c.get("control_pantalla") or "sin_probar",
                            "control": "sin_dato" if control is None else ("prendido" if control["estado"] == "prendida" else "apagado")})
        elif c["tipo"] in ("skill", "conector", "fabrica"):
            res.append({"via": c["tipo"], "estado": c["estado"]})
    if any(c["tipo"] == "app" for c in partes) and not any(c["tipo"] in ("skill", "conector") for c in partes):
        res.append({"via": "extra", "estado": "nada_conocido"})
    return res


def _agrupar(cfg, items):
    """Las filas por programa (sin filtrar): [{id, nombre, grupo, origen, estado, tipos, partes, ...}]."""
    isla_caps = [c for c in items if c["tipo"] != "fabrica"]
    progs, orden = {}, []
    por_id, por_nombre = {}, {}
    def nuevo(k):
        if k not in progs:
            progs[k] = []
            orden.append(k)
        return progs[k]
    for c in isla_caps:
        if c["tipo"] != "app":
            continue
        k = c.get("programa") or c["id"]
        ya = progs.get(k, [])
        apps = [x for x in ya if x["tipo"] == "app"]
        if apps and c["nivel"] == "sistema":
            continue                                    # la del catálogo ya está: la del sistema es la misma
        if apps and all(x["nivel"] == "sistema" for x in apps):
            ya[:] = [x for x in ya if not (x["tipo"] == "app" and x["nivel"] == "sistema")]
        nuevo(k).append(c)
        por_id.setdefault(c["id"], k)
        por_id.setdefault(SUFIJO.sub("", c["id"]), k)
        por_id.setdefault(k, k)
        por_nombre.setdefault(clave_nombre(c["nombre"]), k)
    sueltas = []
    for c in isla_caps:
        if c["tipo"] == "app":
            continue
        k = c.get("programa") or por_id.get(SUFIJO.sub("", c["id"])) or por_id.get(c["id"]) or por_nombre.get(clave_nombre(c["nombre"]))
        if k:
            nuevo(k).append(c)
        else:
            sueltas.append(c)
    control = control_apps(cfg)
    filas = []
    for k in orden:
        partes = sorted(progs[k], key=lambda c: ORDEN_TIPO[c["tipo"]])
        app = next((c for c in partes if c["tipo"] == "app"), None)
        filas.append(_fila(k, app["nombre"] if app else _nombre_programa(partes[0]), partes, control, programa=True))
    for c in [x for x in items if x["tipo"] == "fabrica"] + sueltas:
        filas.append(_fila(c["id"], c["nombre"], [c], control, programa=False))
    return filas


def _fila(k, nombre, partes, control, programa):
    tiene = [c for c in partes if c["estado"] != "disponible"]
    puede_tener = [c for c in partes if c["estado"] == "disponible"]
    est = [c["estado"] for c in partes]
    estado = ("con_problemas" if "con_problemas" in est else "prendida" if "prendida" in est else "apagada" if "apagada" in est
              else "disponible")
    app = next((c for c in partes if c["tipo"] == "app"), None)
    if not tiene:
        grupo = "para_instalar"
    else:
        grupo = "programa" if programa else "general"
    principal = app or partes[0]
    origen = ("nucleo" if partes[0]["tipo"] == "fabrica" else "por_fuera" if principal.get("instalada_por") == "por_fuera"
              else "sistema" if (app and app["nivel"] == "sistema") or principal.get("instalada_por") == "sistema" else "catalogo")
    return {"id": k, "nombre": nombre[:60], "grupo": grupo, "origen": origen, "estado": estado,
            "tipos": sorted({c["tipo"] for c in partes}, key=ORDEN_TIPO.get),
            "tiene_tipos": sorted({c["tipo"] for c in tiene}, key=ORDEN_TIPO.get),
            "extra": "si" if any(c["tipo"] in ("skill", "conector") for c in tiene) else "no",
            "puede_sumar": "si" if tiene and puede_tener else "no",
            "revisar": "si" if any(c.get("revisar") for c in partes) else "no",
            "de": (app or partes[0]).get("de"), "partes": partes, "tiene": [c["id"] for c in tiene],
            "puede_tener": [c["id"] for c in puede_tener], "formas": formas(partes, control),
            "buscar_texto": " ".join([nombre] + [c["nombre"] + " " + (c.get("de") or "") + " " + c.get("puede_texto", "") for c in partes])[:2000]}


def programas(cfg, ahora=None):
    """(filas, isla, control): un renglón por programa con sus partes (ver `_agrupar`), el estado de la isla y quién tiene
    el control de apps."""
    items, isla = lista(cfg, ahora)
    filas = _agrupar(cfg, items)
    c = control_apps(cfg, ahora)
    ctrl = None if c is None else {"id": c["id"], "nombre": c["nombre"], "estado": c["estado"],
                                   "para": para_de(cfg, c) if c["estado"] in ("prendida", "con_problemas") else []}
    return filas, isla, ctrl


TEXTO_FORMA = {
    ("pantalla", "comprobado"): "abrirlo y manejarlo por la pantalla, con el control de apps (comprobado)",
    ("pantalla", "sin_probar"): "se puede abrir; manejarlo por la pantalla, sin probar",
    ("pantalla", "no_anda"): "se puede abrir; por la pantalla no se pudo manejar",
    ("pantalla", "sin_instalar"): "la app no está instalada",
    ("pantalla", "app_apagada"): "la app está apagada en la isla",
    ("pantalla", "app_con_problemas"): "la app tiene problemas en la isla",
    ("skill", "prendida"): "hacerlo por detrás, con su skill",
    ("conector", "prendida"): "manejarlo en vivo, con su conector",
    ("extra", "nada_conocido"): "no hay skill ni conector conocidos para este programa",
}


def texto_formas(fs):
    """Las mismas formas en palabras (para el MCP)."""
    res = []
    for f in fs:
        t = TEXTO_FORMA.get((f["via"], f["estado"]))
        if t is None:
            t = {"skill": "la skill", "conector": "el conector", "fabrica": "de fábrica"}.get(f["via"], f["via"]) + " " + \
                {"apagada": "está apagada", "disponible": "se puede instalar", "con_problemas": "tiene problemas", "prendida": "prendida"}.get(f["estado"], f["estado"])
        if f.get("control") == "apagado":
            t += " (el control de apps está apagado)"
        res.append(t)
    return res


# ---------------- fases C2 y C4: a quién se le da cada una ----------------
def ruta_asignadas(cfg):
    return cfg.r("compartido", "capacidades-asignadas.json")


def ruta_elegidas(cfg):
    return cfg.r("registro", "capacidades-para.json")


def elegidas(cfg):
    """Lo que eligió el dueño: {id: "todos" | [agentes]}. Fase C3: el núcleo lo guarda en registro/capacidades-para.json
    (se escribe solo con el sí verificado de la isla); lo de la configuración (capacidades_para, de C4) vale debajo."""
    if isinstance(cfg, _Vista):
        return {**elegidas(cfg._cfg), **cfg._extra}
    x = cfg.d.get("capacidades_para") or {}
    x = dict(x) if isinstance(x, dict) else {}
    try:
        with open(ruta_elegidas(cfg)) as f:
            d = json.load(f)
        if isinstance(d, dict) and d.get("version") == 1 and isinstance(d.get("para"), dict):
            for k, v in d["para"].items():
                if isinstance(k, str) and re.fullmatch(RE_ID, k) and (v == "todos" or (isinstance(v, list) and all(isinstance(n, str) for n in v))):
                    x[k] = v
    except (OSError, ValueError):
        pass
    return x


def guardar_elegidas(cfg, cambios, olvidar=()):
    """Escribe lo elegido (atómico, 0600). `cambios`: {id: "todos" | [agentes]}; `olvidar`: ids que se quitaron."""
    try:
        with open(ruta_elegidas(cfg)) as f:
            d = json.load(f)
        para = d.get("para") if isinstance(d, dict) and isinstance(d.get("para"), dict) else {}
    except (OSError, ValueError):
        para = {}
    para.update(cambios)
    for i in olvidar:
        para.pop(i, None)
    os.makedirs(cfg.r("registro"), exist_ok=True)
    r = ruta_elegidas(cfg)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": 1, "para": para}, f, ensure_ascii=False, indent=1)
    os.replace(r + ".tmp", r)


def para_de(cfg, c):
    """"todos" o la lista de agentes que pueden usar la capacidad `c` (de la isla). Lo fijo, para todos; si el dueño eligió,
    eso (sin los agentes que ya no existen); si no, la regla de fábrica (una app del sistema es una app: para todos)."""
    if c.get("fija"):
        return "todos"
    if revisar(cfg, c):
        return []                    # una skill de afuera sin aceptar (o que cambió): nadie, hasta que el dueño la acepte
    e = elegidas(cfg).get(c["id"])
    if e == "todos":
        return "todos"
    if isinstance(e, list):
        return [n for n in cfg.nombres() if n in e]
    return "todos" if REGLA_FABRICA.get(c["tipo"], "todos") == "todos" else [cfg.coordinador]


def tiene(cfg, c, n):
    p = para_de(cfg, c)
    return p == "todos" or n in p


def instaladas(cfg, ahora=None):
    """Las de la isla que no están solo "disponibles" (las que se pueden dar o quitar), si la isla está al día."""
    p = leer(cfg, ahora)
    return [c for c in p["capacidades"] if c["estado"] != "disponible"] if p["estado"] == "ok" else []


def herramientas_de(cfg, a):
    """Las herramientas de fábrica que tiene el agente (las fijas, siempre; un agente sin lista, todas)."""
    enc = herramientas.encendidas(a)
    return [h["id"] for h in herramientas.catalogo()] if enc is None else list(enc)


def documento_asignadas(cfg, ahora=None):
    """Lo que lee el panel (versión 1). Sin la isla al día, `capacidades` queda vacío y el panel aplica `regla_por_defecto`
    a lo que tenga instalado (lo mismo hace con algo instalado después de la última escritura)."""
    caps = instaladas(cfg, ahora)
    por_cap = {c["id"]: para_de(cfg, c) for c in caps}
    ags = {}
    for a in cfg.agentes:
        n = a["nombre"]
        suyo = {"skills": [], "conectores": [], "apps": []}
        for c in caps:
            if c["estado"] == "apagada":   # apagada en la isla: no se lanza con nadie (la asignación queda para cuando se prenda)
                continue
            if por_cap[c["id"]] == "todos" or n in por_cap[c["id"]]:
                suyo[{"skill": "skills", "conector": "conectores", "app": "apps"}[c["tipo"]]].append(c["id"])
        ags[n] = {**suyo, "herramientas": herramientas_de(cfg, a)}
    return {"version": VERSION_ASIGNADAS, "coordinador": cfg.coordinador,
            "regla_por_defecto": {"skill": "todos", "app": "todos", "conector": "coordinador", "fija": "todos", "skill_por_fuera": "nadie"},
            "capacidades": por_cap, "pide_ok": sorted(c["id"] for c in caps if revisar(cfg, c)), "agentes": ags}


def escribir_asignadas(cfg, ahora=None):
    """Escribe compartido/capacidades-asignadas.json si cambió (atómico, 0640). Devuelve True si escribió."""
    conciliar(cfg, ahora)
    doc = documento_asignadas(cfg, ahora)
    r = ruta_asignadas(cfg)
    try:
        with open(r) as f:
            viejo = json.load(f)
        viejo.pop("generado", None)
        if viejo == doc:
            return False
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    doc = {**doc, "generado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)
    return True


def cambiar_en_datos(d, cfg, c, agente=None, dar=None, todos=False):
    """Cambia `capacidades_para` en la configuración `d` (dict) para la capacidad `c`. No escribe nada: lo usa el plan."""
    if c.get("fija"):
        raise ValueError("viene con NexOS: la tienen todos y no se cambia")
    if c.get("nivel") == "otro_programa":
        raise ValueError("está configurada por fuera, en el programa de un motor: se muestra y no se toca")
    if revisar(cfg, c):
        raise ValueError("es una skill de afuera que todavía no aceptaste: primero acéptala")
    actual = para_de(cfg, c)
    if todos:
        nuevo = "todos"
    else:
        if agente not in cfg.nombres():
            raise ValueError(f"no existe el agente {agente}")
        base = list(cfg.nombres()) if actual == "todos" else list(actual)
        if dar:
            if c["estado"] != "prendida":
                raise ValueError("solo se da lo que está prendido en la isla")
            base = base + [agente] if agente not in base else base
        else:
            base = [x for x in base if x != agente]
        nuevo = "todos" if set(base) >= set(cfg.nombres()) and actual == "todos" else [x for x in cfg.nombres() if x in base]
    cp = dict(d.get("capacidades_para") or {})
    cp[c["id"]] = nuevo
    d["capacidades_para"] = cp
    return actual, nuevo


class _Vista:
    """Una configuración con asignaciones de prueba encima (para validar varios cambios seguidos sin escribir nada)."""
    def __init__(self, cfg, extra):
        self._cfg, self._extra = cfg, extra
        self.d = cfg.d
        self.raiz, self.coordinador, self.agentes = cfg.raiz, cfg.coordinador, cfg.agentes

    def nombres(self):
        return self._cfg.nombres()

    def r(self, *p):
        return self._cfg.r(*p)


def calcular_cambios(cfg, cambios):
    """Valida una tanda de cambios ({capacidad, agente, dar} o {capacidad, todos: true}) uno sobre otro, sin escribir nada.
    Devuelve [(capacidad, agente, antes, despues)] y el resultado final {id: para}. ValueError si alguno no se puede."""
    final, res = {}, []
    inst = {c["id"]: c for c in instaladas(cfg)}
    for x in cambios:
        c = inst.get(x.get("capacidad"))
        if c is None:
            raise ValueError(f"{x.get('capacidad')}: no está instalada en la isla")
        vista = _Vista(cfg, final)
        d = {}
        antes, despues = cambiar_en_datos(d, vista, c, x.get("agente"), x.get("dar"), bool(x.get("todos")))
        final[c["id"]] = despues
        res.append((c, x.get("agente"), antes, despues))
    return res, final


def auditar(cfg, c, agente, antes, despues, plan):
    """Cada cambio queda en registro/capacidades-cambios.jsonl (solo lo escribe el núcleo) y en Actividad."""
    from . import actividad
    txt = lambda p: "todos" if p == "todos" else (", ".join(p) or "nadie")
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(cfg.r("registro", "capacidades-cambios.jsonl"), "a") as f:
        f.write(json.dumps({"t": time.time(), "capacidad": c["id"], "agente": agente, "antes": antes, "despues": despues,
                            "por": "dueño (app, con su llave)", "plan": plan}, ensure_ascii=False) + "\n")
    actividad.anotar(cfg, "dueno", f"{c['nombre']}: antes {txt(antes)}; ahora {txt(despues)}", para="equipo")


# ---------------- "Instalar": abre la tarjeta de la isla ----------------
VERSION_PEDIDOS = 1
TOPE_PEDIDOS = 20


def ruta_pedidos(cfg):
    return cfg.r("compartido", "capacidades-pedidos.json")


def pedir_instalar(cfg, c, ahora=None):
    """El dueño tocó "Instalar" en la app: el núcleo NO instala. Deja el pedido en compartido/capacidades-pedidos.json
    (versión 1: {"version": 1, "pedidos": [{"id", "nombre", "tipo", "programa", "pedido": ISO}]}, los últimos 20, sin
    repetir id) y el panel abre su tarjeta de instalar, que sigue pidiendo el sí del dueño en la isla."""
    if c["estado"] != "disponible":
        raise ValueError("ya está instalada")
    r = ruta_pedidos(cfg)
    try:
        with open(r) as f:
            viejo = json.load(f)
        pedidos = [x for x in viejo.get("pedidos", []) if isinstance(x, dict) and x.get("id") != c["id"]]
    except (OSError, ValueError, AttributeError):
        pedidos = []
    t = datetime.datetime.fromtimestamp(ahora or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")
    pedidos = (pedidos + [{"id": c["id"], "nombre": c["nombre"], "tipo": c["tipo"], "programa": c.get("programa"), "pedido": t}])[-TOPE_PEDIDOS:]
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": VERSION_PEDIDOS, "pedidos": pedidos}, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)
    from . import actividad
    actividad.anotar(cfg, "dueno", f"{c['nombre']}: pediste instalarla; se confirma en la isla", para="equipo")
    return {"id": c["id"], "pedido": t}


# ---------------- fase I1: el registro sigue al sistema ----------------
VERSION_REGISTRO = 1
TOPE_HISTORIAL = 300
_reg_cache = {}


def ruta_registro(cfg):
    return cfg.r("compartido", "capacidades-registro.json")


def leer_registro(cfg):
    r = ruta_registro(cfg)
    try:
        st = os.lstat(r)
        if not stat.S_ISREG(st.st_mode):
            return {"version": VERSION_REGISTRO, "capacidades": {}, "historial": []}
        clave = (st.st_mtime_ns, st.st_size, st.st_ino)
        if r in _reg_cache and _reg_cache[r][0] == clave:
            return json.loads(_reg_cache[r][1])
        with open(r) as f:
            txt = f.read()
        d = json.loads(txt)
        if not isinstance(d, dict) or d.get("version") != VERSION_REGISTRO or not isinstance(d.get("capacidades"), dict):
            raise ValueError("registro")
        d.setdefault("historial", [])
        _reg_cache[r] = (clave, json.dumps(d))
        return d
    except (OSError, ValueError):
        return {"version": VERSION_REGISTRO, "capacidades": {}, "historial": []}


def _guardar_registro(cfg, d):
    r = ruta_registro(cfg)
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    d["historial"] = d["historial"][-TOPE_HISTORIAL:]
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)


def _iso(ahora=None):
    return datetime.datetime.fromtimestamp(ahora or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")


def revisar(cfg, c):
    """None si no hace falta; "nueva" si es una skill de afuera sin aceptar; "cambio" si se aceptó con otra huella;
    "sin_huella" si no trae huella (más de 5 MB o ilegible): esa pide el OK siempre y no se puede aceptar, porque no hay
    forma de saber si cambió."""
    if c.get("tipo") != "skill" or c.get("instalada_por") != "por_fuera" or c.get("estado") == "disponible" or c.get("fija"):
        return None
    if c.get("nivel") == "otro_programa":     # configurada en el programa de un motor: NexOS solo la muestra (no la reparte)
        return None
    if not c.get("huella"):
        return "sin_huella"
    reg = leer_registro(cfg)["capacidades"].get(c["id"]) or {}
    if not reg.get("aceptada"):
        return "nueva"
    if (reg.get("huella_aceptada") or None) != (c.get("huella") or None):
        return "cambio"
    return None


def conciliar(cfg, ahora=None):
    """Compara el registro con lo que informa la isla (solo si está al día) y lo corrige: lo nuevo entra con su puerta,
    lo que ya no está sale (historial; se olvida la aceptación). Devuelve los cambios. Escribe solo si algo cambió."""
    p = leer(cfg, ahora)
    if p["estado"] != "ok":
        return []
    d = leer_registro(cfg)
    regs, cambios, t = d["capacidades"], [], _iso(ahora)
    vistas = {c["id"]: c for c in p["capacidades"] if c["estado"] != "disponible"}
    for i, c in vistas.items():
        r = regs.get(i)
        if r is None or r.get("quitada"):
            regs[i] = {"tipo": c["tipo"], "nombre": c["nombre"], "instalada_por": c.get("instalada_por"), "aprobo": c.get("aprobo"),
                       "desde": c.get("desde") or t, "visto": t}
            cambios.append({"t": t, "id": i, "evento": "aparecio", "instalada_por": c.get("instalada_por")})
        else:
            for k in ("instalada_por", "aprobo"):
                if c.get(k) and r.get(k) != c.get(k):
                    r[k] = c[k]
                    cambios.append({"t": t, "id": i, "evento": "dato", k: c[k]})
            if r.get("nombre") != c["nombre"]:
                r["nombre"] = c["nombre"]
    for i, r in regs.items():
        if i not in vistas and not r.get("quitada"):
            r["quitada"] = t
            for k in ("aceptada", "aceptada_por", "huella_aceptada"):
                r.pop(k, None)
            cambios.append({"t": t, "id": i, "evento": "quitada"})
    if cambios:
        d["historial"] += cambios
        _guardar_registro(cfg, d)
    return cambios


def aceptar(cfg, c, ahora=None):
    """El dueño acepta una skill de afuera (desde la app, con su llave): con esta huella, la usan según la regla de
    fábrica (para todos) o lo que él elija después con "Dar a...". Queda en el historial y en Actividad."""
    r0 = revisar(cfg, c)
    if not r0:
        raise ValueError("no hay nada que aceptar")
    if r0 == "sin_huella":
        raise ValueError("no tiene huella (pesa más de 5 MB o no se pudo leer): no se puede aceptar para siempre")
    conciliar(cfg, ahora)
    d = leer_registro(cfg)
    t = _iso(ahora)
    r = d["capacidades"].setdefault(c["id"], {"tipo": c["tipo"], "nombre": c["nombre"], "instalada_por": "por_fuera", "desde": t, "visto": t})
    r.update(aceptada=t, aceptada_por="dueño (app, con su llave)", huella_aceptada=c.get("huella"))
    d["historial"].append({"t": t, "id": c["id"], "evento": "aceptada", "huella": c.get("huella")})
    _guardar_registro(cfg, d)
    from . import actividad
    actividad.anotar(cfg, "dueno", f"{c['nombre']}: la aceptaste; ahora la pueden usar los agentes", para="equipo")
    escribir_asignadas(cfg, ahora)
    return {"id": c["id"], "aceptada": t}


def ruta_refrescar(cfg):
    return cfg.r("compartido", "capacidades-refrescar.json")


def pedir_refrescar(cfg, ahora=None):
    """Le pide al panel que vuelva a mirar el sistema (inventario y capacidades.json). A lo sumo una vez por minuto.
    Formato: {"version": 1, "pedido": ISO}. Devuelve True si escribió."""
    r = ruta_refrescar(cfg)
    try:
        if (ahora or time.time()) - os.stat(r).st_mtime < 60:
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": 1, "pedido": _iso(ahora)}, f)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)
    return True


# ---------------- fase C3: instalar, quitar, prender y apagar (la orden y su avance) ----------------
VERSION_ORDENES = 1
TOPE_ORDENES = 50
SIN_EMPEZAR_S = 60
ESTADOS_EJECUCION = ("en_cola", "instalando", "quitando", "lista", "fallo")
ETAPAS = ("bajando", "armando", "aplicando")


def ruta_ordenes(cfg):
    return cfg.r("compartido", "capacidades-ordenes.json")


def ruta_ejecucion(cfg):
    return cfg.r("panel", "capacidades-ejecucion.json")


def escribir_orden(cfg, sid, datos, huella, ahora=None):
    """Con el sí verificado: la orden para el panel (que la ejecuta solo si él mismo dijo que sí con esos datos)."""
    r = ruta_ordenes(cfg)
    try:
        with open(r) as f:
            viejas = [o for o in json.load(f).get("ordenes", []) if isinstance(o, dict) and o.get("id") != sid]
    except (OSError, ValueError, AttributeError):
        viejas = []
    t = datetime.datetime.fromtimestamp(ahora or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")
    orden = {"id": sid, "accion": datos["accion"], "capacidades": datos["capacidades"], "programa": datos.get("programa"),
             "huella": huella, "aprobada": t}
    if datos["accion"] == "actualizar":
        orden["versiones"] = datos["versiones"]           # la versión nueva que firmó la persona
    if datos["accion"] == "permiso":
        orden.update(herramienta=datos["herramienta"], nivel=datos["nivel"])
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": VERSION_ORDENES, "ordenes": (viejas + [orden])[-TOPE_ORDENES:]}, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)
    return orden


def leer_ejecuciones(cfg):
    """{id: ejecución limpia} de panel/capacidades-ejecucion.json (mismo trato que los otros archivos del panel)."""
    r = ruta_ejecucion(cfg)
    try:
        st = os.lstat(r)
        if not stat.S_ISREG(st.st_mode) or st.st_mode & stat.S_IWOTH or st.st_size > 64 * 1024:
            return {}
        fd = os.open(r, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict) or d.get("version") != 1 or not isinstance(d.get("ejecuciones"), list):
        return {}
    res = {}
    for e in d["ejecuciones"][:100]:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or e.get("estado") not in ESTADOS_EJECUCION:
            continue
        x = {"estado": e["estado"]}
        if e.get("etapa") in ETAPAS:
            x["etapa"] = e["etapa"]
        av = e.get("avance")
        if x.get("etapa") == "bajando" and isinstance(av, int) and not isinstance(av, bool) and 0 <= av <= 100:
            x["avance"] = av                       # solo un porcentaje real (por bytes) y solo bajando
        g = e.get("generacion")
        if e["estado"] == "lista" and isinstance(g, int) and not isinstance(g, bool) and g >= 0:
            x["generacion"] = g
        err = e.get("error")
        if isinstance(err, str) and err:
            x["error"] = err[:200] if not PROHIBIDO.search(err) else "falló (el detalle quedó en la isla)"
        if isinstance(e.get("terminada"), str) and re.fullmatch(RE_ISO, e["terminada"]):
            x["terminada"] = e["terminada"]
        res[e["id"]] = x
    return res


def seguir_ordenes(cfg, ahora=None):
    """Pasa el avance del panel a cada solicitud en curso; al terminar, aplica lo que sigue (a quién se le da, el
    registro); si a los 60 s el panel no empezó, "no_empezo". Devuelve las solicitudes que cambiaron."""
    from . import verificacion
    t = ahora or time.time()
    ejec = leer_ejecuciones(cfg)
    cambiaron = []
    for s in verificacion.en_curso(cfg):
        e = ejec.get(s["id"])
        if e is None:
            if t - s.get("ordenada_t", t) > SIN_EMPEZAR_S:
                verificacion.actualizar(cfg, s["id"], estado="no_empezo", resuelta=verificacion._iso(t),
                                        motivo="No se pudo empezar. Pídelo de nuevo.")
                cambiaron.append(s["id"])
            continue
        if e == s.get("ejecucion"):
            continue
        if e["estado"] == "lista":
            _terminar(cfg, s, e, t)
            verificacion.actualizar(cfg, s["id"], estado="aplicada", resuelta=verificacion._iso(t), ejecucion=e)
        elif e["estado"] == "fallo":
            verificacion.actualizar(cfg, s["id"], estado="fallo", resuelta=verificacion._iso(t), ejecucion=e,
                                    motivo=e.get("error") or "no se pudo")
        else:
            verificacion.actualizar(cfg, s["id"], ejecucion=e)
        cambiaron.append(s["id"])
    if cambiaron:
        escribir_asignadas(cfg, ahora)
    return cambiaron


def _terminar(cfg, s, e, t):
    """Lo que sigue a una orden lista: a quién se le da lo instalado (lo elegido en Agentes o la regla de fábrica), el
    registro (quién lo pidió, por qué puerta, quién aprobó) y, al quitar, se olvida la asignación (queda el historial)."""
    datos = s["datos"]
    d = leer_registro(cfg)
    ts = _iso(t)
    puerta = {"dueño": "agentes", "nexo": "isla"}.get(datos.get("pide"), "agente")
    for i in datos["capacidades"]:
        r = d["capacidades"].setdefault(i, {"visto": ts})
        if datos["accion"] == "instalar":
            r.pop("quitada", None)
            r.update(instalada_por="nexos", aprobo="dueño (isla, verificado)", desde=ts, pide=datos.get("pide"), puerta=puerta,
                     solicitud=s["id"], generacion=e.get("generacion"))
        elif datos["accion"] == "permiso":
            r.setdefault("permisos", {})[datos["herramienta"]] = datos["nivel"]
        elif datos["accion"] == "actualizar":
            r.update(actualizada=ts, version=(datos.get("versiones") or {}).get(i), solicitud_actualizar=s["id"], generacion=e.get("generacion"))
        elif datos["accion"] == "quitar":
            r.update(quitada=ts, solicitud_quitar=s["id"], generacion=e.get("generacion"))
            for k in ("aceptada", "aceptada_por", "huella_aceptada"):
                r.pop(k, None)
        d["historial"].append({"t": ts, "id": i, "evento": {"instalar": "instalada", "quitar": "quitada", "prender": "prendida",
                                                            "apagar": "apagada", "actualizar": "actualizada", "permiso": "permiso"}[datos["accion"]], "solicitud": s["id"],
                               "pide": datos.get("pide"), "generacion": e.get("generacion")})
    _guardar_registro(cfg, d)
    if datos["accion"] == "instalar" and datos.get("para") is not None:
        guardar_elegidas(cfg, {i: datos["para"] for i in datos["capacidades"]})
    if datos["accion"] == "quitar":
        guardar_elegidas(cfg, {}, olvidar=datos["capacidades"])     # si se instala otra vez, nace con la regla de fábrica


# ---------------- "No ofrecer más": la tercera respuesta de la tarjeta de una propuesta de instalar ----------------
def _ruta_no_ofrecer(cfg):
    return cfg.r("registro", "capacidades-no-ofrecer.json")


def no_ofrecer(cfg):
    """{id: {desde, solicitud}}: lo que la persona pidió que Nexo (o un agente) no le ofrezca más instalar."""
    try:
        with open(_ruta_no_ofrecer(cfg)) as f:
            d = json.load(f)
        return {k: v for k, v in d.get("ids", {}).items() if isinstance(v, dict)} if d.get("version") == 1 else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _guardar_no_ofrecer(cfg, ids):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(_ruta_no_ofrecer(cfg) + ".tmp", "w") as f:
        json.dump({"version": 1, "ids": ids}, f, ensure_ascii=False, indent=1)
    os.replace(_ruta_no_ofrecer(cfg) + ".tmp", _ruta_no_ofrecer(cfg))
    r = cfg.r("compartido", "capacidades-no-ofrecer.json")         # el panel lo lee (no vuelve a proponerlo)
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump({"version": 1, "ids": sorted(ids)}, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)


def no_ofrecer_mas(cfg, ids, sid, ahora=None):
    d = no_ofrecer(cfg)
    for i in ids:
        d[i] = {"desde": _iso(ahora or time.time()), "solicitud": sid}
    _guardar_no_ofrecer(cfg, d)


def volver_a_ofrecer(cfg, cap):
    d = no_ofrecer(cfg)
    if d.pop(cap, None) is None:
        return False
    _guardar_no_ofrecer(cfg, d)
    return True


# ---------------- motores a pedido (NexOS): Claude Code y Codex se bajan cuando la persona los elige ----------------
def motores_isla(cfg):
    """{motor: entrada} de los motores que informa el panel (tipo "motor"); vacío sin la isla al día."""
    p = leer(cfg)
    return {c["motor"]: c for c in p.get("motores", [])} if p["estado"] == "ok" else {}
