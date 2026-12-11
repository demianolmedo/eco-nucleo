"""Quién llama al núcleo (NexOS, pedido 10, 9-dic-2026: un usuario del sistema por agente).

Dos modos, y cuál rige:
- **Un solo usuario** (el de siempre, por defecto): todos los agentes corren con el mismo usuario del sistema que el núcleo.
  El agente se reconoce por ECO_AGENTE, que puede cambiar cualquiera que ejecute código. Cada línea del registro escrita
  con ECO_AGENTE lleva la marca "[identidad no verificada]" (salida.anotar) y `eco probar` avisa del riesgo.
- **Un usuario por agente** (`"usuarios": {"modo": "por_agente", ...}`): la identidad la da el kernel. El núcleo atiende
  detrás de un socket (comun/nucleo.py) y a cada llamada le pregunta al kernel el uid del otro lado (SO_PEERCRED en Linux,
  getpeereid en la Mac). El uid se traduce a agente por el campo `usuario` de su ficha. ECO_AGENTE no decide nada.

Configuración del modo por agente:
    "usuarios": {"modo": "por_agente", "nucleo": "nexos-eco", "dueno": "ana", "grupo_cerebro": "nexos-cerebro"},
    "reserva_usuarios": ["nexos-ag-01", ..., "nexos-ag-12"]      (o el texto "nexos-ag-01..12")
y en cada ficha, `"usuario": "nexos-ag-03"`.
"""
import os, re, socket, struct, sys

MODOS = ("uno", "por_agente")
NO_VERIFICADA = "[identidad no verificada]"
RE_USUARIO = r"[a-z_][a-z0-9_-]{0,31}"
RE_RESERVA = re.compile(r"([a-z_][a-z0-9_-]*?)(\d+)\.\.(\d+)")

try:
    import pwd, grp
except ImportError:  # Windows: solo el modo de un solo usuario
    pwd = grp = None


def conf(d):
    """El bloque `usuarios` de una configuración (dict crudo o Cfg)."""
    d = getattr(d, "d", d) or {}
    u = d.get("usuarios")
    return u if isinstance(u, dict) else {}


def modo(cfg):
    return "por_agente" if conf(cfg).get("modo") == "por_agente" else "uno"


def por_agente(cfg):
    return modo(cfg) == "por_agente"


def verificada():
    """True si este proceso lo lanzó el núcleo después de comprobar con el kernel quién llamó."""
    return os.environ.get("ECO_IDENTIDAD") == "verificada"


def no_verificada():
    """True si este proceso habla en nombre de un agente solo porque lo dice ECO_AGENTE (modo de un solo usuario)."""
    return bool(os.environ.get("ECO_AGENTE")) and not verificada()


def dir_cola(cfg, para):
    """La cola de mensajes de un agente. En el modo por agente sale de registro/ (que los agentes no pueden ni leer) a
    <raíz>/cola/<agente>/, que solo ese agente lee (pedido 10, punto 5)."""
    return cfg.r("cola", para) if por_agente(cfg) else cfg.r("registro", "cola", para)


# --- reserva ---
def reserva(d):
    """La lista de usuarios de la reserva, en orden."""
    d = getattr(d, "d", d) or {}
    r = d.get("reserva_usuarios")
    if isinstance(r, str):
        m = RE_RESERVA.fullmatch(r.strip())
        if not m:
            return []
        pre, a, b = m.group(1), m.group(2), m.group(3)
        ancho = len(a)
        return [f"{pre}{i:0{ancho}d}" for i in range(int(a), int(b) + 1)]
    if isinstance(r, list):
        return [x for x in r if isinstance(x, str)]
    return []


def usados(d):
    d = getattr(d, "d", d) or {}
    return {a.get("usuario") for a in d.get("agentes") or [] if isinstance(a, dict) and a.get("usuario")}


def tomar_libre(d):
    """El primer usuario libre de la reserva. ValueError con el motivo si no hay reserva o se agotó."""
    lista = reserva(d)
    if not lista:
        raise ValueError("el modo de un usuario por agente necesita reserva_usuarios en la configuración")
    ocupados = usados(d)
    for u in lista:
        if u not in ocupados:
            return u
    raise ValueError(f"se agotó la reserva de usuarios ({len(lista)}): quita un agente o agrega usuarios a reserva_usuarios")


def asignar(d, ficha):
    """Al crear un agente: en el modo por agente le da un usuario libre; en los dos modos fija `codigo`
    (pedido 10, punto 9 y decisión del 9-dic: true, salvo que la instalación pida `agentes_nuevos_sin_codigo`, apagada
    por defecto)."""
    if "codigo" not in ficha and (getattr(d, "d", d) or {}).get("agentes_nuevos_sin_codigo", False):
        ficha["codigo"] = False  # sin el campo vale true, como siempre (1.2.2b)
    if por_agente(d) and not ficha.get("usuario"):
        ficha["usuario"] = tomar_libre(d)
    return ficha


