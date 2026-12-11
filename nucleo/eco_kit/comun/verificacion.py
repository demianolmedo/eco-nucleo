"""Verificación por retorno con la isla (NexOS, fase C3; decisión de seguridad del 10-dic-2026).

Ningún cambio se aprueba con la llave del dueño sola: quien la consiga (un agente, por ejemplo) no puede darse nada.

1. La app (o la isla) pide algo: el núcleo arma una SOLICITUD con su huella (sha256 del JSON canónico de lo que se va a
   hacer) y no cambia nada. Las pendientes se publican en `compartido/solicitudes.json` para que la isla muestre la tarjeta.
2. La persona dice que sí en la isla (con la clave de la ventana). El panel guarda en memoria la solicitud, la huella, el
   sí y la hora, y avisa al núcleo (POST /v1/solicitudes/{id}/aviso, con la llave). El aviso NO aprueba nada.
3. El núcleo se conecta al socket del panel (`$XDG_RUNTIME_DIR/nexos/aprobaciones.sock`) y pregunta "¿la isla aprobó X
   con la huella H?". Antes de creer la respuesta comprueba, con las credenciales que da el kernel, que del otro lado esté
   el proceso principal de nexos-panel.service (se lo pregunta a systemd) y que la unidad venga de la imagen (sin
   archivos de cambio en la carpeta de la persona).
4. Solo con ese sí ejecuta. El sí vale una vez y vence a los 2 minutos. Si la solicitud cambió (otra huella), no vale.

Pregunta:  {"version": 1, "pregunta": "aprobo", "solicitud", "huella", "nonce"}
Respuesta: {"version": 1, "solicitud", "huella", "nonce", "respuesta": "si"|"no"|"no_se", "cuando": ISO}

Se aplica en NexOS (a pedido o con isla). En la app de escritorio no: ahí sigue como estaba hasta su propia fase.
Este archivo no importa nada de eco_kit.mac (frontera de comun/).
"""
import datetime, hashlib, json, os, re, secrets, socket, stat, subprocess, threading, time
from .salida import anotar

VERSION = 1
VIGENCIA_SI_S = 120              # el sí de la isla vence a los 2 minutos
VENCE_SOLICITUD_S = 15 * 60      # una solicitud sin contestar vence a los 15 minutos
TOPE_PREGUNTA = 4096
UNIDAD = "nexos-panel.service"
ORIGENES_UNIDAD = ("/etc/systemd/user/", "/nix/store/", "/run/current-system/", "/etc/static/systemd/user/")
TIPOS = ("plan", "asignar", "aceptar", "instalar", "quitar", "prender", "apagar", "actualizar", "permiso", "deshacer", "vigia", "vigia_borrar",
         "aprobacion", "tarea",      # auditoría final, A4: dar un permiso a un agente y dejar una tarea corriendo
         "sesion",                  # iniciar sesión en un motor de una conexión del panel (login sin terminal)
         "cancelar")                # M4: cancelar un cambio trabado; sin ejecutor: con el sí, el panel para la unidad él mismo
SIN_EJECUTOR = ("cancelar",)
CON_DATOS = TIPOS   # auditoría final, A1: todas llevan "datos" (el panel escribe la tarjeta desde ahí y comprueba la huella)
ESTADOS = ("esperando", "aplicada", "rechazada", "descartada", "vencida", "fallo")
RE_ID = r"s-[0-9a-f]{12}"
_ejecutores = {}
ACTUAL = threading.local()       # la solicitud que se está ejecutando en este hilo (para quien escribe una orden)
_descartadores = {}
_al_no_ofrecer = {}              # tipo -> fn(cfg, datos, sid): lo que se recuerda con "No ofrecer más"
NO_OFRECER = "no ofrecer más"


def activa(cfg):
    """True en NexOS: a pedido o con algún archivo del panel. La app de escritorio sigue como estaba."""
    if os.environ.get("ECO_VERIFICAR_ISLA") == "1":
        return True
    from . import capacidades
    return capacidades.hay_isla(cfg)


