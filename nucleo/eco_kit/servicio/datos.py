"""Lo que la API devuelve, armado desde los archivos del kit (solo lectura salvo donde se dice).

Formas: las de la ventana (app/src/api/esquemas.ts, fase 2). Nada de lo que sale lleva una credencial: las rutas que
podrían tocar una (credenciales, canales) no se leen aquí.
"""
import datetime, json, os, re, time
from ..comun import config, handoff, herramientas as catalogo
from ..motores import base as motores

ROL_APP = {"coordinador": "coordinador", "area": "area", "auditor": "revisor"}
NIVEL_APP = {"lee": "solo-lee", "pide": "lee-pide", "libre": "libre-carpeta"}
NIVEL_CFG = {v: k for k, v in NIVEL_APP.items()}
TONOS = ("cercano", "formal", "directo", "otro")
FUENTES = ("indice", "memorias", "cerebro", "handoff", "consulto")


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).astimezone().isoformat(timespec="seconds")


def _leer_json(ruta, defecto):
    try:
        with open(ruta) as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


# ---------------- estado y motores ----------------
def estado(cfg, version):
    from ..mac import despiertos, sesion
    from ..comun import apedido
    detenidos = 0
    for n in ([] if apedido.activo() else despiertos.deben_estar_despiertos(cfg)):  # a pedido: nada debe estar abierto
        if not sesion.abierta(cfg, n):
            detenidos += 1
    hay_motor = any(m.detectar(cfg).get("instalado") for m in motores.todos()) or \
        any(g.GENERADOR.disponible(cfg) for g in motores.generadores() if hasattr(getattr(g, "GENERADOR", None), "disponible")
            and motores.ofrecido(cfg, g.NOMBRE))
    salud = "sin-motor" if not hay_motor else ("detenido" if detenidos else "ok")
    res = {"version": version, "raiz": cfg.raiz, "salud": salud, "detenidos": detenidos}
    from ..comun import capacidades
    if capacidades.hay_isla(cfg):  # NexOS: la app muestra las secciones de la isla (Capacidades). En el escritorio no viene
        res["isla"] = True
    return res


def lista_motores(cfg, todos=False):
    res = []
    extra = [g.GENERADOR for g in motores.generadores() if not hasattr(g, "MOTOR")] if todos else []
    extra = [g for g in extra if motores.ofrecido(cfg, g.NOMBRE)]
    from ..comun import capacidades
    a_pedido = capacidades.motores_isla(cfg) if capacidades.hay_isla(cfg) else {}
    for m in motores.todos() + extra:
        d = m.detectar(cfg)
        if m.NOMBRE in a_pedido:   # NexOS, motores a pedido: lo instala el sistema (nix), que ya comprobó lo que bajó
            puesto = a_pedido[m.NOMBRE]["estado"] != "disponible"
            d = {**d, "instalado": puesto, "firma_ok": puesto, "version": a_pedido[m.NOMBRE].get("version") or d.get("version")}
        try:
            ses = m.sesion_estado(cfg) if d.get("instalado") else "sin-sesion"
        except Exception:
            ses = "sin-sesion"
        res.append({"id": m.NOMBRE, "instalado": bool(d.get("instalado")), "version": d.get("version"), "ruta": d.get("ruta"),
                    "firma_ok": bool(d.get("firma_ok")), "sesion": ses, **({"alcance": "generar" if m in extra else "app"} if todos else {}),
                    # NexOS: a pedido, con la capacidad que se instala por la puerta y su peso (si el panel lo midió)
                    **({"capacidad": a_pedido[m.NOMBRE]["id"], "descarga_mb": a_pedido[m.NOMBRE].get("descarga_mb")} if m.NOMBRE in a_pedido else {})})
    return res


# ---------------- a2a ----------------
A2A = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ACEPTADO de=(\S+) para=(\S+) id=(\d+)(?: respuesta-a=\d+)? :: (.*?)(?: \[identidad no verificada\])?$")


def mensajes_a2a(cfg, desde=None):
    """[(t, de, para, id, resumen)] del registro a2a (y su rotación .1)."""
    res = []
    for ruta in (cfg.r("registro", "a2a.log") + ".1", cfg.r("registro", "a2a.log")):
        try:
            with open(ruta, errors="ignore") as f:
                for l in f:
                    m = A2A.match(l.rstrip("\n"))
                    if not m:
                        continue
                    t = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
                    if desde is None or t >= desde:
                        res.append((t, m.group(2), m.group(3), int(m.group(4)), m.group(5)))
        except OSError:
            continue
    return res


