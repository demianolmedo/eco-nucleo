"""Propuestas de agente y de habilidad (fase 7, PLAN 2.7; E5 y E6).

- `eco agente proponer --ficha <archivo.json>`: el coordinador (y solo él) deja una ficha completa como "Propuesta de agente".
- `eco skill proponer --nombre <id> --archivo <SKILL.md> [--para <agente>]`: un agente deja el texto completo de una
  skill como "Propuesta de habilidad".
Las dos esperan al dueño en Aprobaciones (registro/permisos.json, con el mismo número P-n que los pedidos de permiso). Sin
aprobar, no existen. Aprobada la de agente, se arma el plan de crear (el mismo de POST /v1/agentes). Aprobada la de
habilidad, el NÚCLEO la escribe en la carpeta de skills del agente y la anota con su sha256; el agente no puede escribir ahí
(politica, E6). `verificar(cfg, agente)` pone en cuarentena toda skill que no esté aprobada ni en el catálogo (E5)."""
import hashlib, json, os, re, shutil, sys, time
from ..comun.salida import ErrorUso, Negado, anotar

NOMBRE_SKILL = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
MAX_TEXTO = 20000


def carpeta_skills(cfg, agente):
    from ..motores import base  # solo el adaptador nombra al motor (regla de la fase 3)
    return os.path.join(base.modulo(cfg.agente(agente).get("motor") or base.por_defecto()).dir_propio(cfg, agente), "skills")


def _registro(cfg):
    ruta = cfg.r("registro", "skills-aprobadas.json")
    try:
        with open(ruta) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar_registro(cfg, d):
    ruta = cfg.r("registro", "skills-aprobadas.json")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + ".tmp", "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(ruta + ".tmp", ruta)


def _sha(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def _nuevo_pedido(cfg, campos):
    from . import permisos
    with permisos.Estado(cfg) as e:
        e.d["n"] += 1
        pid = f"P-{e.d['n']}"
        e.d["pedidos"][pid] = {"estado": "abierto", "creado": time.time(), "enviado_a": None, "clase": "dueno",
                               "herramienta": "propuesta", "entrada": {}, "huella": _sha(json.dumps(campos, sort_keys=True))[:16], **campos}
    anotar(cfg.r("registro", "avisos.log"), f"PROPUESTA {pid} ({campos['tipo']}) de {campos['agente']}: {campos['accion'][:200]}")
    return pid


def proponer_agente(cfg, de, ficha):
    """Solo el coordinador propone agentes. La ficha se valida con el mismo esquema que POST /v1/agentes."""
    if de != cfg.coordinador:
        raise Negado("solo el coordinador puede proponer agentes")
    from ..servicio import rutas, validar as v
    try:
        f = v.validar(rutas.CREAR, ficha, ("nombre", "rol"))
    except Exception as ex:  # el detalle es para el que propuso; no se guarda nada
        raise ErrorUso(f"ficha inválida: {ex}")
    if f["nombre"] in cfg.nombres():
        raise ErrorUso(f"ya existe un agente llamado {f['nombre']}")
    visible = (f.get("identidad") or {}).get("nombre_visible") or f["nombre"]
    return _nuevo_pedido(cfg, {"tipo": "propuesta-agente", "agente": de, "ficha": f,
                               "accion": f"eco agente proponer: {f['nombre']}", "entrada": {"description": f"{de} propone un agente nuevo: {visible}"}})


def proponer_skill(cfg, de, nombre, texto, para=None):
    para = para or de
    if para not in cfg.nombres():
        raise ErrorUso("agente desconocido")
    if de != para and de != cfg.coordinador:
        raise Negado("un agente propone habilidades para sí mismo; para otro, lo propone el coordinador")
    if not NOMBRE_SKILL.match(nombre or ""):
        raise ErrorUso("nombre de skill: minúsculas, números y guiones (hasta 40)")
    if not texto.strip() or len(texto) > MAX_TEXTO:
        raise ErrorUso(f"el texto de la skill tiene que tener entre 1 y {MAX_TEXTO} caracteres")
    return _nuevo_pedido(cfg, {"tipo": "propuesta-habilidad", "agente": para, "propuso": de, "habilidad": {"nombre": nombre, "texto": texto},
                               "accion": f"eco skill proponer: {nombre}", "entrada": {"description": f"{para} quiere aprender: {nombre}"}})


def _marcar(cfg, pid, estado, por):
    from . import permisos
    with permisos.Estado(cfg) as e:
        p = e.d["pedidos"].get(pid)
        if not p or p.get("estado") != "abierto":
            raise ErrorUso(f"el pedido {pid} ya está {p.get('estado') if p else 'inexistente'}")
        p.update(estado=estado, resuelto=time.time(), resuelto_por="dueno_app" if por == "app" else por, _por=por)
        return dict(p)


def rechazar(cfg, pid, por="app"):
    return _marcar(cfg, pid, "rechazado", por)


def instalar_skill(cfg, agente, nombre, texto, pid=None):
    """Lo hace el núcleo (no el agente): escribe SKILL.md y anota su sha256. Una actualización nunca pisa una skill del usuario."""
    d = os.path.join(carpeta_skills(cfg, agente), nombre)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "SKILL.md"), "w") as f:
        f.write(texto)
    reg = _registro(cfg)
    reg.setdefault(agente, {})[nombre] = {"sha256": _sha(texto), "pedido": pid, "fecha": time.strftime("%Y-%m-%d %H:%M"), "origen": "usuario"}
    _guardar_registro(cfg, reg)
    return d


