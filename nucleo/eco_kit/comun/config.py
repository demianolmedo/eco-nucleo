"""Configuración por empresa: lectura, valores por defecto, validación y rutas.

Un solo archivo, config.json, sin valores de credenciales. Todo lo demás del kit pregunta aquí
por nombres y rutas: ningún script lleva escrito un dato de la empresa.
"""
import json, os, re
from .salida import ErrorUso
from .credenciales_escaneo import clase_de

ESQUEMA = 2          # fase 3: versión 2 (identidad, herramientas, motor, nivel, canal_via, cuentas, despiertos_max)
ESQUEMAS = (1, 2)    # una configuración versión 1 se sigue leyendo, con los valores por defecto de la 2
# fase 3 (PLAN 2.6): no hay tope de agentes creados; el tope es de agentes despiertos a la vez.
DESPIERTOS_MAX = 4
NIVELES = ("lee", "pide", "libre")
CANAL_VIA = ("oficial", "puente")
# PLAN 2.8 (los mismos nombres que la ventana, app/src/api/esquemas.ts): suscripción de Claude, clave de Anthropic,
# ChatGPT, clave de OpenAI y modelo local. Nunca la credencial: esa va al llavero.
def tipos_cuenta():
    """{tipo: motor}. Cada adaptador declara los suyos (motores/<m>.py: TIPOS_CUENTA); más los de motores sin adaptador."""
    from ..motores import base as motores
    return motores.tipos_cuenta()
IDENTIDAD = ("nombre_visible", "foto", "tono", "presentacion")
RE_ID = r"[a-z0-9][a-z0-9-]{0,30}"
ROLES = ("coordinador", "area", "auditor")
TIPOS_DATOS = ("postgres", "mysql", "sqlite", "carpeta", "servicio")  # servicio (1.1.0): una API externa con su credencial (p. ej. ADO)
MANTENIMIENTO = {
    "guardia_min": 30, "medicion": "08:30", "prueba": "09:00",
    "indice_lineas": 200, "indice_kb": 25, "a2a_por_hora": 30, "plazo_entrega_min": 30,
    "atraso_tarea_h": 6, "a2a_dias": 90, "disco_min_gb": 5, "colgado_min": 20,
}
PERMISOS = {"plazo_coordinador_min": 30, "vencimiento_h": 24, "una_vez_min": 60, "abiertos_max": 10}
ACTUALIZACIONES = {"modo": "automatico", "fuente": "", "hora": "03:30"}
# 1.1.0: arranque. "gui" (por defecto, como en 1.0.0): LaunchAgent del usuario con sesión gráfica iniciada.
# "sistema": LaunchDaemon de root con UserName=<usuario> (para un usuario sin sesión gráfica). El plist lo instala root
# desde su propio repositorio; el kit solo comprueba que esté cargado. "log": ruta absoluta FUERA de la raíz.
# "marca": archivo que deja root cuando el filtro de red está cargado; sin marca reciente, el latido no abre sesiones.
ARRANQUE = {"modo": "gui", "usuario": "", "log": "", "marca": "", "marca_max_min": 3}
# 1.2.0: cerebro organizado. Todo opcional: sin "cerebro" en la configuración, el kit se comporta como 1.1.x (salvo las
# carpetas nuevas del cerebro, que se crean vacías). "dominios": lista cerrada de tags de dominio (sin #); vacía = no se
# exige tag. "fuentes": carpetas de SOLO LECTURA fuera de la raíz que el buscador indexa como "biblioteca" (.md y .txt).
# "semantico": embeddings locales (Ollama) que se combinan con las palabras; solo direcciones de este equipo.
CEREBRO = {"dominios": [], "fuentes": [], "semantico": {}, "pista_max": 4}
LOCALES = ("127.0.0.1", "localhost", "[::1]")


def _hhmm(v):
    return isinstance(v, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v) is not None