def enlaces(cfg, n, ahora=None):
    """Pares que se hablaron en las últimas 24 h: [{a, mensajes_hoy, ultimo}]."""
    ahora = ahora or time.time()
    por = {}
    for t, de, para, _i, res in mensajes_a2a(cfg, ahora - 24 * 3600):
        if de == n and para in cfg.nombres():
            otro = para
        elif para == n and de in cfg.nombres():
            otro = de
        else:
            continue
        e = por.setdefault(otro, {"a": otro, "mensajes_hoy": 0, "ultimo": None, "_t": 0})
        e["mensajes_hoy"] += 1
        if t >= e["_t"]:
            e["_t"], e["ultimo"] = t, res[:200]
    return [{k: v for k, v in e.items() if k != "_t"} for e in sorted(por.values(), key=lambda x: -x["_t"])]


# ---------------- cerebro ----------------
def pistas(cfg, agente=None, desde=None):
    res = []
    try:
        with open(cfg.r("registro", "pistas.jsonl"), errors="ignore") as f:
            for l in f:
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                if (agente is None or d.get("agente") == agente) and (desde is None or d.get("t", 0) >= desde):
                    res.append(d)
    except OSError:
        pass
    return res


def _md(carpeta):
    res = []
    for base, dirs, archs in os.walk(carpeta):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        res += [os.path.join(base, a) for a in archs if a.endswith(".md")]
    return res


def anotaciones(cfg, n, desde):
    """Notas que el agente tocó desde `desde`: su memoria y su carpeta de área del cerebro."""
    from ..comun import cerebro
    zonas = [cfg.memoria(n), cerebro.carpeta_area(cfg, n)] if cfg.agente(n)["rol"] == "area" else [cfg.memoria(n)]
    return [p for z in zonas if z and os.path.isdir(z) for p in _md(z) if os.path.getmtime(p) >= desde
            and os.path.basename(p) not in ("MEMORY.md",)]


def equipo(cfg, ahora=None):
    from ..mac import despiertos, sesion
    from ..comun import apedido, conexiones
    ahora = ahora or time.time()
    hoy = time.mktime(datetime.date.fromtimestamp(ahora).timetuple())
    ags = []
    es_apedido = apedido.activo()
    panel = conexiones.leer(cfg) if es_apedido else None
    ok = conexiones.esperando_ok(cfg, panel) if es_apedido else None
    for a in cfg.agentes:
        n = a["nombre"]
        d = despiertos.estado_de(cfg, n)
        a_pedido = apedido.estado(cfg, n, ahora, panel, ok)  # a pedido: pausa, pide-permiso, trabajando, sin-conexion, esperando o listo
        if a_pedido:
            est = a_pedido
        elif a.get("pausado"):
            est = "pausa"
        elif d == "despierto":
            est = {"caido": "detenido"}.get(sesion.estado_contrato(cfg, n), sesion.estado_contrato(cfg, n))
        elif d == "dormido":
            est = "dormido"
        else:
            est = "detenido" if a["siempre_despierto"] else "dormido"
        ult = sesion.ultima_actividad(cfg, n) if d == "despierto" and not a_pedido else (apedido.ultima(cfg, n) if a_pedido else None)
        if not ult and os.path.exists(handoff.ruta(cfg, n)):
            ult = os.path.getmtime(handoff.ruta(cfg, n))
        extra = {"ultima_vez": iso(ult)} if ult else {}
        ags.append({
            **extra, "en_respaldo": False,  # el cambio de cuenta por cupo llega en la fase 8b
            "nombre": n, "nombre_visible": a["identidad"]["nombre_visible"][:200], "rol": ROL_APP[a["rol"]], "funcion": a["funcion"][:200],
            "motor": a.get("motor") or motores.por_defecto(), "estado": est, "siempre_despierto": a["siempre_despierto"],
            "canal": {"tipo": a["canal"], "via": a.get("canal_via", "oficial") if a["canal"] == "telegram" else None},
            "herramientas": catalogo.encendidas(a) or [h["id"] for h in catalogo.catalogo() if h["grupo"] != "trabajo"],
            "enlaces": enlaces(cfg, n, ahora),
            "cerebro": {"busco_hoy": len(pistas(cfg, n, hoy)), "anoto_hoy": len(anotaciones(cfg, n, hoy))},
        })
    res = {"agentes": ags, "despiertos_max": cfg.despiertos_max,
           "despiertos": len(despiertos.abiertos(cfg)),
           "cerebro": {"notas": len(_md(cfg.r("cerebro"))), "semantico": bool(cfg.cerebro.get("semantico"))}}
    if es_apedido:  # ecosistema isla y app, fase 1: el equipo corre a pedido; el encabezado cuenta estados, no despiertos
        res.update(modo="apedido", resumen=apedido.resumen([x["estado"] for x in ags]))
    return res


