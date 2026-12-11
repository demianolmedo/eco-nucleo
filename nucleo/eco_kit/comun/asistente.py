"""Estado del asistente de instalación y config.json armado desde sus respuestas (fase 5).

El estado vive en registro/asistente.json: paso, respuestas y, por bot, solo la huella de la llave y el dueño confirmado.
Nunca una llave, un código ni un token. Cerrar la app y reabrirla vuelve al mismo paso.

`config_desde` arma la configuración nueva a partir de la actual (empresa, avisos, pruebas) y de la plantilla elegida
(plantillas/equipos/<id>.json). Cada agente nace con valores seguros: nivel "pide" (Lee y pide permiso para cambiar),
sin herramientas, sin canal salvo que el dueño haya conectado y confirmado su bot. La lista de permitidos de cada bot
lleva solo el identificador numérico confirmado (E10); sin grupos.

`memoria_gb` y `recomendar` (mejora aprobada): la memoria de la máquina sugiere cuántos agentes
trabajan a la vez (2 con 8 GB, 4 con 16 GB y 8 con 32 GB o más, redondeando hacia abajo). La lectura no pide permisos.
"""
import copy, json, os, re, subprocess, sys
from . import config

PASOS = range(1, 10)
QUIEN = ("yo", "equipo")
PLANTILLAS = ("uno", "chico", "vacio")
RE_NOMBRE = re.compile(r"[a-z0-9][a-z0-9-]{0,24}")
MAX_AGENTES = 50


def _motores():
    from ..motores import base
    return tuple(base.conocidos())


def _motor_defecto():
    from ..motores import base
    return base.por_defecto()


def _ruta(cfg):
    return cfg.r("registro", "asistente.json")


def _kit():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def plantilla(pid):
    if pid not in PLANTILLAS:
        raise ValueError("plantilla desconocida")
    with open(os.path.join(_kit(), "plantillas", "equipos", f"{pid}.json")) as f:
        return json.load(f)


def leer(cfg):
    base = {"paso": 1, "quien": "yo", "motor": _motor_defecto(), "plantilla": "chico", "agentes": [], "bots": [], "aviso_visto": False,
            "hecho": False, "despiertos_max": None, "clave": False,
            # fase 11b: plantilla por rubro (valores por defecto que no rompen lo guardado antes)
            "rubro": "", "respuestas": {}, "tareas": [], "momento_6": "elegir", "recorrido_visto": False, "quien_contestado": False}
    try:
        with open(_ruta(cfg)) as f:
            d = json.load(f)
        if isinstance(d, dict):
            base.update({k: d[k] for k in base if k in d})
    except (OSError, ValueError):
        # NexOS, modo "ya instalado": un equipo que se instaló sin el asistente (NexOS, la terminal) no tiene su archivo.
        # Con equipo y sin archivo, el asistente no se muestra: la app abre directo en Equipo.
        if config.hay_equipo(cfg.raiz):
            base.update(hecho=True, paso=9)
    return {**base, "raiz": cfg.raiz}


def _escribir(cfg, d):
    os.makedirs(os.path.dirname(_ruta(cfg)), exist_ok=True)
    guardable = {k: v for k, v in d.items() if k != "raiz"}
    tmp = _ruta(cfg) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(guardable, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _ruta(cfg))


def validar_agentes(ags):
    if not isinstance(ags, list) or len(ags) > MAX_AGENTES:
        raise ValueError(f"agentes: una lista de hasta {MAX_AGENTES}")
    vistos, res = set(), []
    for a in ags:
        if not isinstance(a, dict):
            raise ValueError("agente: objeto")
        n, vis, que = str(a.get("nombre", "")), str(a.get("nombre_visible", "")), str(a.get("que_hace", ""))
        if not RE_NOMBRE.fullmatch(n) or n == "dueno" or n in vistos:
            raise ValueError(f"agente: nombre inválido o repetido: {n!r}")
        if len(vis) > 40 or len(que) > 80 or any(ord(c) < 32 for c in vis + que):
            raise ValueError(f"agente {n}: nombre visible hasta 40 y qué hace hasta 80 caracteres, sin controles")
        vistos.add(n)
        x = {"nombre": n, "nombre_visible": vis.strip(), "que_hace": que.strip()}
        if a.get("clave"):   # fase 11b: el agente de la plantilla de rubro del que sale
            if not RE_NOMBRE.fullmatch(str(a["clave"])):
                raise ValueError(f"agente {n}: clave de plantilla no válida")
            x["clave"] = a["clave"]
        res.append(x)
    return res