def _valores(obj, ruta=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _valores(v, f"{ruta}.{k}" if ruta else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _valores(v, f"{ruta}[{i}]")
    elif isinstance(obj, str):
        yield ruta, obj


def validar(d):
    """Devuelve la lista de errores de una configuración (vacía si es válida)."""
    e = []
    if not isinstance(d, dict):
        return ["la configuración no es un objeto JSON"]
    if d.get("esquema") not in ESQUEMAS:
        e.append(f"esquema: se esperaba {ESQUEMA} (o 1, que se sigue leyendo)")
    emp = d.get("empresa") or {}
    for campo in ("nombre", "slug", "zona_horaria"):
        if not emp.get(campo):
            e.append(f"empresa.{campo}: falta")
    slug = emp.get("slug") or ""
    if slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,30}", slug):
        e.append("slug no válido")
    if emp.get("zona_horaria"):
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(emp["zona_horaria"])
        except Exception:
            e.append("zona horaria no válida")
    fq = emp.get("franja_quieta", ["02:00", "05:00"])
    if not (isinstance(fq, list) and len(fq) == 2 and all(_hhmm(x) for x in fq)):
        e.append("empresa.franja_quieta: se esperan dos horas HH:MM")
    du = d.get("dueno") or {}
    # 1.1.0: sin bot de avisos y sin agentes con bot, el telegram_id del dueño no hace falta (0 o ausente).
    sin_telegram = (d.get("avisos") or {}).get("canal", "telegram") == "ninguno" and \
        all(_canal(a) == "ninguno" for a in (d.get("agentes") or []))
    tg = du.get("telegram_id")
    if not du.get("nombre"):
        e.append("dueno: faltan nombre o telegram_id numérico")
    elif sin_telegram and tg in (None, 0):
        pass
    elif not str(tg if tg is not None else "").lstrip("-").isdigit() or (not sin_telegram and tg in (None, 0)):
        e.append("dueno: faltan nombre o telegram_id numérico")

    ags = d.get("agentes") or []
    if not ags:
        e.append("agentes: hace falta al menos uno")
    vistos = set()
    for a in ags:
        n = a.get("nombre") or ""
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,24}", n):
            e.append(f"agente: nombre no válido: {n!r}")
        if n == "dueno":
            e.append("agente: el nombre dueno está reservado (es el destinatario del buzón del dueño)")
        if n in vistos:
            e.append(f"agente repetido: {n}")
        vistos.add(n)
        if a.get("rol") not in ROLES:
            e.append(f"agente {n}: rol desconocido")
        if not a.get("funcion"):
            e.append(f"agente {n}: falta la función")
        if a.get("llave_tipo", "suscripcion") not in ("suscripcion", "api"):
            e.append(f"agente {n}: llave_tipo debe ser suscripcion o api")
        if a.get("canal", "telegram") not in ("telegram", "ninguno"):
            e.append(f"agente {n}: canal debe ser telegram o ninguno")
        for campo in ("admin", "admin_web", "mcp_propios"):
            if not isinstance(a.get(campo, False), bool):
                e.append(f"agente {n}: {campo} debe ser true o false")
        if a.get("admin") and a.get("rol") == "auditor":
            e.append(f"agente {n}: el auditor no puede ser admin")
        e.extend(_validar_agente_v2(n, a, d))
    if len([a for a in ags if a.get("admin")]) > 1:
        e.append("solo puede haber un agente admin")
    arr = {**ARRANQUE, **(d.get("arranque") or {})}
    if arr["modo"] not in ("gui", "sistema"):
        e.append("arranque.modo: gui o sistema")
    if arr["modo"] == "sistema":
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", arr.get("usuario") or ""):
            e.append("arranque.usuario: hace falta el usuario de macOS que corre el kit")
        if not os.path.isabs(arr.get("log") or ""):
            e.append("arranque.log: hace falta una ruta absoluta, fuera de la raíz")
    if arr.get("marca") and not os.path.isabs(arr["marca"]):
        e.append("arranque.marca: tiene que ser una ruta absoluta")
    if not (isinstance(arr.get("marca_max_min"), int) and arr["marca_max_min"] > 0):
        e.append("arranque.marca_max_min: un entero mayor que 0")
    coord = d.get("coordinador")
    coords = [a for a in ags if a.get("rol") == "coordinador"]
    if not coord or coord not in vistos or len(coords) != 1 or coords[0].get("nombre") != coord:
        e.append("falta el coordinador")

    con_bot = {a["nombre"] for a in ags if a.get("nombre") and _canal(a) == "telegram"}
    con_gente = set()
    ids = set()
    por_bot = {}
    for p in d.get("personas") or []:
        pid = p.get("id") or ""
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", pid):
            e.append(f"persona: id no válido: {pid!r}")
        if pid in ids:
            e.append(f"persona repetida: {pid}")
        ids.add(pid)
        if not p.get("nombre"):
            e.append(f"persona {pid}: falta el nombre")
        ag = p.get("agente")
        if ag not in vistos:
            e.append(f"persona {pid}: el agente {ag} no existe")
        else:
            con_gente.add(ag)
            tg = p.get("telegram_id")
            if tg is not None:
                if tg in por_bot.setdefault(ag, set()):
                    e.append(f"persona {pid}: telegram_id repetido en el bot de {ag}")
                por_bot[ag].add(tg)
    if coord in con_bot and du.get("telegram_id") is not None:
        con_gente.add(coord)  # al coordinador siempre le escribe el dueño
    for n in sorted(con_bot - con_gente):
        e.append(f"el agente {n} tiene bot pero nadie puede escribirle")

    e.extend(_validar_plantilla_rubro(d, ags))
    for f in d.get("datos") or []:
        if f.get("tipo") not in TIPOS_DATOS:
            e.append(f"datos {f.get('nombre')}: tipo no soportado")
        if not f.get("nombre") or not f.get("credencial_en"):
            e.append("datos: faltan nombre o credencial_en")
    av = d.get("avisos") or {}
    if av.get("canal", "telegram") not in ("telegram", "ninguno", "coordinador"):
        e.append("avisos.canal: telegram, coordinador o ninguno")
    if av.get("canal") == "coordinador" and coord and _canal(next((a for a in ags if a.get("nombre") == coord), {})) != "telegram":
        e.append("avisos.canal coordinador: el coordinador tiene que tener canal telegram")
    for a in av.get("criticos_a") or []:
        if a not in vistos:
            e.append(f"avisos.criticos_a: el agente {a} no existe")
    for v in av.get("vigilar") or []:
        if v.get("tipo") not in ("existe", "log") or not v.get("clave") or not os.path.isabs(v.get("archivo") or ""):
            e.append(f"avisos.vigilar: cada entrada necesita clave, tipo (existe o log) y archivo absoluto ({v.get('clave')})")
    pp = av.get("pendientes_publico")
    if pp is not None:
        r = os.path.realpath(os.path.expanduser(d.get("raiz") or f"~/ecosistema-{(d.get('empresa') or {}).get('slug', '')}"))
        if not isinstance(pp, str) or not os.path.isabs(pp) or os.path.realpath(pp) == r or os.path.realpath(pp).startswith(r + os.sep):
            e.append("avisos.pendientes_publico: una ruta absoluta fuera de la raíz (1.1.2)")
    from ..motores import base as motores
    e.extend(motores.validar_config(d))
    e.extend(_validar_equipo_v2(d))
    if not isinstance(d.get("llave_compartida", False), bool):
        e.append("llave_compartida: true o false")
    act = d.get("actualizaciones") or {}
    if act.get("modo", "automatico") not in ("automatico", "con-aprobacion"):
        e.append("actualizaciones.modo: automatico o con-aprobacion")
    e.extend(_validar_cerebro(d.get("cerebro")))
    from . import identidad  # pedido 10: modo de un usuario por agente, reserva y los campos usuario y codigo de las fichas
    e.extend(identidad.validar(d))
    for ruta, v in _valores(d):
        if clase_de(v):
            e.append(f"hay un valor con forma de credencial en {ruta}")
    return e