def validar(d):
    """Errores del bloque `usuarios`, de la reserva y de los campos `usuario` y `codigo` de las fichas."""
    e = []
    u = d.get("usuarios")
    if u is not None:
        if not isinstance(u, dict) or set(u) - {"modo", "nucleo", "dueno", "grupo_cerebro"}:
            e.append("usuarios: es un objeto con modo, nucleo, dueno y grupo_cerebro")
        else:
            if u.get("modo", "uno") not in MODOS:
                e.append("usuarios.modo: uno o por_agente")
            for k in ("nucleo", "dueno", "grupo_cerebro"):
                if k in u and not (isinstance(u[k], str) and re.fullmatch(RE_USUARIO, u[k])):
                    e.append(f"usuarios.{k}: nombre de usuario o grupo del sistema no válido")
            if u.get("modo") == "por_agente":
                for k in ("nucleo", "dueno"):
                    if not u.get(k):
                        e.append(f"usuarios.{k}: falta (el modo por agente lo necesita)")
                if u.get("nucleo") and u.get("nucleo") == u.get("dueno"):
                    e.append("usuarios: el núcleo y el dueño tienen que ser usuarios distintos")
    r = d.get("reserva_usuarios")
    if r is not None:
        if isinstance(r, str) and not RE_RESERVA.fullmatch(r.strip()):
            e.append('reserva_usuarios: una lista de usuarios o un rango como "nexos-ag-01..12"')
        elif isinstance(r, list) and not all(isinstance(x, str) and re.fullmatch(RE_USUARIO, x) for x in r):
            e.append("reserva_usuarios: nombres de usuario del sistema")
        elif not isinstance(r, (str, list)):
            e.append("reserva_usuarios: una lista o un rango")
    if not isinstance(d.get("agentes_nuevos_sin_codigo", False), bool):
        e.append("agentes_nuevos_sin_codigo debe ser true o false")
    vistos = {}
    especiales = {(u or {}).get("nucleo")} if isinstance(u, dict) else set()   # el del dueño lo puede usar un agente (Nexo)
    for a in d.get("agentes") or []:
        if not isinstance(a, dict):
            continue
        n = a.get("nombre")
        if not isinstance(a.get("codigo", True), bool):
            e.append(f"agente {n}: codigo debe ser true o false")
        us = a.get("usuario")
        if us is None:  # en el modo por agente, `eco permisos aplicar` le da uno de la reserva; sin usuario, el socket lo rechaza
            continue
        if not (isinstance(us, str) and re.fullmatch(RE_USUARIO, us)):
            e.append(f"agente {n}: usuario del sistema no válido")
        elif us in especiales:
            e.append(f"agente {n}: no puede usar el usuario del núcleo")
        elif us in vistos:
            e.append(f"agente {n}: el usuario {us} ya es de {vistos[us]}")
        else:
            vistos[us] = n
    return e


# --- usuarios del sistema ---
def uid_de(nombre):
    if not nombre or pwd is None:
        return None
    try:
        return pwd.getpwnam(nombre).pw_uid
    except KeyError:
        return None


def nombre_de(uid):
    if pwd is None:
        return None
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return None


def gid_de(grupo):
    if not grupo or grp is None:
        return None
    try:
        return grp.getgrnam(grupo).gr_gid
    except KeyError:
        return None


def agente_del_dueno(cfg):
    """El agente que corre con el usuario del dueño (Nexo en NexOS: criterio 52), o None. Puede haber uno solo."""
    du = conf(cfg).get("dueno")
    return next((a["nombre"] for a in cfg.agentes if du and a.get("usuario") == du), None)


def quien_es(cfg, uid, como=None):
    """('dueno', None) para el lanzador (el dueño, root o el propio núcleo), ('agente', nombre) o (None, nombre del usuario).
    Desde el uid del dueño, `como` (el ECO_AGENTE del que llama) igual al agente del dueño corre como ese agente: es bajar
    de permisos (el lanzador puede más), así que no hace falta que lo verifique nadie más. Cualquier otro valor no cuenta."""
    c = conf(cfg)
    nombre = nombre_de(uid)
    if nombre and nombre == c.get("dueno") and como and como == agente_del_dueno(cfg):
        return "agente", como
    if uid == 0 or (nombre and nombre in (c.get("dueno"), c.get("nucleo"))):
        return "dueno", None
    for a in cfg.agentes:
        if nombre and a.get("usuario") == nombre:
            return "agente", a["nombre"]
    return None, nombre


# --- credenciales del otro lado del socket ---
def credenciales(sock):
    """(pid o None, uid, gid) del proceso al otro lado de un socket local. La da el kernel, no el que llama."""
    if sys.platform.startswith("linux"):
        so = getattr(socket, "SO_PEERCRED", 17)
        pid, uid, gid = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, so, struct.calcsize("3i")))
        return pid, uid, gid
    if sys.platform == "darwin" or "bsd" in sys.platform:
        # LOCAL_PEERCRED (1) en SOL_LOCAL (0): la struct xucred que usa getpeereid por dentro:
        # u_int cr_version; uid_t cr_uid; short cr_ngroups; gid_t cr_groups[16]  (el primer grupo es el efectivo)
        x = sock.getsockopt(0, 0x001, 4 + 4 + 4 + 16 * 4)
        if len(x) < 16 or struct.unpack_from("I", x, 0)[0] != 0:
            raise OSError("LOCAL_PEERCRED: respuesta desconocida")
        uid, gid = struct.unpack_from("I", x, 4)[0], struct.unpack_from("I", x, 12)[0]
        pid = None
        try:  # LOCAL_PEERPID (2): solo para el registro
            pid = struct.unpack("i", sock.getsockopt(0, 0x002, 4))[0]
        except OSError:
            pass
        return pid, uid, gid
    raise OSError("este sistema no da las credenciales del otro lado del socket")
