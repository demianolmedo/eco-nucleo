"""Lo que Nexo sabe del equipo (conciencia de la máquina; la sección de la ficha del coordinador).

Tiempos: el vigía los escribe en MILISEGUNDOS epoch (t, w, hasta; primera y ultima de pendientes.json); acá se pasan a
segundos, que es lo que da la API. El vigía del panel escribe la bitácora en <raíz>/panel/maquina/AAAA-MM-DD.jsonl (desde los 2 días, .jsonl.gz, que puede
tener varios miembros gzip) y los problemas abiertos en pendientes.json. El núcleo solo LEE eso, con el mismo trato que
los otros archivos del panel (sin enlaces ni archivos que cualquiera pueda escribir, con tope de tamaño).

Lo que escribe el núcleo, en <raíz>/compartido/ (el vigía solo lee y ejecuta):
- vigia-ajustes.json: {"version": 1, "activo": true|false}. El interruptor "Nexo mira el equipo".
- vigia-borrar.json: {"version": 1, "pedidos": [{"borrar": "todo"|"AAAA-MM-DD", "pedido": ISO}]}, los últimos 20.
- equipo-novedades.json: {"version": 1, "novedades": [{"t": segundos, "agente", "estado": "termino"|"espera"|"fallo",
  "texto"}]}, las últimas 50: lo que terminaron o esperan los otros agentes (el renglón [equipo] de Nexo).
Los dos primeros solo con el sí de la isla, verificado (fase C3): un agente con la llave no puede apagar la vista ni
borrar lo que quedó anotado. Este archivo no importa nada de eco_kit.mac (frontera de comun/)."""
import contextlib, datetime, gzip, json, os, re, stat, time
from .salida import anotar

VERSION = 1
TOPE_ARCHIVO = 30 * 1024 * 1024
TOPE_EVENTOS = 50000
RE_DIA = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl(\.gz)?$")
PROHIBIDO = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
TIPOS = ("app", "uso", "instalacion", "sistema", "error", "servicio", "cierre", "memoria", "red", "usb", "enchufe", "bateria",
         "disco", "archivo", "suspension", "tapa", "vigia")
GRAV = ("info", "novedad", "aviso")
# los temas de la ficha (filtros): qué tipos entran en cada uno
TEMAS = {"apps": ("app", "uso"), "instalaciones": ("instalacion", "sistema"), "errores": ("error", "servicio", "cierre", "memoria"),
         "red": ("red",), "usb": ("usb",), "descargas": ("archivo",),
         "equipo": ("enchufe", "bateria", "disco", "suspension", "tapa", "vigia")}
TEMA_DE = {t: tema for tema, ts in TEMAS.items() for t in ts}
NOVEDADES_MAX, BORRAR_MAX = 50, 20
TOPE_MS = 4102444800000          # 2100-01-01 en milisegundos


def carpeta(cfg):
    return cfg.r("panel", "maquina")


def _de_fiar(st, tope):
    return stat.S_ISREG(st.st_mode) and not st.st_mode & stat.S_IWOTH and st.st_size <= tope