def _validar_plantilla_rubro(d, ags):
    """Fase 11b: lo que deja una plantilla por rubro. tareas_plantilla: hasta 5, con agente que existe y tiene la herramienta
    tareas, cron de 5 campos que corre como mucho una vez por día y textos sin saltos de línea. datos_negocio: hasta 5
    renglones rotulados, sin saltos de línea (son datos, no instrucciones)."""
    e = []
    sin_salto = lambda t, tope: isinstance(t, str) and 0 < len(t) <= tope and not any(ord(c) < 32 for c in t)  # noqa: E731
    tps = d.get("tareas_plantilla")
    if tps is not None:
        if not isinstance(tps, list) or len(tps) > 5:
            return ["tareas_plantilla: una lista de hasta 5"]
        por_nombre = {a.get("nombre"): a for a in ags}
        claves = set()
        for t in tps:
            if not isinstance(t, dict) or set(t) - {"clave", "agente", "cron", "titulo", "texto"}:
                e.append("tareas_plantilla: cada una lleva solo clave, agente, cron, titulo y texto")
                continue
            c = t.get("clave")
            if not isinstance(c, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,24}", c) or c in claves:
                e.append(f"tareas_plantilla: clave no válida o repetida: {c!r}")
            claves.add(c)
            a = por_nombre.get(t.get("agente"))
            if not a:
                e.append(f"tareas_plantilla {c}: el agente {t.get('agente')!r} no existe")
            elif "tareas" not in (a.get("herramientas") or []):
                e.append(f"tareas_plantilla {c}: el agente {a['nombre']} no tiene la herramienta tareas")
            campos = str(t.get("cron", "")).split()
            if len(campos) != 5 or not re.fullmatch(r"\d{1,2}", campos[0]) or not re.fullmatch(r"\d{1,2}", campos[1]) \
                    or not 0 <= int(campos[0]) <= 59 or not 0 <= int(campos[1]) <= 23 \
                    or not all(re.fullmatch(r"[0-9*,/-]{1,30}", x) for x in campos[2:]):
                e.append(f"tareas_plantilla {c}: cron de 5 campos que corre como mucho una vez por día")
            if not sin_salto(t.get("titulo"), 60) or not sin_salto(t.get("texto"), 600):
                e.append(f"tareas_plantilla {c}: titulo hasta 60 y texto hasta 600, sin saltos de línea")
    dn = d.get("datos_negocio")
    if dn is not None:
        if not isinstance(dn, list) or len(dn) > 5 or not all(isinstance(x, dict) and set(x) == {"rotulo", "valor"}
                                                              and sin_salto(x["rotulo"], 80) and sin_salto(x["valor"], 80) for x in dn):
            e.append("datos_negocio: hasta 5 renglones {rotulo, valor} de hasta 80 caracteres, sin saltos de línea")
    return e


