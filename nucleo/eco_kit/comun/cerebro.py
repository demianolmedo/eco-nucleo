"""Cerebro organizado (1.2.0): estructura, revisión sin modelo y manifiesto de ingesta.

`eco cerebro revisar`     frontmatter, tag de dominio, enlaces rotos, huérfanas y textos con forma de credencial.
`eco cerebro pendientes`  lo nuevo o cambiado en las fuentes desde la última ingesta (solo lectura).
`eco cerebro duplicados`  informe de notas iguales o parecidas (solo informa; comun/duplicados.py).
`eco cerebro marcar`      el coordinador marca como procesado lo que ya pasó a notas (escribe registro/ingesta.json).

Ningún proceso de aquí usa el modelo ni escribe notas: las notas las escriben los agentes, con las skills
ingesta-cerebro y sintesis-cerebro.
"""
import datetime, json, os, re, sys, time
from . import config
from .credenciales_escaneo import clase_de
from .salida import ErrorUso, Negado, tabla

# Carpetas del cerebro (relativas a <raíz>/cerebro). personas/, decisiones/ y biblioteca/ vienen de 1.0.
ESTRUCTURA = ("0-entrada", "1-proyectos", "2-areas", "3-recursos", "4-archivo", "entidades", "mocs", "sistema")
# Lo que no se revisa como nota: lo generado por el kit, el estado y la bandeja.
NO_REVISAR_DIR = ("personas", "0-entrada", "sistema/kit")
NO_REVISAR_ARCH = ("estado_vigente.md",)
CAMPOS = ("title", "date", "type", "tags")
# Carpetas de versiones anteriores (1.0/1.1): sus notas pueden no tener frontmatter. Ahí los problemas de forma son avisos;
# un texto con forma de credencial sigue siendo error.
LEGADO = ("biblioteca", "decisiones")
EXT_FUENTES = (".md", ".txt", ".markdown")
DIAS_ENTRADA = 7
# Las plantillas del kit (la guía y la plantilla de nota) tienen enlaces de ejemplo y campos de muestra: no son notas.
# Se reconocen por su contenido, estén donde estén (en la app viven en sistema/kit/; NexOS las puede copiar a otro lado).
PLANTILLAS_CEREBRO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "plantillas", "cerebro")


def carpetas(cfg):
    """Carpetas del cerebro que crea el instalador (relativas a la raíz)."""
    res = [f"cerebro/{c}" for c in ESTRUCTURA] + ["cerebro/sistema/kit"]
    res += [f"cerebro/2-areas/{a['nombre']}" for a in cfg.agentes if a["rol"] == "area"]
    return res


def carpeta_area(cfg, agente):
    return cfg.r("cerebro", "2-areas", agente)


# --- frontmatter y enlaces ---------------------------------------------------------------------------------------
def frontmatter(texto):
    """Devuelve el frontmatter como dict simple ({} si no hay). Entiende `clave: valor`, `[a, b]` y listas con `- x`."""
    if not texto.startswith("---"):
        return {}
    fin = texto.find("\n---", 3)
    if fin < 0:
        return {}
    d, clave = {}, None
    for linea in texto[3:fin].splitlines():
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", linea)
        if m:
            clave, v = m.group(1), m.group(2).strip()
            if v.startswith("[") and v.endswith("]"):
                d[clave] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
            else:
                d[clave] = v.strip("'\"")
        elif clave and re.match(r"^\s+-\s+", linea):
            if not isinstance(d.get(clave), list):
                d[clave] = [] if d.get(clave) in ("", None) else [d[clave]]
            d[clave].append(re.sub(r"^\s+-\s+", "", linea).strip().strip("'\""))
    return d


def tags_de(fm):
    t = fm.get("tags")
    if isinstance(t, str):
        t = [x for x in re.split(r"[,\s]+", t) if x]
    return [x.lstrip("#").lower() for x in (t or [])]


ENLACE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


def _notas(cfg):
    """[(ruta absoluta, relativa a cerebro)] de todas las .md del cerebro."""
    base = cfg.r("cerebro")
    res = []
    for d, dirs, archs in os.walk(base):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        for a in sorted(archs):
            if a.endswith(".md"):
                ruta = os.path.join(d, a)
                res.append((ruta, os.path.relpath(ruta, base)))
    return res


_plantillas = None


def es_plantilla(texto):
    """True si el texto es una de las plantillas del kit (sin contar espacios ni saltos de línea)."""
    global _plantillas
    if _plantillas is None:
        _plantillas = set()
        try:
            for a in os.listdir(PLANTILLAS_CEREBRO):
                if a.endswith(".md"):
                    with open(os.path.join(PLANTILLAS_CEREBRO, a), errors="ignore") as f:
                        _plantillas.add(" ".join(f.read().split()))
        except OSError:
            pass
    return " ".join(texto.split()) in _plantillas