# ---------------- ficha ----------------
def _tono(t):
    t = (t or "").strip().lower()
    return t if t in TONOS else ("otro" if t else "cercano")


def memorias_de(cfg, n):
    base = cfg.memoria(n)
    return [p for p in _md(base) if os.path.basename(p) not in ("MEMORY.md", "handoff_latest.md")] if os.path.isdir(base) else []


def fuentes_memoria(cfg, n, ahora=None):
    """Las cinco fuentes de DISENO 4.3: índice, memorias, cerebro, último handoff y lo que consultó."""
    ahora = ahora or time.time()
    ind = os.path.join(cfg.memoria(n), "MEMORY.md")
    try:
        lineas = [l for l in open(ind, errors="ignore").read().splitlines() if l.strip()]
    except OSError:
        lineas = []
    h = handoff.ruta(cfg, n)
    hoy = time.mktime(datetime.date.fromtimestamp(ahora).timetuple())
    p = pistas(cfg, n)
    return {
        "indice": {"lineas": len(lineas), "tope": cfg.mant["indice_lineas"], "muestra": [l[:200] for l in lineas[:25]]},
        "memorias": {"notas": len(memorias_de(cfg, n)),
                     "muestra": [os.path.basename(x) for x in sorted(memorias_de(cfg, n), key=os.path.getmtime, reverse=True)[:25]]},
        "cerebro": {"notas": len(_md(cfg.r("cerebro")))},
        "handoff": {"existe": os.path.exists(h), "fecha": iso(os.path.getmtime(h)) if os.path.exists(h) else None,
                    "problemas": handoff.revisar_uno(cfg, n), "texto": open(h, errors="ignore").read()[:4000] if os.path.exists(h) else ""},
        "consulto": {"hoy": len([x for x in p if x.get("t", 0) >= hoy]),
                     "ultimos": [{"hora": iso(x["t"]), "mensaje": x.get("mensaje", "")[:200], "punteros": x.get("punteros", [])[:8]}
                                 for x in sorted(p, key=lambda x: -x.get("t", 0))[:25]]},
    }


def ficha(cfg, n):
    a = cfg.agente(n)
    ide = a["identidad"]
    reglas = []
    try:
        reglas = [l[2:].strip()[:200] for l in open(os.path.join(cfg.carpeta_agente(n), "reglas.md"), errors="ignore") if l.startswith("- ")][:50]
    except OSError:
        pass
    return {
        "nombre": n,
        "identidad": {"nombre_visible": ide["nombre_visible"][:200], "foto": (ide.get("foto") or None) and ide["foto"][:40],
                      "tono": _tono(ide.get("tono")), "presentacion": ide.get("presentacion", "")[:4000]},
        "rol": {"tipo": ROL_APP[a["rol"]], "funcion": a["funcion"][:200], "reglas": reglas, "respaldo": a.get("respaldo") or []},
        "herramientas": catalogo.encendidas(a) or [h["id"] for h in catalogo.catalogo() if h["grupo"] != "trabajo"],
        "escritura": list(a.get("escritura") or []),
        "nivel": NIVEL_APP[a.get("nivel", "pide")],
        "permisos_extra": [f"{e.get('herramienta')}: {e.get('patron')}"[:200] for e in a["permisos_extra"]],
        "canal": {"tipo": a["canal"], "via": a.get("canal_via", "oficial") if a["canal"] == "telegram" else None,
                  "permitidos": [int(x) for x in cfg.permitidos_bot(n) if str(x).lstrip("-").isdigit() and int(x) > 0]},
        "memoria": fuentes_memoria(cfg, n),
    }