def _validar_agente_v2(n, a, d):
    """Fase 3: campos de la versión 2 de cada agente (todos opcionales; sin ellos valen los de por defecto)."""
    e = []
    ide = a.get("identidad")
    if ide is not None:
        if not isinstance(ide, dict) or set(ide) - set(IDENTIDAD) or not all(isinstance(v, str) for v in ide.values()):
            e.append(f"agente {n}: identidad es un objeto con {', '.join(IDENTIDAD)} (textos)")
        else:
            if len(ide.get("nombre_visible", "")) > 40:
                e.append(f"agente {n}: identidad.nombre_visible de hasta 40 caracteres")
            if len(ide.get("presentacion", "")) > 600 or len(ide.get("tono", "")) > 200:
                e.append(f"agente {n}: identidad.presentacion hasta 600 y tono hasta 200 caracteres")
            foto = ide.get("foto", "")
            if foto and (os.path.isabs(foto) or ".." in foto.split("/") or not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}\.(png|jpg|jpeg|webp)", foto)):
                e.append(f"agente {n}: identidad.foto es una ruta relativa a la carpeta del agente (png, jpg o webp)")
    her = a.get("herramientas")
    if her is not None:
        if not (isinstance(her, list) and all(isinstance(x, str) and re.fullmatch(RE_ID, x) for x in her)) or len(set(her)) != len(her):
            e.append(f"agente {n}: herramientas es una lista de ids sin repetir")
        else:
            from . import herramientas as catalogo
            for x in her:
                if not catalogo.existe(x):
                    e.append(f"agente {n}: la herramienta {x} no está en el catálogo")
                elif not catalogo.por_id()[x].get("disponible", True):
                    e.append(f"agente {n}: la herramienta {x} no está disponible todavía ({catalogo.por_id()[x].get('motivo', '')})")
    esc = a.get("escritura")
    if esc is not None:
        from . import herramientas as catalogo
        if not (isinstance(esc, list) and all(isinstance(x, str) and catalogo.existe(x) and catalogo.por_id()[x]["grupo"] == "datos" for x in esc)):
            e.append(f"agente {n}: escritura es una lista de herramientas de Datos de la empresa")
    if a.get("nivel", "pide") not in NIVELES:
        e.append(f"agente {n}: nivel debe ser lee, pide o libre")
    if a.get("canal_via", "oficial") not in CANAL_VIA:
        e.append(f"agente {n}: canal_via debe ser oficial o puente")
    if not isinstance(a.get("siempre_despierto", False), bool):
        e.append(f"agente {n}: siempre_despierto debe ser true o false")
    if not isinstance(a.get("pausado", False), bool):
        e.append(f"agente {n}: pausado debe ser true o false")
    reg = a.get("reglas")
    if reg is not None and not (isinstance(reg, list) and len(reg) <= 50 and all(isinstance(x, str) and 0 < len(x) <= 200 and "\n" not in x for x in reg)):
        e.append(f"agente {n}: reglas es una lista de hasta 50 frases de hasta 200 caracteres")
    ids_cuentas = {c.get("id") for c in d.get("cuentas") or [] if isinstance(c, dict)}
    res = a.get("respaldo")
    if res is not None:
        if not isinstance(res, list) or len(res) > 8 or not all(isinstance(r, dict) and set(r) <= {"cuenta", "modelo"} for r in res):
            e.append(f"agente {n}: respaldo es una lista de pares {{cuenta, modelo}}")
        else:
            for r in res:
                if r.get("cuenta") not in ids_cuentas:
                    e.append(f"agente {n}: respaldo usa la cuenta {r.get('cuenta')!r}, que no está en cuentas")
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,60}", str(r.get("modelo") or "")):
                    e.append(f"agente {n}: respaldo necesita un modelo")
    return e