def guardar(cfg, cambios):
    """Aplica un cambio de la ventana. Solo los campos que la ventana puede tocar; bots, hecho y raíz los pone el núcleo."""
    d = leer(cfg)
    for k, v in (cambios or {}).items():
        if k == "paso":
            if v not in PASOS:
                raise ValueError("paso: de 1 a 9")
        elif k == "quien":
            if v not in QUIEN:
                raise ValueError("quien: yo o equipo")
        elif k == "motor":
            if v not in _motores():
                raise ValueError("motor: " + " o ".join(_motores()))
        elif k == "plantilla":
            if v not in PLANTILLAS:
                raise ValueError("plantilla: uno, chico o vacio")
        elif k == "agentes":
            v = validar_agentes(v)
        elif k == "aviso_visto":
            if not isinstance(v, bool):
                raise ValueError("aviso_visto: true o false")
        elif k == "rubro":
            from . import plantillas
            if v not in ("",) + plantillas.ORDEN:
                raise ValueError("rubro: uno de la lista o vacío")
        elif k == "respuestas":
            if not isinstance(v, dict) or len(v) > 5 or not all(isinstance(a, str) and RE_NOMBRE.fullmatch(a) and isinstance(b, str) and len(b) <= 200 for a, b in v.items()):
                raise ValueError("respuestas: hasta 5, clave a texto de hasta 200")
        elif k == "tareas":
            if not isinstance(v, list) or len(v) > 5 or not all(isinstance(x, str) and RE_NOMBRE.fullmatch(x) for x in v):
                raise ValueError("tareas: hasta 5 claves")
        elif k == "momento_6":
            if v not in ("elegir", "preguntas", "equipo"):
                raise ValueError("momento_6: elegir, preguntas o equipo")
        elif k in ("recorrido_visto", "quien_contestado"):
            if not isinstance(v, bool):
                raise ValueError("recorrido_visto: true o false")
        elif k == "despiertos_max":
            if not (isinstance(v, int) and 1 <= v <= 20):
                raise ValueError("despiertos_max: de 1 a 20")
        else:
            raise ValueError(f"campo desconocido: {k}")
        d[k] = v
    nombres = {a["nombre"] for a in d["agentes"]}
    d["bots"] = [b for b in d["bots"] if b.get("agente") in nombres]   # quitar un agente quita su bot
    _escribir(cfg, d)
    return d


def poner_bot(cfg, agente, usuario, huella):
    d = leer(cfg)
    d["bots"] = [b for b in d["bots"] if b["agente"] != agente] + [{"agente": agente, "usuario": usuario, "huella": huella, "dueno": None}]
    _escribir(cfg, d)
    return d


def poner_dueno(cfg, agente, uid, nombre):
    d = leer(cfg)
    b = next((x for x in d["bots"] if x["agente"] == agente), None)
    if not b:
        raise LookupError("ese agente no tiene bot")
    b["dueno"] = {"id": int(uid), "nombre": str(nombre)[:120]}
    _escribir(cfg, d)
    return d


def poner_clave(cfg):
    """La clave del paso 5 quedó guardada (en el llavero o en credenciales/): aquí solo la marca, nunca el valor."""
    d = leer(cfg)
    d["clave"] = True
    _escribir(cfg, d)


def volver(cfg):
    """Deshacer el primer plan (sin equipo otra vez): el asistente vuelve a la revisión, sin marca de terminado."""
    d = leer(cfg)
    d.update(hecho=False, paso=8)
    _escribir(cfg, d)


def marcar_hecho(cfg):
    d = leer(cfg)
    d.update(hecho=True, paso=9)
    _escribir(cfg, d)