# ---------------- aprobaciones ----------------
IRREVERSIBLE = re.compile(r"\b(rm|rmdir|mv|curl|wget|ssh|scp|npm|pip|brew|git\s+push|sendMessage)\b|mcp__", re.I)


def _irreversible(cfg, p):
    """E15: una de las cinco clases irreversibles (comun/irreversibles.py) o la marca amplia de siempre (regex)."""
    from ..comun import irreversibles
    if p.get("tipo", "permiso") != "permiso":
        return False
    try:
        carpeta = cfg.carpeta_agente(p.get("agente"))
    except Exception:
        carpeta = None
    return bool(irreversibles.clase(p.get("herramienta", ""), p.get("entrada") or {}, carpeta) or IRREVERSIBLE.search(p.get("accion", "")))


def _extra_propuesta(p):
    """Propuestas de agente y de habilidad (fase 7): la ficha o el texto completo, para leerlos antes de aprobar."""
    if p.get("tipo") == "propuesta-agente" and isinstance(p.get("ficha"), dict):
        return {"ficha": p["ficha"]}
    if p.get("tipo") == "propuesta-habilidad" and isinstance(p.get("habilidad"), dict):
        return {"habilidad": {"nombre": p["habilidad"].get("nombre", "")[:200], "texto": p["habilidad"].get("texto", "")[:20000]}}
    return {}


def aprobaciones(cfg):
    ped = _leer_json(cfg.r("registro", "permisos.json"), {}).get("pedidos", {})
    res = []
    for pid, p in ped.items():
        try:
            num = int(pid.split("-")[1])
        except (IndexError, ValueError):
            continue
        est = p.get("estado")
        estado_app = "pendiente" if est == "abierto" else ("rechazada" if est in ("rechazado", "vencido") else "aprobada")
        porque = ((p.get("entrada") or {}).get("description") or "")
        res.append({"id": pid, "n": num, "agente": p.get("agente"), "tipo": p.get("tipo", "permiso"),
                    "quiere": (porque or f"{p.get('herramienta')}: {p.get('accion', '')}")[:200],
                    "porque": porque[:200], "accion": f"{p.get('herramienta')}: {p.get('accion', '')}"[:4000],
                    "irreversible": _irreversible(cfg, p), "estado": estado_app,
                    "cuando": iso(p.get("creado", 0)), **_extra_propuesta(p), **({"por": p["_por"]} if p.get("_por") else {})})
    return res


# ---------------- tareas ----------------
def tareas(cfg):
    from ..mac import tareas as t
    res = []
    d = t.leer(cfg)
    ids = _ids(cfg, "tareas", list(d))
    for k, v in d.items():
        num = ids[k]
        try:
            desde = time.mktime(time.strptime(v.get("creada", ""), "%Y-%m-%d %H:%M"))
        except ValueError:
            desde = 0
        res.append({"id": f"T-{num}", "n": num, "titulo": v.get("texto", "")[:200], "agente": v.get("agente"),
                    "estado": "parada" if v.get("parada") else "fija", "desde": iso(desde), "repetir": v.get("cron", "")[:60],
                    "_clave": k})
    return res


def _ids(cfg, serie, claves):
    """Números estables para claves internas (rutas de notas, ids de tareas): registro/ids-<serie>.json."""
    ruta = cfg.r("registro", f"ids-{serie}.json")
    d = _leer_json(ruta, {"n": 0, "ids": {}})
    cambio = False
    for c in claves:
        if c not in d["ids"]:
            d["n"] += 1
            d["ids"][c] = d["n"]
            cambio = True
    if cambio:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta + ".tmp", "w") as f:
            json.dump(d, f)
        os.replace(ruta + ".tmp", ruta)
    return d["ids"]


# ---------------- notas (cerebro y memorias) ----------------
CARPETA_APP = {"0-entrada": "por-ordenar", "1-proyectos": "proyectos", "2-areas": "areas", "3-recursos": "recursos",
               "4-archivo": "archivo", "diarias": "diario"}