def _validar_equipo_v2(d):
    e = []
    dm = d.get("despiertos_max", _despiertos_por_defecto(d))
    if not (isinstance(dm, int) and not isinstance(dm, bool) and 1 <= dm <= 64):
        e.append("despiertos_max: un entero de 1 a 64")
    else:
        fijos = [a.get("nombre") for a in d.get("agentes") or [] if _siempre(a, d)]
        if len(fijos) > dm:
            e.append(f"hay {len(fijos)} agentes siempre despiertos y despiertos_max es {dm}")
    cu = d.get("cuentas")
    if cu is not None:
        if not isinstance(cu, list):
            e.append("cuentas: una lista")
        else:
            vistos = set()
            from ..motores import base as motores
            for c in cu:
                if not isinstance(c, dict) or set(c) - {"id", "tipo", "etiqueta", "motor", "precio_por_millon", "tope_mensual"}:
                    e.append("cuentas: cada una lleva solo id, tipo, etiqueta, motor y, si es una clave, precio_por_millon y "
                             "tope_mensual (nunca la credencial)")
                    continue
                for k in ("precio_por_millon", "tope_mensual"):  # fase 8b: el gasto estimado de una clave
                    x = c.get(k)
                    if x is not None and (isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 < x <= 100000):
                        e.append(f"cuenta {c.get('id')}: {k} es un número mayor que 0")
                if not re.fullmatch(RE_ID, str(c.get("id") or "")) or c["id"] in vistos:
                    e.append(f"cuentas: id no válido o repetido: {c.get('id')!r}")
                vistos.add(c.get("id"))
                tipos = tipos_cuenta()
                if c.get("tipo") not in tipos:
                    e.append(f"cuenta {c.get('id')}: tipo " + ", ".join(tipos))
                elif c.get("motor", tipos[c["tipo"]]) != tipos[c["tipo"]]:
                    e.append(f"cuenta {c.get('id')}: una cuenta {c['tipo']} es del motor {tipos[c['tipo']]}")
                if not isinstance(c.get("etiqueta", ""), str) or len(c.get("etiqueta", "")) > 60:
                    e.append(f"cuenta {c.get('id')}: etiqueta de hasta 60 caracteres")
    cpara = d.get("capacidades_para")
    if cpara is not None:  # Capacidades C2/C4: a quién le dio el dueño cada capacidad de la isla
        ok = isinstance(cpara, dict) and len(cpara) <= 1000 and all(
            isinstance(k, str) and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,60}", k) and
            (v == "todos" or (isinstance(v, list) and len(v) <= 500 and all(isinstance(x, str) and re.fullmatch(RE_ID, x) for x in v)))
            for k, v in (cpara.items() if isinstance(cpara, dict) else []))
        if not ok:
            e.append('capacidades_para: {"<id de la capacidad>": "todos" o una lista de agentes}')
    cp = d.get("cupo")
    if cp is not None:  # fase 8b: {"umbral": 50..100}, 90 por defecto
        u = cp.get("umbral", 90) if isinstance(cp, dict) else None
        if not isinstance(cp, dict) or set(cp) - {"umbral", "automatico"} or isinstance(u, bool) or not isinstance(u, (int, float)) \
                or not 50 <= u <= 100 or not isinstance(cp.get("automatico", True), bool):
            e.append("cupo: {\"umbral\": un número de 50 a 100 (90 por defecto), \"automatico\": true o false}")
    if d.get("mcp_modo", "directo") not in ("directo", "plan"):
        e.append("mcp_modo: directo o plan (fase 8, Code Mode)")
    if d.get("entrega", "sesion") not in ("sesion", "cola"):
        e.append("entrega: sesion (por defecto: decir entrega en la sesión viva) o cola (sin sesiones vivas: lo entrega el lanzador)")
    rutas = d.get("rutas")
    if rutas is not None:
        if not isinstance(rutas, dict) or set(rutas) - {"estudio", "trabajos"}:
            e.append("rutas: un objeto con estudio y trabajos (opcionales)")
        else:
            for k, v in rutas.items():
                if not isinstance(v, str) or os.path.isabs(v) or ".." in v.split("/") or not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", v):
                    e.append(f"rutas.{k}: una ruta relativa a la raíz, sin .. (7e: dentro de <raíz>)")
    return e