def huella(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _iso(t=None):
    return datetime.datetime.fromtimestamp(t or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")


def _registro(cfg, texto):
    try:
        anotar(cfg.r("registro", "aprobaciones-verificacion.log"), texto[:600])
    except OSError:
        pass


# ---------------- las solicitudes ----------------
def _ruta_interna(cfg):
    return cfg.r("registro", "solicitudes.json")          # con los datos completos; solo el núcleo


def ruta_publica(cfg):
    return cfg.r("compartido", "solicitudes.json")        # lo que muestra la isla: sin datos internos


def _leer(cfg):
    try:
        with open(_ruta_interna(cfg)) as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("solicitudes"), dict):
            return d
    except (OSError, ValueError):
        pass
    return {"version": VERSION, "solicitudes": {}}


def _escribir_atomico(ruta, obj, modo):
    os.makedirs(os.path.dirname(ruta), mode=0o750, exist_ok=True)
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, modo)
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.chmod(ruta + ".tmp", modo)
    os.replace(ruta + ".tmp", ruta)


def _guardar(cfg, d, ahora=None):
    t = ahora or time.time()
    for s in d["solicitudes"].values():                    # las viejas sin contestar vencen
        if s["estado"] == "esperando" and t > s["vence_t"]:
            s.update(estado="vencida", resuelta=_iso(t))
    viejas = sorted(d["solicitudes"].values(), key=lambda s: s["creada_t"])[:-200]
    for s in viejas:
        d["solicitudes"].pop(s["id"], None)
    _escribir_atomico(_ruta_interna(cfg), d, 0o600)
    publicas = [{**{k: s[k] for k in ("id", "tipo", "titulo", "detalle", "huella", "pide", "creada", "vence")},
                 **({"datos": s["datos"]} if s["tipo"] in CON_DATOS else {})}
                for s in sorted(d["solicitudes"].values(), key=lambda s: s["creada_t"]) if s["estado"] == "esperando"]
    _escribir_atomico(ruta_publica(cfg), {"version": VERSION, "solicitudes": publicas}, 0o640)


def crear(cfg, tipo, datos, titulo, detalle, pide="dueño (app)", ahora=None):
    """Una solicitud nueva: no cambia nada. `datos` es exactamente lo que se va a hacer (entra en la huella)."""
    if tipo not in TIPOS:
        raise ValueError("tipo de solicitud desconocido")
    t = ahora or time.time()
    d = _leer(cfg)
    sid = "s-" + secrets.token_hex(6)
    h = huella({"tipo": tipo, "datos": datos})
    detalle = [str(x)[:200] for x in (detalle or [])][:20]
    d["solicitudes"][sid] = {"id": sid, "tipo": tipo, "datos": datos, "huella": h, "titulo": str(titulo)[:120], "detalle": detalle,
                             "pide": str(pide)[:80], "creada": _iso(t), "creada_t": t, "vence": _iso(t + VENCE_SOLICITUD_S),
                             "vence_t": t + VENCE_SOLICITUD_S, "estado": "esperando"}
    _guardar(cfg, d, t)
    _registro(cfg, f"SOLICITUD {sid} {tipo} huella {h[:16]} ({titulo[:60]})")
    return publica(d["solicitudes"][sid])


def publica(s):
    return {k: s.get(k) for k in ("id", "tipo", "titulo", "detalle", "huella", "pide", "creada", "vence", "estado", "motivo", "resuelta", "ejecucion")}


def obtener(cfg, sid, ahora=None):
    d = _leer(cfg)
    s = d["solicitudes"].get(sid)
    if s and s["estado"] == "esperando" and (ahora or time.time()) > s["vence_t"]:
        _guardar(cfg, d, ahora)
        s = _leer(cfg)["solicitudes"].get(sid)
    return s


def listar(cfg):
    d = _leer(cfg)
    return [publica(s) for s in sorted(d["solicitudes"].values(), key=lambda s: -s["creada_t"])]


def descartar(cfg, sid, ahora=None):
    """La persona la descarta (desde la app): no cambia nada; si era un plan, se borra la configuración propuesta."""
    d = _leer(cfg)
    s = d["solicitudes"].get(sid)
    if not s:
        raise KeyError(sid)
    if s["estado"] != "esperando":
        return publica(s)
    s.update(estado="descartada", resuelta=_iso(ahora))
    _guardar(cfg, d, ahora)
    if s["tipo"] in _descartadores:
        _descartadores[s["tipo"]](cfg, s["datos"])
    _registro(cfg, f"DESCARTADA {sid}")
    return publica(s)