def notas(cfg):
    """Cerebro y memoria de cada agente. Fuente: cerebro, memorias, indice o handoff (filtro `fuente`)."""
    from ..comun import cerebro
    filas = []
    for p in _md(cfg.r("cerebro")):
        rel = os.path.relpath(p, cfg.r("cerebro"))
        primera = rel.split(os.sep)[0]
        fm = {}
        try:
            fm = cerebro.frontmatter(open(p, errors="ignore").read(4000))[0] or {}
        except Exception:
            fm = {}
        quien = next((n for n in cfg.nombres() if rel.startswith(f"2-areas{os.sep}{n}{os.sep}")), cfg.coordinador)
        filas.append({"_ruta": p, "titulo": os.path.splitext(os.path.basename(p))[0][:200], "carpeta": CARPETA_APP.get(primera, "recursos"),
                      "tema": str((fm.get("tags") or [""])[0] if isinstance(fm.get("tags"), list) else fm.get("tags") or "")[:40],
                      "quien": quien, "agente": quien, "fuente": "cerebro", "origen": "agente", "_t": os.path.getmtime(p),
                      **_meta_nota(fm, quien, os.path.relpath(p, cfg.raiz))})
    for n in cfg.nombres():
        for p in _md(cfg.memoria(n)) if os.path.isdir(cfg.memoria(n)) else []:
            b = os.path.basename(p)
            fuente = "indice" if b == "MEMORY.md" else ("handoff" if b == "handoff_latest.md" else "memorias")
            try:
                from ..comun import cerebro
                fm = cerebro.frontmatter(open(p, errors="ignore").read(4000))[0] or {}
            except Exception:
                fm = {}
            filas.append({"_ruta": p, "titulo": os.path.splitext(b)[0][:200], "carpeta": "areas", "tema": "", "quien": n, "agente": n,
                          "fuente": fuente, "origen": "agente", "_t": os.path.getmtime(p), **_meta_nota(fm, n, b)})
    for x in pistas(cfg):
        pass  # "consulto" no son notas: van en la ficha (fuentes_memoria) y como filtro devuelve las notas que se le acercaron
    ids = _ids(cfg, "notas", [os.path.relpath(f["_ruta"], cfg.raiz) for f in filas])
    for f in filas:
        f["n"] = ids[os.path.relpath(f["_ruta"], cfg.raiz)]
        f["id"] = f"N-{f['n']}"
        f["fecha"] = iso(f["_t"])
    consultadas = {}
    for x in pistas(cfg):
        for r in x.get("punteros") or []:
            consultadas.setdefault(r, set()).add(x.get("agente"))
    for f in filas:
        f["_consultada_por"] = consultadas.get(os.path.relpath(f["_ruta"], cfg.raiz), set())
    return filas


TIPO_NOTA = {"persona": "persona", "user": "persona", "proyecto": "proyecto", "project": "proyecto", "feedback": "forma",
             "forma": "forma", "reference": "referencia", "referencia": "referencia"}


def _meta_nota(fm, quien, ref):
    """Opcionales de la Nota de la ventana: tipo, reemplazada y de dónde vino."""
    res = {"vino": {"quien": str(fm.get("agent") or quien)[:200], "desde": "archivo" if fm.get("fuente") or fm.get("source") else "conversacion",
                    "ref": str(ref)[:200]}}
    t = TIPO_NOTA.get(str((fm.get("metadata") or {}).get("type") if isinstance(fm.get("metadata"), dict) else fm.get("type") or "").lower())
    if t:
        res["tipo"] = t
    if fm.get("superada_por"):
        res["reemplazada"] = True
    return res


def publica(nota):
    return {k: v for k, v in nota.items() if not k.startswith("_")}