def _siempre(a, d):
    """Versión 1: todos siempre despiertos (como en el kit). Versión 2: por defecto solo el coordinador."""
    if d.get("esquema", 1) < 2:
        return a.get("siempre_despierto", True)
    return a.get("siempre_despierto", a.get("rol") == "coordinador" or a.get("nombre") == d.get("coordinador"))


def _despiertos_por_defecto(d):
    return DESPIERTOS_MAX if d.get("esquema", 1) >= 2 else max(len(d.get("agentes") or []), 1)


def _validar_cerebro(c):
    """1.2.0: errores de la sección opcional "cerebro"."""
    if c is None:
        return []
    if not isinstance(c, dict):
        return ["cerebro: un objeto"]
    e = []
    dom = c.get("dominios", [])
    if not (isinstance(dom, list) and all(isinstance(x, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", x) for x in dom)):
        e.append("cerebro.dominios: lista de tags en minúsculas, sin # (por ejemplo \"tecnologia\")")
    elif len(set(dom)) != len(dom):
        e.append("cerebro.dominios: hay repetidos")
    fu = c.get("fuentes", [])
    if not (isinstance(fu, list) and all(isinstance(x, str) and os.path.isabs(x) for x in fu)):
        e.append("cerebro.fuentes: lista de rutas absolutas")
    se = c.get("semantico", {})
    if not isinstance(se, dict):
        e.append("cerebro.semantico: un objeto {url, modelo}")
    elif se:
        url = se.get("url") or ""
        m = re.fullmatch(r"http://([^/:]+|\[::1\]):(\d{2,5})/?", url)
        if not m or m.group(1) not in LOCALES:
            e.append("cerebro.semantico.url: tiene que ser http://127.0.0.1:<puerto> (nada sale del equipo)")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,80}", se.get("modelo") or ""):
            e.append("cerebro.semantico.modelo: falta el nombre del modelo de embeddings")
    pm = c.get("pista_max", 4)
    if not (isinstance(pm, int) and 0 <= pm <= 8):
        e.append("cerebro.pista_max: un entero de 0 a 8 (0 apaga la búsqueda automática)")
    return e


def _canal(a):
    return a.get("canal", "ninguno" if a.get("rol") == "auditor" else "telegram")


def base_asistente(raiz):
    """Fase 9: lo mínimo para que el servicio atienda al asistente ANTES de que haya equipo (sin config.json). No es una
    configuración válida ni se escribe: el plan del asistente arma la de verdad."""
    zona = "UTC"
    try:
        destino = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in destino:
            zona = destino.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return {"esquema": ESQUEMA, "raiz": raiz, "empresa": {"nombre": "Mi empresa", "slug": "mi-empresa", "zona_horaria": zona},
            "dueno": {"nombre": "", "telegram_id": 0}, "coordinador": "coordinador", "agentes": [], "personas": []}


def hay_equipo(raiz):
    return os.path.exists(os.path.join(raiz, "config.json"))


class Cfg:
    def __init__(self, datos, raiz=None):
        self.d = datos
        emp = datos["empresa"]
        self.slug = emp["slug"]
        self.nombre = emp["nombre"]
        self.zona = emp["zona_horaria"]
        self.franja = emp.get("franja_quieta", ["02:00", "05:00"])
        if not (raiz or datos.get("raiz")) and datos.get("esquema", 1) >= 2:
            from . import aislamiento  # fase 3: raíz por usuario, fuera de la carpeta personal (PLAN 2.2)
            raiz = aislamiento.raiz_por_defecto(self.slug)
        r = raiz or datos.get("raiz") or f"~/ecosistema-{self.slug}"
        self.raiz = os.path.abspath(os.path.expanduser(r))
        self.mant = {**MANTENIMIENTO, **(datos.get("mantenimiento") or {})}
        self.perm = {**PERMISOS, **(datos.get("permisos") or {})}
        self.act = {**ACTUALIZACIONES, **(datos.get("actualizaciones") or {})}
        self.arranque = {**ARRANQUE, **(datos.get("arranque") or {})}
        self.cerebro = {**CEREBRO, **(datos.get("cerebro") or {})}
        self.dueno = datos["dueno"]
        self.coordinador = datos["coordinador"]
        self.agentes = []
        for a in datos["agentes"]:
            b = dict(a)
            b.setdefault("modelo", "opus")
            b.setdefault("llave_tipo", "suscripcion")
            b["canal"] = _canal(a)
            b.setdefault("cupo", "cuenta-principal")
            b.setdefault("permisos_extra", [])
            b.setdefault("limpieza_nocturna", True)
            b.setdefault("admin", False)        # 1.1.0: acceso a todo dentro del usuario
            b.setdefault("admin_web", True)     # 1.1.0: el admin usa la web salvo que la instalación la cierre
            b.setdefault("mcp_propios", False)  # 1.1.0: el agente suma sus MCP en su carpeta (.mcp.json) y los usa sin pedir
            # fase 3: versión 2 (una configuración versión 1 queda con estos valores)
            b.setdefault("motor", None)          # None: el motor por defecto (motores.base.por_defecto)
            b.setdefault("identidad", {})
            b["identidad"] = {**{k: "" for k in IDENTIDAD}, **b["identidad"]}
            b["identidad"]["nombre_visible"] = b["identidad"]["nombre_visible"] or b["nombre"].replace("-", " ").capitalize()
            b.setdefault("herramientas", [])
            # nivel: versión 1 = "libre" (lo mismo que hace el kit); versión 2 = "pide" (E4: un agente nuevo pide para cambiar)
            b.setdefault("nivel", "pide" if datos.get("esquema", 1) >= 2 else "libre")
            b.setdefault("canal_via", "oficial")
            b["siempre_despierto"] = bool(_siempre(a, datos))
            b.setdefault("respaldo", [])
            b.setdefault("reglas", [])
            b.setdefault("escritura", [])  # herramientas de datos con escritura encendida; por defecto, solo lectura
            b.setdefault("pausado", False)
            self.agentes.append(b)
        self.personas = datos.get("personas") or []
        self.datos = datos.get("datos") or []
        self.esquema = datos.get("esquema", 1)
        self.despiertos_max = datos.get("despiertos_max", _despiertos_por_defecto(datos))
        self.cuentas = datos.get("cuentas") or []
        self.rutas = datos.get("rutas") or {}

    # --- nombres ---
    def agente(self, n):
        for a in self.agentes:
            if a["nombre"] == n:
                return a
        raise ErrorUso(f"no existe el agente {n}")

    def nombres(self):
        return [a["nombre"] for a in self.agentes]

    @property
    def etiqueta_latido(self):
        return f"com.{self.slug}.eco.latido"

    @property
    def servidor_sesiones(self):
        return f"eco-{self.slug}"

    def sesion(self, n):
        return f"eco-{n}"

    def zoneinfo(self):
        from zoneinfo import ZoneInfo
        return ZoneInfo(self.zona)

    # --- rutas ---
    def r(self, *partes):
        return os.path.join(self.raiz, *partes)

    def carpeta_agente(self, n):
        return self.r("agentes", n)

    def motor(self, n):
        from ..motores import base
        return base.de(self, n)

    def memoria(self, n):
        from ..motores import base
        return base.modulo(self.agente(n).get("motor") or base.por_defecto()).memoria(self, n)

    def ruta_opcional(self, clave):
        """7e: rutas.estudio / rutas.trabajos, absolutas dentro de la raíz; None si no se configuraron."""
        v = self.rutas.get(clave)
        return os.path.normpath(self.r(v)) if v else None

    def llave_modelo(self, n):
        return self.r("credenciales", f"{n}.modelo")

    def canal_dir(self, n):
        """TELEGRAM_STATE_DIR del agente. Fase 5 (decisión de la principal, 27-nov): dentro de credenciales/ (700), con el .env
        del bot, el access.json y el estado del plugin; canales/ ya no guarda secretos."""
        return self.r("credenciales", "canales", n)

    def token_bot(self, n):
        return os.path.join(self.canal_dir(n), ".env")

    def token_avisos(self):
        return self.r("credenciales", "avisos.bot")

    def perfil(self, n):
        return self.r("perfiles", f"{n}.json")

    def personas_de(self, n):
        return [p for p in self.personas if p.get("agente") == n]

    def permitidos_bot(self, n):
        ids = [str(p["telegram_id"]) for p in self.personas_de(n) if p.get("telegram_id") is not None]
        if n == self.coordinador and self.dueno.get("telegram_id") and str(self.dueno["telegram_id"]) not in ids:
            ids.insert(0, str(self.dueno["telegram_id"]))
        return ids

    def otros_escriben(self):
        """True si, además del dueño, otras personas les escriben a agentes con llave de suscripción."""
        du = str(self.dueno.get("telegram_id"))
        for a in self.agentes:
            if a["llave_tipo"] == "suscripcion" and a["canal"] == "telegram":
                if any(i != du for i in self.permitidos_bot(a["nombre"])):
                    return True
        return False


def leer_archivo(ruta):
    try:
        with open(ruta) as f:
            return json.load(f)
    except FileNotFoundError:
        raise ErrorUso(f"no existe {ruta}")
    except json.JSONDecodeError as ex:
        raise ErrorUso(f"{ruta}: JSON inválido ({ex})")


def raiz_actual():
    """La raíz instalada: variable ECO_RAIZ, o la carpeta que contiene a kit/ si eco corre desde ahí."""
    r = os.environ.get("ECO_RAIZ")
    if r:
        return os.path.abspath(r)
    aqui = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))  # .../kit
    cand = os.path.dirname(aqui)
    if os.path.basename(aqui) == "kit" and os.path.exists(os.path.join(cand, "config.json")):
        return cand
    raise ErrorUso("no sé cuál es la raíz: define ECO_RAIZ o corre el eco de <raíz>/kit")