# ---------------- el panel, del otro lado del socket ----------------
def ruta_socket():
    if os.environ.get("ECO_SOCKET_PANEL"):
        return os.environ["ECO_SOCKET_PANEL"]
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(base, "nexos", "aprobaciones.sock")


def pid_del_panel():
    """(pid, None) del proceso principal de nexos-panel.service según systemd, o (None, motivo). La unidad tiene que venir
    de la imagen: sin archivos de cambio (drop-ins) fuera de /etc o /nix/store, que podría escribir cualquier proceso de la
    persona."""
    try:
        r = subprocess.run(["systemctl", "--user", "show", UNIDAD, "-p", "MainPID", "-p", "FragmentPath", "-p", "DropInPaths"],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as ex:
        return None, f"no se pudo preguntar a systemd ({type(ex).__name__})"
    props = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
    try:
        pid = int(props.get("MainPID", "0"))
    except ValueError:
        pid = 0
    if pid <= 0:
        return None, "el panel no está corriendo"
    frag = props.get("FragmentPath", "")
    if not frag.startswith(ORIGENES_UNIDAD):
        return None, "la unidad del panel no viene de la imagen"
    for x in props.get("DropInPaths", "").split():
        if not x.startswith(ORIGENES_UNIDAD):
            return None, "la unidad del panel tiene cambios fuera de la imagen"
    return pid, None


def uid_esperado(cfg):
    """El uid del panel: el de la persona dueña (hoy el núcleo corre con el mismo usuario)."""
    from . import identidad
    try:
        n = (cfg.d.get("aislamiento") or {}).get("dueno")
        u = identidad.uid_de(n) if n else None
        if u is not None:
            return u
    except Exception:      # noqa: BLE001 — sin el dato, el del proceso
        pass
    return os.getuid()


def hablar(cfg, pregunta):
    """Manda una pregunta al panel por su socket, después de comprobar con el kernel que del otro lado está el proceso
    principal de nexos-panel.service. (respuesta dict, None) o (None, motivo). Nunca lanza. El contenido no se registra."""
    from . import identidad
    pid_ok, motivo = pid_del_panel()
    if pid_ok is None:
        return None, motivo
    try:
        cli = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        cli.settimeout(5)
        cli.connect(ruta_socket())
    except OSError as ex:
        return None, f"no se pudo hablar con el panel ({type(ex).__name__})"
    try:
        try:
            pid, uid, _ = identidad.credenciales(cli)
        except OSError:
            return None, "no se pudo saber quién está del otro lado"
        if pid != pid_ok or uid != uid_esperado(cfg):
            return None, f"del otro lado no está el panel (pid {pid}, uid {uid})"
        cli.sendall((json.dumps({"version": VERSION, **pregunta}) + "\n").encode())
        buf = b""
        while b"\n" not in buf and len(buf) < TOPE_PREGUNTA:
            parte = cli.recv(1024)
            if not parte:
                break
            buf += parte
        r = json.loads(buf.split(b"\n", 1)[0].decode())
    except (OSError, ValueError, UnicodeDecodeError) as ex:
        return None, f"respuesta del panel ilegible ({type(ex).__name__})"
    finally:
        cli.close()
    if not isinstance(r, dict) or r.get("version") != VERSION or r.get("nonce") != pregunta.get("nonce"):
        return None, "la respuesta no es para esta pregunta"
    return r, None


def preguntar(cfg, s, ahora=None):
    """(True, None) si el panel verdadero dice que la isla aprobó esta solicitud con esta huella, hace menos de 2 minutos;
    si no, (False, motivo). Nunca lanza."""
    nonce = secrets.token_hex(16)
    r, motivo = hablar(cfg, {"pregunta": "aprobo", "solicitud": s["id"], "huella": s["huella"], "nonce": nonce})
    if r is None:
        return False, motivo
    if not isinstance(r, dict) or r.get("version") != VERSION or r.get("nonce") != nonce or r.get("solicitud") != s["id"]:
        return False, "la respuesta no es para esta pregunta"
    if r.get("huella") != s["huella"]:
        return False, "la isla aprobó otra cosa (la huella no coincide)"
    if r.get("respuesta") == "no_ofrecer" and s["tipo"] in _al_no_ofrecer:     # "No ofrecer más": un no, y que no se proponga otra vez
        return False, "la isla no lo aprobó: " + NO_OFRECER
    if r.get("respuesta") != "si":
        return False, "la isla no lo aprobó" if r.get("respuesta") in ("no", "no_ofrecer") else "la isla no tiene un sí para esto"
    try:
        cuando = datetime.datetime.fromisoformat(str(r.get("cuando")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return False, "el sí no dice cuándo"
    t = ahora or time.time()
    if not (t - VIGENCIA_SI_S <= cuando <= t + 5):
        return False, "el sí venció (más de 2 minutos)"
    return True, None


def actualizar(cfg, sid, **campos):
    """Cambia campos de una solicitud (lo usa el seguimiento de las órdenes del panel)."""
    d = _leer(cfg)
    s = d["solicitudes"].get(sid)
    if not s:
        return None
    s.update(campos)
    _guardar(cfg, d)
    return s


def en_curso(cfg):
    return [s for s in _leer(cfg)["solicitudes"].values() if s["estado"] == "en_curso"]


def ejecutor(tipo):
    """Registra quién ejecuta cada tipo de solicitud con el sí verificado: fn(cfg, datos, ctx) -> dict (ctx: el servicio)."""
    def reg(fn):
        _ejecutores[tipo] = fn
        return fn
    return reg


def descartador(tipo):
    """Registra qué se limpia al descartar (por ejemplo, la configuración propuesta de un plan): fn(cfg, datos)."""
    def reg(fn):
        _descartadores[tipo] = fn
        return fn
    return reg


def al_no_ofrecer(tipo):
    """Registra qué se recuerda cuando la persona contesta "No ofrecer más" (solo los tipos registrados lo aceptan)."""
    def reg(fn):
        _al_no_ofrecer[tipo] = fn
        return fn
    return reg


def resolver(cfg, sid, ahora=None, ctx=None):
    """El panel avisó que hay respuesta: se verifica por el socket y, solo con el sí, se ejecuta. Una sola vez."""
    s = obtener(cfg, sid, ahora)
    if not s:
        raise KeyError(sid)
    if s["estado"] != "esperando":
        _registro(cfg, f"AVISO {sid} ya resuelta ({s['estado']}): no se ejecuta otra vez")
        return publica(s)
    ok, motivo = preguntar(cfg, s, ahora)
    d = _leer(cfg)
    s = d["solicitudes"][sid]
    if not ok:
        _registro(cfg, f"RECHAZADA {sid}: {motivo}")
        if motivo and ("no lo aprobó" in motivo):
            s.update(estado="rechazada", motivo=motivo, resuelta=_iso(ahora))
            _guardar(cfg, d, ahora)
            if motivo.endswith(NO_OFRECER) and s["tipo"] in _al_no_ofrecer:
                try:
                    _al_no_ofrecer[s["tipo"]](cfg, s["datos"], sid)
                except Exception as ex:        # noqa: BLE001 — queda rechazada igual
                    _registro(cfg, f"NO_OFRECER {sid}: {type(ex).__name__}")
        return {**publica(s), "motivo": motivo}
    s.update(estado="aplicando")       # marcada antes de ejecutar: un segundo aviso no la ejecuta dos veces
    _escribir_atomico(_ruta_interna(cfg), d, 0o600)
    try:
        ACTUAL.id, ACTUAL.huella = s["id"], s["huella"]
        if s["tipo"] in SIN_EJECUTOR:     # lo hace el panel con su propio sí (por ejemplo, cancelar un cambio trabado)
            res = {"lo_hace": "panel"}
        else:
            res = _ejecutores[s["tipo"]](cfg, s["datos"], ctx)
        if isinstance(res, dict) and res.get("_estado"):     # una orden para el panel: sigue "en_curso" hasta que él termine
            s.update(estado=res["_estado"], ordenada=_iso(ahora), ordenada_t=ahora or time.time())
        else:
            s.update(estado="aplicada", resuelta=_iso(ahora), resultado=res)
        _registro(cfg, f"APLICADA {sid} {s['tipo']} huella {s['huella'][:16]} (verificada con la isla)")
    except Exception as ex:        # noqa: BLE001 — la solicitud queda en fallo, con el motivo
        s.update(estado="fallo", resuelta=_iso(ahora), motivo=str(ex)[:300])
        _registro(cfg, f"FALLO {sid}: {str(ex)[:200]}")
    _guardar(cfg, d, ahora)
    return publica(s)