def aprobar(srv, cfg, pid, ficha=None):
    """Desde la API (dueño con su llave). Agente: arma el plan de crear (responde 202 {propuesta, plan}). Habilidad: la instala."""
    from . import permisos
    with permisos.Estado(cfg) as e:
        p = dict(e.d["pedidos"].get(pid) or {})
    if p.get("tipo") == "propuesta-agente":
        f = ficha or p["ficha"]
        _marcar(cfg, pid, "aprobado una vez", "app")
        srv.bus.publicar("aprobacion.resuelta", {"id": pid, "estado": "aprobada"})
        from ..servicio import rutas
        rutas._propuesta_y_plan(srv, "crear", None, f)  # lanza Respuesta(202, {propuesta, plan})
    if p.get("tipo") == "propuesta-habilidad":
        h = p["habilidad"]
        instalar_skill(cfg, p["agente"], h["nombre"], h["texto"], pid)
        _marcar(cfg, pid, "aprobado una vez", "app")
        srv.bus.publicar("aprobacion.resuelta", {"id": pid, "estado": "aprobada"})
        return {"id": pid, "estado": "aprobada", "ya_resuelta": False, "por": "app"}
    raise ErrorUso("no es una propuesta")


def catalogo_skills():
    """Skills de fábrica que viajan con cada versión (plantillas/skills), con su sha256."""
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "plantillas", "skills")
    res = {}
    if os.path.isdir(base):
        for n in os.listdir(base):
            p = os.path.join(base, n, "SKILL.md")
            if os.path.isfile(p):
                res[n] = _sha(open(p, errors="ignore").read())
    return res


def verificar(cfg, agente):
    """E5: toda skill de la carpeta del agente que no esté aprobada (con su mismo sha256) ni en el catálogo se pasa a
    registro/skills-cuarentena/<agente>/ y no se carga. Devuelve los nombres que quedaron en cuarentena."""
    base = carpeta_skills(cfg, agente)
    if not os.path.isdir(base):
        return []
    aprobadas, cat = _registro(cfg).get(agente, {}), catalogo_skills()
    fuera = []
    for n in sorted(os.listdir(base)):
        p = os.path.join(base, n, "SKILL.md")
        texto = open(p, errors="ignore").read() if os.path.isfile(p) else ""
        sha = _sha(texto)
        if (n in aprobadas and aprobadas[n]["sha256"] == sha) or cat.get(n) == sha:
            continue
        dest = cfg.r("registro", "skills-cuarentena", agente, f"{n}-{time.strftime('%Y%m%d%H%M%S')}")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(os.path.join(base, n), dest)
        anotar(cfg.r("registro", "avisos.log"), f"SKILL EN CUARENTENA de {agente}: {n} (no aprobada o cambiada)")
        fuera.append(n)
    return fuera


def main(argv, sub=None):
    """`eco agente proponer --ficha x.json` y `eco skill proponer --nombre y --archivo SKILL.md` (los dos subcomandos llegan acá;
    se distinguen por --ficha)."""
    from ..comun import config
    sub = sub or ("agente" if "--ficha" in argv else "skill")
    cfg = config.cargar()
    de = os.environ.get("ECO_AGENTE") or ""
    a = list(argv)

    def op(nombre):
        if nombre in a:
            i = a.index(nombre)
            if i + 1 < len(a):
                return a[i + 1]
        return None
    if sub == "agente" and a[:1] == ["proponer"]:
        ruta = op("--ficha")
        if not ruta:
            raise ErrorUso("uso: eco agente proponer --ficha <archivo.json>")
        with open(ruta) as f:
            pid = proponer_agente(cfg, de, json.load(f))
    elif sub == "skill" and a[:1] == ["proponer"]:
        nombre, ruta = op("--nombre"), op("--archivo")
        if not nombre or not ruta:
            raise ErrorUso("uso: eco skill proponer --nombre <id> --archivo <SKILL.md> [--para <agente>]")
        pid = proponer_skill(cfg, de, nombre, open(ruta, errors="ignore").read(), op("--para"))
    elif sub == "skill" and a[:1] == ["verificar"]:
        for n in cfg.nombres():
            print(n, ":", ", ".join(verificar(cfg, n)) or "sin cambios")
        return 0
    else:
        raise ErrorUso(f"uso: eco {sub} proponer ...")
    print(f"{pid}: la propuesta quedó esperando al dueño en Aprobaciones. No existe hasta que la apruebe.")
    return 0