@contextlib.contextmanager
def _abrir(ruta):
    fd = os.open(ruta, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as f:
        if ruta.endswith(".gz"):
            with gzip.GzipFile(fileobj=f) as g:
                yield g
        else:
            yield f


def _limpio(d, dia, i):
    if not isinstance(d, dict) or d.get("tipo") not in TIPOS or not isinstance(d.get("t"), (int, float)) or isinstance(d.get("t"), bool):
        return None
    que = d.get("que")
    if not isinstance(que, str) or not 0 < d["t"] < TOPE_MS:       # un tiempo imposible se salta (no tumba la lista)
        return None
    e = {"id": f"{dia}-{i}", "t": int(d["t"] // 1000), "dia": dia, "tipo": d["tipo"], "tema": TEMA_DE.get(d["tipo"], "equipo"),
         "que": PROHIBIDO.sub(" ", que)[:300], "grav": d.get("grav") if d.get("grav") in GRAV else "info"}
    if isinstance(d.get("n"), int) and not isinstance(d.get("n"), bool) and d["n"] >= 2:
        e["n"] = d["n"]
        if isinstance(d.get("hasta"), (int, float)) and not isinstance(d.get("hasta"), bool):
            e["hasta"] = int(d["hasta"] // 1000)
    if isinstance(d.get("resuelto"), str) and len(d["resuelto"]) <= 120:
        e["resuelto"] = d["resuelto"]
    return e


def _seg(ms):
    """El vigía escribe los tiempos en milisegundos epoch; la API los da en segundos."""
    return int(ms // 1000) if isinstance(ms, (int, float)) and not isinstance(ms, bool) else None


def dias(cfg):
    """[(día, ruta)] de la bitácora, el más nuevo primero (un día con .jsonl y .jsonl.gz: los dos)."""
    try:
        nombres = os.listdir(carpeta(cfg))
    except OSError:
        return []
    res = []
    for n in nombres:
        m = RE_DIA.match(n)
        if m:
            res.append((m.group(1), os.path.join(carpeta(cfg), n)))
    return sorted(res, reverse=True)


def _crudos(cfg, dia=None):
    """(día, renglón, evento crudo tal cual lo escribió el vigía) de lo que pasa el control de _limpio."""
    n = 0
    for d, ruta in dias(cfg):
        if dia and d != dia:
            continue
        try:
            if not _de_fiar(os.lstat(ruta), TOPE_ARCHIVO):
                continue
            with _abrir(ruta) as f:
                for i, linea in enumerate(f):
                    try:
                        crudo = json.loads(linea)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if _limpio(crudo, d, i):
                        yield d, i, crudo
                        n += 1
                        if n >= TOPE_EVENTOS:
                            return
        except (OSError, EOFError, gzip.BadGzipFile if hasattr(gzip, "BadGzipFile") else OSError):
            continue


def eventos(cfg, dia=None):
    """Los eventos de la bitácora (de un día, o de todos), ordenados por t, el más nuevo primero. Lo ilegible se salta."""
    res = [_limpio(c, d, i) for d, i, c in _crudos(cfg, dia)]
    res.sort(key=lambda e: -e["t"])
    return res


def pendientes(cfg):
    """Los problemas abiertos que informa el vigía: [{clave, tipo, que, grav, nivel, primera, ultima, veces}]."""
    return _pendientes(cfg) or []


def _pendientes(cfg):
    """Como pendientes(), pero None si el archivo no está o no se puede leer (no es lo mismo que "nada abierto")."""
    r = os.path.join(carpeta(cfg), "pendientes.json")
    try:
        if not _de_fiar(os.lstat(r), 1024 * 1024):
            return None
        with _abrir(r) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("version") != VERSION or not isinstance(d.get("abiertos"), dict):
        return None
    res = []
    for k, x in d["abiertos"].items():
        if isinstance(x, dict) and isinstance(x.get("que"), str):
            res.append({"clave": str(k)[:120], "tipo": x.get("tipo") if x.get("tipo") in TIPOS else "error", "que": PROHIBIDO.sub(" ", x["que"])[:300],
                        "grav": x.get("grav") if x.get("grav") in GRAV else "aviso", "primera": _seg(x.get("primera")), "ultima": _seg(x.get("ultima")),
                        "veces": x.get("veces") if isinstance(x.get("veces"), int) else 1,
                        "nivel": "rojo" if x.get("nivel") == "rojo" else "amarillo"})
    return sorted(res, key=lambda p: -(p["ultima"] or 0) if isinstance(p["ultima"], (int, float)) else 0)


def ocupa_bytes(cfg):
    total = 0
    for _, ruta in dias(cfg):
        try:
            total += os.lstat(ruta).st_size
        except OSError:
            pass
    return total


# ---------------- lo que escribe el núcleo (compartido/) ----------------
def _ruta_compartido(cfg, nombre):
    return cfg.r("compartido", nombre)


def _escribir(cfg, nombre, obj):
    r = _ruta_compartido(cfg, nombre)
    os.makedirs(os.path.dirname(r), mode=0o750, exist_ok=True)
    fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.chmod(r + ".tmp", 0o640)
    os.replace(r + ".tmp", r)


def _leer(cfg, nombre):
    try:
        with open(_ruta_compartido(cfg, nombre)) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def activo(cfg):
    """Si Nexo mira el equipo. Sin archivo (o inválido), sí: viene prendido de fábrica."""
    d = _leer(cfg, "vigia-ajustes.json")
    return d.get("activo") is not False if d.get("version") == VERSION else True


def nombres_archivos(cfg):
    """Si al motor de la nube le llegan los nombres de los archivos (auditoría final, M1). De fábrica, sí."""
    d = _leer(cfg, "vigia-ajustes.json")
    return d.get("nombres_archivos") is not False if d.get("version") == VERSION else True


def _ajustes(cfg, **cambio):
    d = {"version": VERSION, "activo": activo(cfg), "nombres_archivos": nombres_archivos(cfg)}
    d.update({k: bool(v) for k, v in cambio.items()})
    _escribir(cfg, "vigia-ajustes.json", d)


def poner_activo(cfg, valor):
    _ajustes(cfg, activo=valor)
    _registro(cfg, f"AJUSTE vigía {'prendido' if valor else 'apagado'}")


def poner_nombres_archivos(cfg, valor):
    _ajustes(cfg, nombres_archivos=valor)
    _registro(cfg, f"AJUSTE nombres de archivos al motor: {'sí' if valor else 'no'}")


def al_motor(cfg):
    """Lo que el panel dice que va al motor de la nube (panel/maquina/al-motor.json), tal cual; None si no está."""
    r = os.path.join(carpeta(cfg), "al-motor.json")
    try:
        if not _de_fiar(os.lstat(r), 64 * 1024):
            return None
        with _abrir(r) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("version") != VERSION or not isinstance(d.get("texto"), str):
        return None
    return {"motor": str(d.get("motor") or "")[:30], "nube": d.get("nube") is True, "nombres_archivos": d.get("nombres_archivos") is not False,
            "texto": PROHIBIDO.sub(" ", d["texto"])[:1200]}


def pedir_borrar(cfg, que, ahora=None):
    """Agrega un pedido de borrar ("todo" o un día) a vigia-borrar.json; el vigía lo ejecuta una vez."""
    if que != "todo" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(que)):
        raise ValueError("borrar: \"todo\" o un día AAAA-MM-DD")
    d = _leer(cfg, "vigia-borrar.json")
    pedidos = [p for p in d.get("pedidos", []) if isinstance(p, dict)] if d.get("version") == VERSION else []
    t = datetime.datetime.fromtimestamp(ahora or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")
    pedidos = (pedidos + [{"borrar": que, "pedido": t}])[-BORRAR_MAX:]
    _escribir(cfg, "vigia-borrar.json", {"version": VERSION, "pedidos": pedidos})
    _registro(cfg, f"BORRAR bitácora: {que}")
    return {"borrar": que, "pedido": t}


def novedad_equipo(cfg, agente, estado, texto, t=None):
    """Lo que terminó, espera o falló un agente que no es el coordinador: el renglón [equipo] de Nexo (lo lee el panel)."""
    if agente == cfg.coordinador or estado not in ("termino", "espera", "fallo"):
        return
    d = _leer(cfg, "equipo-novedades.json")
    nov = [n for n in d.get("novedades", []) if isinstance(n, dict)] if d.get("version") == VERSION else []
    nov.append({"t": round(t or time.time(), 3), "agente": agente, "estado": estado, "texto": " ".join((texto or "").split())[:120]})
    _escribir(cfg, "equipo-novedades.json", {"version": VERSION, "novedades": nov[-NOVEDADES_MAX:]})


def _registro(cfg, texto):
    try:
        anotar(cfg.r("registro", "maquina.log"), texto[:300])
    except OSError:
        pass


# ---------------- Fase 2: el diario sin modelo, el estado vigente y el renglón [equipo] ----------------
def carpeta_diarios(cfg):
    """cerebro/sistema/maquina/: fuera de la fuente "cerebro" del buscador; es la fuente "maquina" (coordinador y auditor)."""
    return cfg.r("cerebro", "sistema", "maquina")


def _duracion(minutos):
    h, m = divmod(int(round(minutos)), 60)
    return f"{h} h {m} min" if h and m else f"{h} h" if h else f"{m} min"


def _hora(ms, cfg):
    try:
        return datetime.datetime.fromtimestamp(ms / 1000, cfg.zoneinfo()).strftime("%H:%M")
    except (ValueError, OSError, OverflowError, AttributeError):
        return ""


def diario_texto(cfg, dia):
    """La nota del día, armada con una plantilla (sin modelo: no inventa ni gasta cupo). None si ese día no hay nada."""
    crudos = sorted((c for _, _, c in _crudos(cfg, dia)), key=lambda c: c["t"])
    if not crudos:
        return None
    limpio = lambda c: PROHIBIDO.sub(" ", c["que"])[:300]
    con_n = lambda c: limpio(c) + (f" ({c['n']} veces)" if isinstance(c.get("n"), int) and c["n"] >= 2 else "")
    de = lambda *tipos: [c for c in crudos if c["tipo"] in tipos]
    apps = {}
    for c in de("uso"):
        for a, mins in (c.get("apps") or {}).items() if isinstance(c.get("apps"), dict) else ():
            if isinstance(a, str) and isinstance(mins, (int, float)) and not isinstance(mins, bool) and 0 <= mins <= 60:
                apps[a[:60]] = apps.get(a[:60], 0) + mins
    susp = [c.get("segundos") for c in de("suspension") if isinstance(c.get("segundos"), (int, float)) and not isinstance(c.get("segundos"), bool)]
    archivos = de("archivo")
    redes = sorted({str(c.get("red"))[:60] for c in de("red") if isinstance(c.get("red"), str)})
    secciones = [
        ("Instalado y quitado", [f"{_hora(c['t'], cfg)} {con_n(c)}" for c in de("instalacion", "sistema")]),
        ("Lo que falló", [f"{_hora(c['t'], cfg)} {con_n(c)}" + (f". Se arregló: {c['resuelto'][:120]}" if isinstance(c.get("resuelto"), str) else "")
                          for c in de("error", "servicio", "cierre", "memoria")]),
        ("Apps más usadas", [f"{a}: {_duracion(m)}" for a, m in sorted(apps.items(), key=lambda x: -x[1])[:8]]),
        ("Aparatos enchufados", [f"{_hora(c['t'], cfg)} {limpio(c)}" for c in de("usb")]),
        ("Red", [", ".join(redes)] if redes else []),
        ("Descargas", ([f"{len(archivos)} archivos nuevos"] if len(archivos) > 5 else []) + [f"{_hora(c['t'], cfg)} {limpio(c)}" for c in archivos[:5]]),
        ("El equipo", [f"En uso unas {_duracion(sum(apps.values()))}"] * bool(apps)
         + ([f"Suspendido {len(susp)} veces, {_duracion(sum(susp) / 60)} en total"] if susp else [])
         + [f"{_hora(c['t'], cfg)} {con_n(c)}" for c in de("bateria", "disco", "enchufe", "tapa") if c.get("grav") in ("novedad", "aviso")]),
    ]
    cuerpo = [f"---\ntipo: diario-maquina\nfecha: {dia}\nfuente: vigia\nsin_modelo: true\n---", "", f"# Lo que pasó en el equipo el {dia}", ""]
    for titulo, lineas in secciones:
        cuerpo += [f"## {titulo}"] + ([f"- {l}" for l in lineas[:30]] or ["- Nada."]) + [""]
    return "\n".join(cuerpo)


def escribir_diarios(cfg, hoy=None):
    """La tarea diaria: escribe el diario de cada día de la bitácora que ya terminó y no lo tiene (o cambió después).
    Nunca borra un diario: cuando la bitácora de ese día rota, el diario queda. Devuelve los días escritos."""
    hoy = hoy or datetime.datetime.now(cfg.zoneinfo()).strftime("%Y-%m-%d")
    hechos = []
    for dia, ruta in sorted(set(dias(cfg))):
        if dia >= hoy:
            continue
        destino = os.path.join(carpeta_diarios(cfg), dia + ".md")
        try:
            if os.path.getmtime(destino) >= os.path.getmtime(ruta):
                continue
        except OSError:
            pass
        texto = diario_texto(cfg, dia)
        if not texto:
            continue
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino + ".tmp", "w") as f:
            f.write(texto)
        os.replace(destino + ".tmp", destino)
        if dia not in hechos:
            hechos.append(dia)
    if hechos:
        _registro(cfg, f"DIARIO {', '.join(hechos[:10])}")
    return hechos


ABIERTO_MIN_S = 600           # un problema abierto pasa al estado vigente a los 10 minutos


def sincronizar_estado(cfg, ahora=None):
    """Estado vigente automático: cada problema abierto de más de 10 minutos es una línea "Máquina: …" en [amarillo]
    (o [rojo], si el vigía lo marca así); al cerrarse, la misma línea pasa a [verde] con la fecha. Solo toca sus propias
    líneas (recuerda cuáles escribió en registro/maquina-estado.json). Si pendientes.json no se puede leer, no toca nada."""
    from . import estado
    pend = _pendientes(cfg)
    if pend is None:
        return []
    ahora = ahora or time.time()
    r = cfg.r("registro", "maquina-estado.json")
    try:
        with open(r) as f:
            mias = json.load(f).get("lineas", {})
    except (OSError, ValueError, AttributeError):
        mias = {}
    cambios = []
    abiertos = {p["clave"]: p for p in pend if isinstance(p.get("primera"), int) and ahora - p["primera"] >= ABIERTO_MIN_S}
    for clave, p in abiertos.items():
        texto = "Máquina: " + " ".join(p["que"].split())[:160]
        antes = mias.get(clave)
        if antes and antes["texto"] == texto and antes["nivel"] == p["nivel"]:
            continue
        try:
            estado.reemplazar(cfg, (antes or {}).get("texto") or texto, p["nivel"], texto)
            mias[clave] = {"texto": texto, "nivel": p["nivel"]}
            cambios.append((clave, p["nivel"]))
        except ValueError as ex:
            _registro(cfg, f"ESTADO no se pudo ({clave}): {ex}")
    for clave in [k for k in mias if k not in {p["clave"] for p in pend}]:
        try:
            estado.reemplazar(cfg, mias[clave]["texto"], "verde", mias[clave]["texto"] + ": resuelto")
            cambios.append((clave, "verde"))
        except ValueError as ex:
            _registro(cfg, f"ESTADO no se pudo ({clave}): {ex}")
        mias.pop(clave)
    if cambios:
        with open(r + ".tmp", "w") as f:
            json.dump({"version": 1, "lineas": mias}, f, ensure_ascii=False, indent=1)
        os.replace(r + ".tmp", r)
    return cambios


TEXTO_NOVEDAD = {"termino": "terminó", "espera": "espera tu respuesta en", "fallo": "no pudo con"}


def renglon_equipo(cfg, yo, ahora=None):
    """[equipo] para el coordinador: lo que terminaron, esperan o no pudieron los otros agentes desde su último turno
    (de compartido/equipo-novedades.json). Una línea, hasta 300 caracteres; vacía si no hubo nada. Marca lo visto."""
    if yo != cfg.coordinador:
        return []
    d = _leer(cfg, "equipo-novedades.json")
    nov = [n for n in d.get("novedades", []) if isinstance(n, dict) and isinstance(n.get("t"), (int, float))] if d.get("version") == VERSION else []
    r = cfg.r("registro", "equipo-visto.json")
    try:
        with open(r) as f:
            visto = float(json.load(f).get("t", 0))
    except (OSError, ValueError, AttributeError, TypeError):
        visto = 0
    nuevas = [n for n in nov if n["t"] > visto]
    if not nuevas:
        return []
    ultimo = {}
    for n in nuevas:                       # por agente, lo último que pasó
        ultimo[n.get("agente")] = n
    nombres = {a["nombre"]: a["identidad"]["nombre_visible"] for a in cfg.agentes}
    partes = []
    for n in sorted(ultimo.values(), key=lambda n: n["t"]):
        hora = datetime.datetime.fromtimestamp(n["t"], cfg.zoneinfo()).strftime("%H:%M")
        partes.append(f"{nombres.get(n.get('agente'), n.get('agente'))} {TEXTO_NOVEDAD.get(n.get('estado'), 'terminó')} \"{str(n.get('texto') or '')[:80]}\" ({hora})")
    linea = "[equipo] " + ". ".join(partes) + "."
    if len(linea) > 300:
        linea = linea[:297].rsplit(" ", 1)[0] + "…"
    os.makedirs(os.path.dirname(r), exist_ok=True)
    with open(r + ".tmp", "w") as f:
        json.dump({"t": max(n["t"] for n in nuevas)}, f)
    os.replace(r + ".tmp", r)
    return [linea]


# ---------------- auditoría final, A2: lo que Nexo contestó con la bitácora ----------------
def carpeta_conversaciones(cfg):
    """Dentro de la fuente "maquina" (coordinador y auditor): lo que Nexo contestó con la bitácora, fuera de conversaciones/."""
    return os.path.join(carpeta_diarios(cfg), "conversaciones")


BORRADO = "(se borró: venía de lo que Nexo anotó del equipo)"


def borrar_contestado(cfg, que):
    """"Borrar lo anotado" también quita lo que Nexo contestó con eso: sus conversaciones de la fuente "maquina" y la
    respuesta de esos turnos en registro/turnos/ (queda la pregunta). Todo o un día. Devuelve cuántos turnos tocó."""
    from . import relevo
    base = carpeta_conversaciones(cfg)
    for ag in (os.listdir(base) if os.path.isdir(base) else []):
        d = os.path.join(base, ag)
        for a in (os.listdir(d) if os.path.isdir(d) else []):
            if que == "todo" or a == que + ".md":
                try:
                    os.remove(os.path.join(d, a))
                except OSError:
                    pass
    tocados = 0
    for ag in cfg.nombres():
        r = relevo._ruta(cfg, ag)
        try:
            with open(r) as f:
                lineas = f.read().splitlines()
        except OSError:
            continue
        nuevas, cambio = [], False
        for l in lineas:
            try:
                t = json.loads(l)
            except ValueError:
                nuevas.append(l)
                continue
            dia = datetime.datetime.fromtimestamp(t.get("cuando", 0), cfg.zoneinfo()).strftime("%Y-%m-%d") if isinstance(t.get("cuando"), (int, float)) else ""
            if t.get("maquina") and (que == "todo" or dia == que) and t.get("respuesta") != BORRADO:
                t.update(respuesta=BORRADO, pasos=[])
                cambio, tocados = True, tocados + 1
            nuevas.append(json.dumps(t, ensure_ascii=False))
        if cambio:
            fd = os.open(r + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write("\n".join(nuevas) + "\n")
            os.replace(r + ".tmp", r)
    _registro(cfg, f"BORRAR lo contestado con la bitácora: {que} ({tocados} turnos)")
    return tocados


# ---------------- la orden para los timers de NexOS (sin levantar el servicio) ----------------
def main(argv):
    """`eco maquina estado`: el estado vigente desde pendientes.json (timer cada minuto).
    `eco maquina diario [--hoy AAAA-MM-DD]`: los diarios de los días terminados (timer diario, y al arrancar).
    Sin la isla (fuera de NexOS) no hace nada y sale 0."""
    import sys
    from . import capacidades, config
    if not argv or argv[0] not in ("estado", "diario"):
        print("uso: eco maquina estado | eco maquina diario [--hoy AAAA-MM-DD]", file=sys.stderr)
        return 2
    cfg = config.cargar()
    if not capacidades.hay_isla(cfg):
        return 0
    if argv[0] == "estado":
        cambios = sincronizar_estado(cfg)
        if cambios:
            print("estado vigente: " + ", ".join(f"{c} {n}" for c, n in cambios))
        return 0
    hoy = argv[argv.index("--hoy") + 1] if "--hoy" in argv and argv.index("--hoy") + 1 < len(argv) else None
    if hoy and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", hoy):
        print("--hoy: AAAA-MM-DD", file=sys.stderr)
        return 2
    hechos = escribir_diarios(cfg, hoy)
    if hechos:
        print("diarios: " + ", ".join(hechos))
    return 0