def _revisable(rel):
    if rel in NO_REVISAR_ARCH:
        return False
    return not any(rel == x or rel.startswith(x + "/") for x in NO_REVISAR_DIR)


def revisar(cfg, hoy=None):
    """Devuelve (errores, avisos): listas de (nota relativa a cerebro, problema)."""
    hoy = hoy or datetime.date.today()
    dominios = set(cfg.cerebro.get("dominios") or [])
    notas = _notas(cfg)
    nombres = {}
    for ruta, rel in notas:
        nombres.setdefault(os.path.splitext(os.path.basename(rel))[0].lower(), rel)
    errores, avisos, plantillas = [], [], set()
    entrantes = {rel: 0 for _, rel in notas}
    salientes = {}
    for ruta, rel in notas:
        legado = any(rel.startswith(x + "/") for x in LEGADO)
        forma = avisos if legado else errores
        try:
            with open(ruta, errors="ignore") as f:
                texto = f.read()
        except OSError as ex:
            errores.append((rel, f"no se puede leer ({ex.strerror})"))
            continue
        if es_plantilla(texto):
            plantillas.add(rel)
            continue
        for n, linea in enumerate(texto.splitlines(), 1):
            c = clase_de(linea)
            if c:
                errores.append((rel, f"línea {n}: texto con forma de credencial ({c})"))
        enl = [e.strip() for e in ENLACE.findall(texto)]
        salientes[rel] = len(enl)
        for e in enl:
            destino = nombres.get(os.path.splitext(os.path.basename(e))[0].lower())
            if destino:
                entrantes[destino] = entrantes.get(destino, 0) + 1
            elif _revisable(rel):
                forma.append((rel, f"enlace roto: [[{e}]]"))
        if rel.startswith("0-entrada/"):
            dias = (hoy - datetime.date.fromtimestamp(os.path.getmtime(ruta))).days
            if dias > DIAS_ENTRADA:
                avisos.append((rel, f"lleva {dias} días en la entrada sin clasificar"))
        if not _revisable(rel):
            continue
        fm = frontmatter(texto)
        if not fm:
            forma.append((rel, "sin frontmatter"))
            continue
        faltan = [c for c in CAMPOS if not fm.get(c) and not (c == "date" and fm.get("type") == "moc")]
        if faltan:
            forma.append((rel, "faltan campos: " + ", ".join(faltan)))
        if fm.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(fm["date"])):
            forma.append((rel, "date no es AAAA-MM-DD"))
        if dominios and fm.get("tags") and fm.get("type") != "moc" and not (set(tags_de(fm)) & dominios):
            forma.append((rel, "sin tag de dominio (" + ", ".join(sorted(dominios)) + ")"))
        if not fm.get("summary"):
            avisos.append((rel, "falta summary"))
    for ruta, rel in notas:
        if rel not in plantillas and _revisable(rel) and not rel.startswith("mocs/") and entrantes.get(rel, 0) == 0 and salientes.get(rel, 0) == 0:
            avisos.append((rel, "huérfana: ningún enlace entra ni sale"))
    return errores, avisos


# --- manifiesto de ingesta -----------------------------------------------------------------------------------------
def _manifiesto(cfg):
    return cfg.r("registro", "ingesta.json")


def _leer_manifiesto(cfg):
    try:
        with open(_manifiesto(cfg)) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def fuentes(cfg):
    """Carpetas de fuentes de la ingesta: las de cerebro.fuentes que existen."""
    return [f for f in cfg.cerebro.get("fuentes") or [] if os.path.isdir(f)]


def _archivos_fuente(cfg):
    for base in fuentes(cfg):
        for d, dirs, archs in os.walk(base):
            dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("node_modules", ".git"))
            for a in sorted(archs):
                if a.lower().endswith(EXT_FUENTES):
                    ruta = os.path.join(d, a)
                    if os.path.islink(ruta):
                        continue
                    try:
                        st = os.stat(ruta)
                    except OSError:
                        continue
                    yield ruta, f"{int(st.st_mtime)}:{st.st_size}"


def pendientes(cfg, tope=None):
    """[(ruta, 'nuevo'|'cambiado')] de lo que falta ingerir, y el total pendiente."""
    hechos = _leer_manifiesto(cfg).get("archivos", {})
    res = [(r, "nuevo" if r not in hechos else "cambiado") for r, firma in _archivos_fuente(cfg) if hechos.get(r) != firma]
    return (res[:tope] if tope else res), len(res)


def marcar(cfg, rutas):
    """Anota como procesadas las rutas dadas (deben estar en las fuentes). Devuelve cuántas marcó."""
    actuales = dict(_archivos_fuente(cfg))
    d = _leer_manifiesto(cfg)
    hechos = d.setdefault("archivos", {})
    n = 0
    for r in rutas:
        r = os.path.abspath(r)
        if r not in actuales:
            raise ErrorUso(f"no está en las fuentes del cerebro: {r}")
        hechos[r] = actuales[r]
        n += 1
    d["actualizado"] = time.strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(cfg.r("registro"), exist_ok=True)
    tmp = _manifiesto(cfg) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _manifiesto(cfg))
    return n