# ---------------- actividad ----------------
def actividad(cfg):
    res = []
    for t, de, para, i, resumen in mensajes_a2a(cfg):
        res.append({"id": f"A-{i}", "hora": iso(t), "de": de if de in cfg.nombres() else (de if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", de) else "sistema"),
                    "para": para[:40], "tipo": "mensaje", "resumen": resumen[:200], "_t": t})
    from ..comun import actividad as acc
    for d in acc.leer(cfg):  # acciones del sistema (por ejemplo, skills en cuarentena al abrir una sesión)
        res.append({"id": f"A-{5000000 + d['n']}", "hora": iso(d.get("t", 0)), "de": str(d.get("de") or "sistema")[:40],
                    "para": str(d.get("para") or "dueno")[:40], "tipo": d.get("tipo") if d.get("tipo") in ("accion", "aviso", "cambio-cuenta") else "accion",
                    "resumen": str(d.get("resumen") or "")[:200], "_t": d.get("t", 0)})
    return res


# ---------------- herramientas y cuentas ----------------
def herramientas(cfg):
    res = []
    for h in catalogo.catalogo():
        x = {"id": h["id"], "grupo": h["grupo"], "nombre": h["nombre"][:200], "disponible": bool(h.get("disponible", True)),
             "motivo": h.get("motivo"), "que": h["que_permite"][:200], "que_permite": h["que_permite"][:200], "solo_lectura": bool(h.get("solo_lectura"))}
        if h.get("lee"):
            x["lee"] = h["lee"][:200]
        res.append(x)
    return res


def permisos_extra(cfg, n):
    """Permisos extra del agente: los que dio el dueño (config) y los que dejó el coordinador para siempre (permisos-ampliados)."""
    a = cfg.agente(n)
    try:
        desde_cfg = iso(os.path.getmtime(cfg.r("config.json")))
    except OSError:
        desde_cfg = iso(time.time())
    res = [{"id": f"dueno-{i + 1}", "permiso": f"{e.get('herramienta')}: {e.get('patron')}"[:200], "desde": desde_cfg, "quien": "Dueño"}
           for i, e in enumerate(a["permisos_extra"])]
    ruta = cfg.r("permisos-ampliados", f"{n}.json")
    amp = _leer_json(ruta, [])
    for i, e in enumerate(amp if isinstance(amp, list) else []):
        res.append({"id": f"coordinador-{i + 1}", "permiso": f"{e.get('herramienta')}: {e.get('patron')}"[:200],
                    "desde": iso(os.path.getmtime(ruta)), "quien": "Coordinador"})
    return res


def personas(cfg, n):
    """Quién puede escribirle por Telegram: id numérico y nombre (E10)."""
    nombres = {str(p.get("telegram_id")): p["nombre"] for p in cfg.personas_de(n) if p.get("telegram_id") is not None}
    if n == cfg.coordinador and cfg.dueno.get("telegram_id"):
        nombres.setdefault(str(cfg.dueno["telegram_id"]), cfg.dueno["nombre"])
    return [{"id": int(i), "nombre": nombres.get(i, "")[:200]} for i in cfg.permitidos_bot(n) if str(i).lstrip("-").isdigit() and int(i) > 0]


def papelera(cfg):
    base = cfg.r("servicio", "papelera")
    res = []
    for f in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if f.endswith(".json"):
            d = _leer_json(os.path.join(base, f), {})
            a = d.get("agente") or {}
            if d.get("vence", 0) < time.time():
                continue
            nv = ((a.get("identidad") or {}).get("nombre_visible") or a.get("nombre", "").replace("-", " ").capitalize())
            res.append({"nombre": a.get("nombre"), "nombre_visible": nv[:200], "cuando": iso(d.get("quitado", 0))})
    return res


def cupo_publico(c):
    """Las horas de renovación en ISO, como el resto de la API."""
    return {**c, "renueva": iso(c["renueva"]) if c.get("renueva") else None,
            "ventanas": {k: {"pct": w["pct"], "renueva": iso(w["renueva"])} for k, w in (c.get("ventanas") or {}).items()}}


def cuentas(cfg):
    """Fase 8b: cada cuenta con su medidor de cupo (comun/cuentas.estado) y los agentes que corren con ella ahora."""
    from ..comun import cuentas as cu, conexiones, apedido
    usadas = {r.get("cuenta") for a in cfg.agentes for r in (a.get("respaldo") or [])[:1]}
    res = []
    del_panel = conexiones.publicas(cfg, apedido.activo())   # ecosistema isla y app, fase 2: las "de este equipo", solo lectura
    for i, c in enumerate(cu.estado(cfg)):
        c.update(papel="principal" if i == 0 else "respaldo", en_uso=c["id"] in usadas or bool(c["agentes"]), cupo=cupo_publico(c["cupo"]))
        if del_panel:
            c["origen"] = "propia"
        res.append(c)
    ya = {c["id"] for c in res}
    return res + [c for c in del_panel if c["id"] not in ya]


def conexiones_lista(cfg):
    """GET /v1/conexiones: las conexiones que informa el panel de la isla (sin el archivo, ninguna). Pagina en rutas.py."""
    from ..comun import conexiones, apedido
    return conexiones.publicas(cfg, apedido.activo())