# ---------------- memoria de la máquina ----------------
def memoria_gb(correr=subprocess.run, plataforma=None):
    """GB de memoria física, redondeado hacia abajo. None si no se puede leer."""
    plataforma = plataforma or sys.platform
    try:
        if plataforma == "darwin":
            r = correr(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=10)
            b = int(r.stdout.strip())
        elif plataforma.startswith("win"):
            r = correr(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"], capture_output=True, text=True, timeout=30)
            b = int(r.stdout.strip())
        elif plataforma.startswith("linux"):  # pedido 1 de NexOS: /proc/meminfo, en kB
            with open("/proc/meminfo") as f:
                b = next(int(l.split()[1]) * 1024 for l in f if l.startswith("MemTotal:"))
        else:
            return None
    except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
        return None
    return b // (1024 ** 3) if b > 0 else None


def recomendar(gb):
    """2 con 8 GB, 4 con 16 GB y 8 con 32 GB o más (hacia abajo). Con menos de 8 GB, 1."""
    if not gb:
        return 2
    return 8 if gb >= 32 else 4 if gb >= 16 else 2 if gb >= 8 else 1


# ---------------- config.json desde las respuestas ----------------
def _con_rubro(d, est, ags, nuevos):
    """Fase 11b: los agentes que salen de la plantilla de rubro toman su rol, nivel, herramientas y reglas (ya validados y
    personalizados); las respuestas van rotuladas a la presentación y a la nota "Datos del negocio"; las tareas elegidas
    entran a config.json (tareas_plantilla), así que forman parte del mismo plan y se van con Deshacer."""
    from . import plantillas
    pl = plantillas.cargar(est["rubro"])
    hecho = plantillas.personalizar(pl, est.get("respuestas") or {}, est.get("tareas") or [])
    por_clave = {a["clave"]: a for a in hecho["agentes"]}
    nombre_de = {}
    for a, nuevo in zip(ags, nuevos):
        t = por_clave.get(a.get("clave"))
        if not t:
            continue
        nombre_de[t["clave"]] = nuevo["nombre"]
        nuevo.update(rol=t["rol"], nivel=t["nivel"], herramientas=list(t["herramientas"]), reglas=list(t["reglas"]))
        if t["presentacion"]:
            nuevo.setdefault("identidad", {})["presentacion"] = t["presentacion"]
    if sum(1 for a in nuevos if a["rol"] == "coordinador") != 1:   # se quitó el coordinador de la plantilla: el primero lo es
        for i, a in enumerate(nuevos):
            a["rol"] = "coordinador" if i == 0 else ("area" if a["rol"] == "coordinador" else a["rol"])
    tareas = []
    for t in hecho["tareas"]:
        n = nombre_de.get(t["agente"])
        a = next((x for x in nuevos if x["nombre"] == n), None)
        if a and "tareas" in a.get("herramientas", []):   # si se borró el agente, sus tareas se van con él
            tareas.append({**t, "agente": n})
    d["tareas_plantilla"] = tareas
    d["datos_negocio"] = hecho["datos_negocio"]


def config_desde(base, est):
    """Configuración nueva (dict). `base` es la actual: se conservan empresa, avisos, arranque y pruebas."""
    d = copy.deepcopy(base)
    pl = plantilla(est.get("plantilla", "chico"))
    defecto = pl.get("por_defecto") or {}
    ags = validar_agentes(est.get("agentes") or [])
    if not ags:
        raise ValueError("hace falta al menos un agente")
    bots = {b["agente"]: b for b in est.get("bots") or [] if b.get("dueno")}
    nuevos = []
    for i, a in enumerate(ags):
        rol = "coordinador" if i == 0 else (pl["agentes"][i]["rol"] if i < len(pl["agentes"]) else "area")
        rol = "area" if i and rol == "coordinador" else rol
        nuevo = {"nombre": a["nombre"], "rol": rol, "funcion": a["que_hace"] or "Sin definir",
                 "canal": "telegram" if a["nombre"] in bots else defecto.get("canal", "ninguno"),
                 "nivel": defecto.get("nivel", "pide"), "herramientas": list(defecto.get("herramientas", []))}
        if a["nombre_visible"]:
            nuevo["identidad"] = {"nombre_visible": a["nombre_visible"]}
        nuevos.append(nuevo)
    if est.get("rubro"):
        _con_rubro(d, est, ags, nuevos)
    else:
        d.pop("tareas_plantilla", None)
        d.pop("datos_negocio", None)
    d["agentes"] = nuevos
    coord = next((a for a in nuevos if a["rol"] == "coordinador"), nuevos[0])
    d["coordinador"] = coord["nombre"]
    du = dict(d.get("dueno") or {})
    confirmados = [bots[a["nombre"]]["dueno"] for a in nuevos if a["nombre"] in bots]
    if confirmados:
        primero = bots[nuevos[0]["nombre"]]["dueno"] if nuevos[0]["nombre"] in bots else confirmados[0]
        du["telegram_id"] = int(primero["id"])
        du["nombre"] = du.get("nombre") or primero["nombre"] or "Dueño"
    else:
        du.pop("telegram_id", None)
        du["nombre"] = du.get("nombre") or "Dueño"
        d["avisos"] = {**(d.get("avisos") or {}), "canal": "ninguno"} if (d.get("avisos") or {}).get("canal", "telegram") == "telegram" else d.get("avisos")
    d["dueno"] = du
    # E10: cada bot que no es el del coordinador admite solo al dueño confirmado, por su identificador numérico
    d["personas"] = [{"id": f"dueno-{a['nombre']}"[:31], "nombre": bots[a["nombre"]]["dueno"]["nombre"] or du["nombre"], "agente": a["nombre"],
                      "telegram_id": int(bots[a["nombre"]]["dueno"]["id"])}
                     for a in nuevos[1:] if a["nombre"] in bots]
    if est.get("clave") and not any(c.get("id") == "principal" for c in d.get("cuentas") or []):
        d["cuentas"] = list(d.get("cuentas") or []) + [{"id": "principal", "tipo": "clave-anthropic", "etiqueta": "Clave"}]
    if est.get("despiertos_max"):
        d["despiertos_max"] = int(est["despiertos_max"])
    # fase 9, modo asistente: si se parte de la base mínima ("Mi empresa"), el nombre del negocio de las preguntas la nombra
    negocio = next((x["valor"] for x in d.get("datos_negocio") or [] if x.get("rotulo", "").lower().startswith("cómo se llama")), "")
    if negocio and (d.get("empresa") or {}).get("slug") == "mi-empresa":
        import unicodedata
        slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", negocio).encode("ascii", "ignore").decode().lower()).strip("-")[:31]
        if re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", slug or ""):
            d["empresa"] = {**d["empresa"], "nombre": negocio[:60], "slug": slug}
    d.setdefault("esquema", 2)
    return d