# --- textos que genera el instalador --------------------------------------------------------------------------------
def taxonomia(cfg):
    dom = cfg.cerebro.get("dominios") or []
    lineas = "\n".join(f"- `#{x}` → MOC: [[MOC - {x}]]" for x in dom) or "- (Esta instalación no fija dominios: no se exige tag de dominio.)"
    return ("---\ntitle: Taxonomía del cerebro\ntype: sistema\ntags: [sistema]\n"
            "summary: Lista cerrada de tags de dominio. La genera el kit desde config.json (cerebro.dominios).\n---\n\n"
            "# Taxonomía del cerebro\n\nToda nota lleva al menos UN tag de dominio de esta lista, más los tags libres que quiera.\n\n"
            f"## Dominios\n{lineas}\n\n## Tipos (campo type)\n`proyecto` · `area` · `recurso` · `persona` · `entidad` · `decision` · "
            "`moc` · `informe` · `archivo`\n\nPara cambiar la lista se cambia config.json, no este archivo.\n")


def moc_inicio(cfg):
    dom = cfg.cerebro.get("dominios") or []
    lineas = "\n".join(f"- [[MOC - {x}]]" for x in dom) or "- (sin dominios configurados)"
    return ("---\ntitle: MOC - Inicio\ntype: moc\ntags: [moc]\n"
            "summary: Punto de entrada al cerebro. Lo mantiene el coordinador.\n---\n\n# Inicio\n\n"
            f"## Por dominio\n{lineas}\n\n## Siempre a mano\n- Estado de hoy: `estado_vigente.md`\n- Decisiones: carpeta `decisiones/`\n"
            "- Cómo está armado el cerebro: `sistema/kit/LEEME.md`\n")


def moc_dominio(cfg, dom):
    return (f"---\ntitle: MOC - {dom}\ntype: moc\ntags: [moc, {dom}]\nsummary: Mapa de las notas del dominio {dom}. Lo mantiene el "
            "coordinador (síntesis semanal).\n---\n\n# " + dom + "\n\nVolver a [[MOC - Inicio]].\n\n## Notas\n(La síntesis semanal "
            "agrega aquí las notas con #" + dom + ".)\n")


def generados(cfg):
    """{ruta relativa a la raíz: (si_existe, contenido)} de lo que el instalador escribe en el cerebro."""
    res = {"cerebro/sistema/kit/taxonomia.md": ("reemplazar", taxonomia(cfg)),
           "cerebro/mocs/MOC - Inicio.md": ("conservar", moc_inicio(cfg))}
    for d in cfg.cerebro.get("dominios") or []:
        res[f"cerebro/mocs/MOC - {d}.md"] = ("conservar", moc_dominio(cfg, d))
    return res


# --- orden ---------------------------------------------------------------------------------------------------------
def main(argv):
    cfg = config.cargar()
    yo = os.environ.get("ECO_AGENTE")
    if argv[:1] == ["revisar"]:
        errores, avisos = revisar(cfg)
        if errores:
            print(tabla(errores, ("nota", "error")))
        if avisos:
            print(tabla(avisos, ("nota", "aviso")))
        print(f"cerebro: {len(_notas(cfg))} notas, {len(errores)} errores, {len(avisos)} avisos")
        return 1 if errores else 0
    if argv[:1] == ["duplicados"]:
        if yo and yo in cfg.nombres() and cfg.agente(yo)["rol"] not in ("coordinador", "auditor"):
            raise Negado("el informe de duplicados mira las memorias de todos: lo corre el coordinador o el auditor")
        from . import duplicados
        return duplicados.main(argv[1:])
    if argv[:1] == ["pendientes"]:
        tope = None
        if "--tope" in argv:
            i = argv.index("--tope")
            try:
                tope = int(argv[i + 1])
            except (IndexError, ValueError):
                raise ErrorUso("--tope necesita un número")
        if not fuentes(cfg):
            print("No hay fuentes configuradas (cerebro.fuentes) o no existen.")
            return 0
        lista, total = pendientes(cfg, tope)
        for r, que in lista:
            print(f"{que}\t{r}")
        print(f"pendientes: {total}" + (f" (se muestran {len(lista)})" if tope and total > len(lista) else ""))
        return 0
    if argv[:1] == ["marcar"] and len(argv) > 1:
        if yo and yo in cfg.nombres() and cfg.agente(yo)["rol"] != "coordinador":
            raise Negado("solo el coordinador marca la ingesta")
        print(f"marcados: {marcar(cfg, argv[1:])}")
        return 0
    print("uso: eco cerebro revisar | pendientes [--tope N] | marcar <ruta>...", file=sys.stderr)
    return 2
