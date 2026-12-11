"""Implementación de comun/sesiones.py con el anfitrión de sesiones propio (fase 4).

Habla con `eco-anfitrion` (anfitrion/, Rust) por un conducto local: una línea JSON por pedido y por respuesta
(anfitrion/PROTOCOLO.md). En Mac el conducto es un socket Unix en /tmp/agentesnexo-<uid>/ (carpeta 700 del usuario; la ruta
de un socket tiene un tope de 104 bytes) y el anfitrión solo atiende al mismo usuario. Si no responde, se lo levanta
(así el latido lo revive si murió). El entorno que se le pasa a una sesión nunca se registra.
"""
import hashlib, json, os, shutil, socket, stat, subprocess, sys, time

WINDOWS = sys.platform == "win32"

NOMBRE = "anfitrion"
PRIORIDAD = 2          # si el binario está, es la implementación por defecto
BINARIOS = ("eco-anfitrion",)
RESERVADAS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY")  # nunca viajan al anfitrión


def binario():
    cand = [os.environ.get("ECO_ANFITRION_BIN")]
    aqui = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))  # .../nucleo o <raíz>/kit
    exe = "eco-anfitrion.exe" if WINDOWS else "eco-anfitrion"
    cand += [os.path.join(aqui, "bin", exe),
             os.path.join(os.path.dirname(aqui), "anfitrion", "target", "release", exe),
             shutil.which("eco-anfitrion")]
    return next((c for c in cand if c and os.path.isfile(c) and os.access(c, os.X_OK)), None)


def disponible():
    return binario() is not None


def version():
    b = binario()
    if not b:
        return None
    try:
        return "eco-anfitrion " + subprocess.run([b, "--conducto", "-", "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def carpeta_conductos():
    return f"/tmp/agentesnexo-{os.getuid()}"


def conducto(cfg):
    h = hashlib.sha256(os.path.realpath(cfg.raiz).encode()).hexdigest()[:16]
    if WINDOWS:  # tubería con nombre; el anfitrión le pone un descriptor de seguridad solo del usuario
        u = "".join(c for c in (os.environ.get("USERNAME") or "usuario").lower() if c.isascii() and c.isalnum())[:32] or "usuario"
        return f"\\\\.\\pipe\\agentesnexo-{u}-{h}"
    return os.path.join(carpeta_conductos(), f"{h}.sock")


def _preparar_carpeta():
    if WINDOWS:
        return
    c = carpeta_conductos()
    os.makedirs(c, mode=0o700, exist_ok=True)
    st = os.lstat(c)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        raise RuntimeError(f"{c} no es una carpeta de este usuario: no la uso")
    if stat.S_IMODE(st.st_mode) != 0o700:
        os.chmod(c, 0o700)


def _levantar(cfg):
    b = binario()
    if not b:
        raise RuntimeError("no encuentro eco-anfitrion (ECO_ANFITRION_BIN o <kit>/bin/eco-anfitrion)")
    _preparar_carpeta()
    os.makedirs(cfg.r("registro"), exist_ok=True)
    log = open(cfg.r("registro", "anfitrion.log"), "a")
    env = {k: v for k, v in os.environ.items() if k not in RESERVADAS}
    extra = {"creationflags": 0x00000008 | 0x00000200} if WINDOWS else {"start_new_session": True}  # DETACHED | NEW_PROCESS_GROUP
    subprocess.Popen([b, "--conducto", conducto(cfg)], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                     cwd=cfg.raiz if os.path.isdir(cfg.raiz) else os.path.abspath(os.sep), env=env, close_fds=True, **extra)
    log.close()
    limite = time.time() + 10
    while time.time() < limite:
        try:
            return _conectar(cfg)
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("el anfitrión no respondió al arrancar")


class _Tuberia:
    """Cliente de la tubería con nombre de Windows, con la misma forma que un socket (sendall, recv, close)."""

    def __init__(self, ruta):
        self.f = open(ruta, "r+b", buffering=0)

    def sendall(self, datos):
        self.f.write(datos)

    def recv(self, n):
        return self.f.read(n)

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _conectar(cfg):
    if WINDOWS:
        return _Tuberia(conducto(cfg))
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(30)
    try:
        s.connect(conducto(cfg))
    except OSError:
        s.close()
        raise
    return s


def pedir(cfg, datos, levantar=True):
    """Un pedido y su respuesta. Si el anfitrión no está y `levantar`, lo levanta."""
    try:
        s = _conectar(cfg)
    except OSError:
        if not levantar:
            return {"ok": False, "error": "el anfitrión no está corriendo"}
        s = _levantar(cfg)
    with s:
        s.sendall(json.dumps(datos, ensure_ascii=False).encode() + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            parte = s.recv(1 << 16)
            if not parte:
                break
            buf += parte
    try:
        return json.loads(buf.decode())
    except ValueError:
        return {"ok": False, "error": "respuesta inválida del anfitrión"}


def nueva(cfg, sesion, orden, ancho=200, alto=50):
    env = {k: v for k, v in os.environ.items() if k not in RESERVADAS}
    cwd = cfg.raiz if os.path.isdir(cfg.raiz) else None
    r = pedir(cfg, {"pedido": "nueva", "nombre": sesion, "orden": list(orden), "entorno": env, "cwd": cwd, "ancho": ancho, "alto": alto})
    return bool(r.get("ok")), (r.get("error") or "")[:200]


def existe(cfg, sesion):
    # sin anfitrión no hay sesiones: preguntar no lo levanta (solo `nueva` lo levanta)
    return bool(pedir(cfg, {"pedido": "existe", "nombre": sesion}, levantar=False).get("existe"))


def lista(cfg):
    return pedir(cfg, {"pedido": "lista"}, levantar=False).get("sesiones") or []


def matar(cfg, sesion):
    return bool(pedir(cfg, {"pedido": "matar", "nombre": sesion}, levantar=False).get("existe"))


def pid(cfg, sesion):
    r = pedir(cfg, {"pedido": "pid", "nombre": sesion}, levantar=False)
    return r.get("pid") if r.get("ok") else None


def capturar(cfg, sesion, colores=False):
    r = pedir(cfg, {"pedido": "capturar", "nombre": sesion, "colores": bool(colores)}, levantar=False)
    return r.get("texto") or "" if r.get("ok") else ""


def pegar(cfg, sesion, texto):
    return bool(pedir(cfg, {"pedido": "pegar", "nombre": sesion, "texto": texto}, levantar=False).get("ok"))


def teclas(cfg, sesion, *nombres):
    return bool(pedir(cfg, {"pedido": "teclas", "nombre": sesion, "teclas": list(nombres)}, levantar=False).get("ok"))


def mirando(cfg, sesion):
    return 0  # el anfitrión no tiene clientes que miren la pantalla: nadie teclea a mano


def apagar(cfg):
    return bool(pedir(cfg, {"pedido": "apagar"}, levantar=False).get("ok"))


def salud(cfg):
    return pedir(cfg, {"pedido": "salud"}, levantar=False)


def como_ver(cfg):
    return f"anfitrión de sesiones propio (`eco sesion estado`; conducto {conducto(cfg)})"