def cargar(raiz=None):
    """Carga la configuración instalada. Falla si no es válida."""
    raiz = raiz or raiz_actual()
    d = leer_archivo(os.path.join(raiz, "config.json"))
    errores = validar(d)
    if errores:
        raise ErrorUso("configuración inválida: " + "; ".join(errores))
    return Cfg(d, raiz)


def dir_kit():
    """Carpeta del paquete desde la que corre este código."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def version_kit(carpeta=None):
    with open(os.path.join(carpeta or dir_kit(), "VERSION")) as f:
        return f.read().strip()


def sin_avisos(cfg=None):
    """Lo que se suma a un entorno armado desde cero (turno de un motor, sesión, latido) para que no salga ningún aviso
    local en la pantalla: solo en pruebas, con ECO_PRUEBAS_SIN_AVISOS (la ponen base.py y el servicio de prueba) o con
    pruebas.sin_notificaciones en la configuración (la e2e). 9-dic-2026: las pruebas sacaban avisos en la Mac del dueño.
    NO mira ECO_SIN_NOTIFICACIONES: esa la tiene también la prueba diaria de una instalación real (actualizar.probar_instalado),
    que reabre sesiones; si viajara, esos agentes quedarían sin avisos locales (lo encontró app-pruebas)."""
    if os.environ.get("ECO_PRUEBAS_SIN_AVISOS") or (cfg is not None and ((getattr(cfg, "d", {}) or {}).get("pruebas") or {}).get("sin_notificaciones")):
        return {"ECO_SIN_NOTIFICACIONES": "1"}
    return {}
