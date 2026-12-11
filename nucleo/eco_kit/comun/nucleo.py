"""El núcleo detrás de un socket (NexOS, pedido 10, puntos 1 a 4): solo en el modo de un usuario por agente.

    eco nucleo --socket <ruta> [--inactivo-min 10]     (o el descriptor que pasa systemd en LISTEN_FDS)
    eco nucleo --launchd [--inactivo-min 10]           (Mac: el socket lo abre launchd y lo pasa por la entrada estándar)

Corre con el usuario del núcleo, dueño de la raíz. Cada conexión es una orden `eco ...` de otro usuario del sistema:
1. El kernel dice quién está del otro lado (SO_PEERCRED o getpeereid, comun/identidad.py). Nadie más.
2. El uid se traduce a un agente por el campo `usuario` de su ficha; el del dueño (y root) es el lanzador. Un uid
   desconocido se rechaza y queda en registro/nucleo.log.
3. Un agente solo puede pedir las órdenes de su rol (las de politica.ECO_*) más las de los hooks y el MCP. Lo demás
   (por ejemplo `eco origen marcar` o `eco turno empezar --dueno`, la marca del pedido del dueño) se rechaza y queda anotado.
4. La orden corre como el núcleo, en un proceso aparte con ECO_AGENTE = el agente verificado (o sin ECO_AGENTE para el
   lanzador) y ECO_IDENTIDAD=verificada. Lo que diga el entorno del que llama no cuenta: solo pasan unas variables inofensivas.

El protocolo son tramas: 1 byte de tipo, 4 de largo (big endian) y los datos.
  del cliente: h (cabecera JSON: argv, cwd, entorno, como), i (entrada), e (fin de la entrada)
`como` es el ECO_AGENTE del que llama: solo cuenta desde el uid del dueño y para el agente del dueño (identidad.quien_es).
  del núcleo:  o (salida), r (errores), x (código de salida, texto)
Se apaga solo tras `--inactivo-min` minutos sin conexiones (systemd o launchd lo vuelven a abrir con la próxima).
"""
import json, os, socket, struct, subprocess, sys, threading, time
from . import config, identidad
from .salida import anotar

TIPOS_CLIENTE, TIPOS_NUCLEO = b"hie", b"orx"
CABECERA_MAX, TRAMA_MAX = 256 * 1024, 1024 * 1024
ENTORNO_PERMITIDO = ("LANG", "LC_ALL", "LC_CTYPE", "TZ", "TERM", "COLUMNS", "NO_COLOR", "ECO_MOTOR_HOOK", "ECO_CUENTA", "ECO_LINEA_MUDA")
# Lo que corre el motor de cada agente sin que el agente lo elija: los hooks y el servidor MCP.
HOOKS = {("buscar",), ("cupo", "linea"), ("handoff", "inyectar"), ("permiso", "evaluar"), ("mcp",)}


# --- tramas ---
def enviar(sock, tipo, datos, candado=None):
    if isinstance(datos, str):
        datos = datos.encode()
    trama = tipo + struct.pack(">I", len(datos)) + datos
    if candado:
        with candado:
            sock.sendall(trama)
    else:
        sock.sendall(trama)


def _exacto(sock, n):
    b = b""
    while len(b) < n:
        x = sock.recv(n - len(b))
        if not x:
            return None
        b += x
    return b


def recibir(sock, tipos, maximo=TRAMA_MAX):
    cab = _exacto(sock, 5)
    if cab is None:
        return None, None
    tipo, largo = cab[:1], struct.unpack(">I", cab[1:])[0]
    if tipo not in tipos or largo > maximo:
        raise ValueError("trama inválida")
    datos = _exacto(sock, largo) if largo else b""
    if datos is None:
        return None, None
    return tipo, datos


# --- qué puede pedir cada uno ---
def subcomando(argv):
    return tuple(x for x in argv[:3] if not x.startswith("-"))[:2]


def permitida(cfg, agente, argv):
    """True si el agente puede pedirle esa orden al núcleo."""
    from . import politica, herramientas
    sub = subcomando(argv)
    if not sub:
        return False
    a = cfg.agente(agente)
    rol = {"coordinador": politica.ECO_COORD, "auditor": politica.ECO_AUDITOR}.get(a.get("rol"), politica.ECO_TODOS)
    if any(sub[:len(h)] == h for h in HOOKS):
        return True
    return any(sub[:len(p)] == p for p in rol) and herramientas.permite_eco(a, sub)


def _resumen(argv):
    return " ".join(subcomando(argv)) or "(nada)"


# --- el servidor ---
class Nucleo:
    def __init__(self, raiz, inactivo_s=600, ruta=None):
        self.raiz, self.inactivo_s, self.ruta = raiz, inactivo_s, ruta or ruta_socket(raiz)
        self.activas, self.ultima, self.c = 0, time.time(), threading.Lock()
        self.kit = os.path.join(config.dir_kit(), "eco.py")

    def log(self, linea):
        try:
            anotar(os.path.join(self.raiz, "registro", "nucleo.log"), linea)
        except OSError:
            pass

    def _entorno(self, rol, agente, pedido):
        env = {k: v for k, v in os.environ.items() if k not in ("ECO_AGENTE", "ECO_IDENTIDAD", "LISTEN_FDS", "LISTEN_PID", "LISTEN_FDNAMES")}
        for k, v in (pedido or {}).items():
            if k in ENTORNO_PERMITIDO and isinstance(v, str) and len(v) <= 200:
                env[k] = v
        env.update({"ECO_RAIZ": self.raiz, "ECO_IDENTIDAD": "verificada", "ECO_DESDE_NUCLEO": "1", "ECO_SOCKET": self.ruta})
        if rol == "agente":
            env["ECO_AGENTE"] = agente
        return env

    def atender(self, conn):
        candado = threading.Lock()

        def terminar(codigo, error=None):
            try:
                if error:
                    enviar(conn, b"r", error.rstrip("\n") + "\n", candado)
                enviar(conn, b"x", str(codigo), candado)
            except OSError:
                pass

        try:
            pid, uid, _gid = identidad.credenciales(conn)
        except OSError as ex:
            self.log(f"RECHAZADO sin credenciales del kernel ({ex})")
            return terminar(3, "NEGADO: no se pudo saber quién llama")
        try:
            cfg = config.cargar(self.raiz)
        except Exception as ex:
            self.log(f"ERROR configuración: {type(ex).__name__}")
            return terminar(2, "eco: la configuración del núcleo no es válida")
        try:
            conn.settimeout(30)   # quien conecta y no manda nada no deja al núcleo despierto para siempre
            tipo, datos = recibir(conn, b"h", CABECERA_MAX)
            cab = json.loads(datos.decode()) if tipo == b"h" else None
            conn.settimeout(None)
        except (ValueError, OSError):
            cab = None
        como = (cab or {}).get("como") if isinstance((cab or {}).get("como"), str) else None
        rol, nombre = identidad.quien_es(cfg, uid, como)
        if rol is None:
            self.log(f"RECHAZADO uid={uid} usuario={nombre or '?'} pid={pid}: no es un agente del equipo ni el dueño")
            return terminar(3, "NEGADO: este usuario del sistema no es un agente del equipo")
        argv = (cab or {}).get("argv")
        if not (isinstance(argv, list) and 0 < len(argv) <= 64 and all(isinstance(x, str) and len(x) <= 65536 for x in argv)):
            return terminar(2, "eco: pedido inválido")
        quien = (f"agente={nombre}" + (" (usuario del dueño)" if nombre == identidad.agente_del_dueno(cfg) else "")) if rol == "agente" else "lanzador"
        if rol == "agente" and not permitida(cfg, nombre, argv):
            self.log(f"RECHAZADO {quien} uid={uid}: eco {_resumen(argv)} no está entre sus órdenes")
            return terminar(3, f"NEGADO: eco {_resumen(argv)} no es una orden que un agente pueda pedir")
        cwd = cab.get("cwd") if isinstance(cab.get("cwd"), str) else None
        if not (cwd and os.path.isabs(cwd) and os.path.isdir(cwd) and os.access(cwd, os.X_OK)):
            cwd = self.raiz
        try:
            p = subprocess.Popen([sys.executable, self.kit] + argv, cwd=cwd, env=self._entorno(rol, nombre, cab.get("entorno")),
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as ex:
            self.log(f"ERROR {quien}: no arrancó eco {_resumen(argv)} ({ex})")
            return terminar(2, "eco: el núcleo no pudo correr la orden")

        def entrada():
            try:
                while True:
                    t, d = recibir(conn, b"ie")
                    if t is None or t == b"e":
                        break
                    p.stdin.write(d)
                    p.stdin.flush()
            except (OSError, ValueError):
                pass
            try:
                p.stdin.close()
            except OSError:
                pass

        def bombear(origen, tipo):
            try:
                while True:
                    d = os.read(origen.fileno(), 65536)
                    if not d:
                        break
                    enviar(conn, tipo, d, candado)
            except OSError:
                pass

        hilos = [threading.Thread(target=bombear, args=(p.stdout, b"o"), daemon=True),
                 threading.Thread(target=bombear, args=(p.stderr, b"r"), daemon=True)]
        threading.Thread(target=entrada, daemon=True).start()
        for h in hilos:
            h.start()
        codigo = p.wait()
        for h in hilos:
            h.join(5)
        self.log(f"ORDEN {quien} uid={uid}: eco {_resumen(argv)} -> {codigo}")
        terminar(codigo)

    def _conexion(self, conn):
        try:
            self.atender(conn)
        finally:
            try:
                conn.close()
            except OSError:
                pass
            with self.c:
                self.activas -= 1
                self.ultima = time.time()

    def correr(self, srv):
        os.umask(0o027)  # lo que escribe el núcleo no lo lee cualquiera (permisos de la raíz: nucleo/docs/usuarios-por-agente.md)
        srv.settimeout(5)
        self.log(f"ARRANCA pid={os.getpid()} uid={os.getuid()}")
        while True:
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                with self.c:
                    if self.activas == 0 and time.time() - self.ultima >= self.inactivo_s:
                        self.log("SE APAGA por inactividad")
                        return 0
                continue
            conn.settimeout(None)
            with self.c:
                self.activas += 1
                self.ultima = time.time()
            threading.Thread(target=self._conexion, args=(conn,), daemon=True).start()


def _socket_systemd():
    """El descriptor que pasa systemd (LISTEN_FDS, el primero es el 3) o None."""
    if os.environ.get("LISTEN_PID") != str(os.getpid()) or int(os.environ.get("LISTEN_FDS") or 0) < 1:
        return None
    for k in ("LISTEN_PID", "LISTEN_FDS", "LISTEN_FDNAMES"):
        os.environ.pop(k, None)
    return socket.socket(fileno=3)


def _socket_launchd():
    """Mac: launchd abre el socket (clave Sockets del plist) y, con inetdCompatibility Wait=true, se lo pasa al núcleo como
    entrada estándar ya escuchando; el núcleo acepta las conexiones y se va cuando no hay uso. Sin ctypes ni nada de afuera."""
    s = socket.socket(fileno=os.dup(0))
    if s.family != socket.AF_UNIX:
        raise OSError("la entrada estándar no es el socket de launchd")
    return s


def _socket_propio(ruta):
    if os.path.exists(ruta):
        prueba = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            prueba.connect(ruta)
            prueba.close()
            raise OSError(f"ya hay un núcleo atendiendo en {ruta}")
        except (ConnectionRefusedError, FileNotFoundError):
            os.remove(ruta)
        finally:
            prueba.close()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(ruta)
    os.chmod(ruta, 0o666)  # cualquiera conecta; quién es lo dice el kernel y un desconocido se rechaza
    s.listen(64)
    return s


def unidades(cfg, sistema):
    """{nombre de archivo: contenido} para arrancar el núcleo y el mantenimiento con el usuario del núcleo (puntos 1 y 7).
    systemd: un .socket (el sistema abre el socket; el núcleo arranca con la primera conexión y se apaga solo) y el latido con
    User=<núcleo>. launchd: dos LaunchDaemons con UserName (van en /Library/LaunchDaemons, con root). NexOS los declara en Nix."""
    c = identidad.conf(cfg)
    nu, gc = c.get("nucleo"), c.get("grupo_cerebro") or "nexos-cerebro"
    eco, sock, casa = cfg.r("kit", "eco"), ruta_socket(cfg.raiz), cfg.r("servicio", "casa-nucleo")
    nombre = f"eco-nucleo-{cfg.slug}"
    if sistema == "systemd":
        comun = [f"User={nu}", f"Environment=ECO_RAIZ={cfg.raiz}", f"Environment=HOME={casa}", "UMask=0027", "NoNewPrivileges=yes",
                 "ProtectHome=read-only", "PrivateTmp=yes"]
        return {
            nombre + ".socket": "\n".join(["[Unit]", f"Description=AgentesNexo: socket del núcleo ({cfg.slug})", "", "[Socket]",
                                            f"ListenStream={sock}", f"SocketUser={nu}", f"SocketGroup={gc}", "SocketMode=0660",
                                            "", "[Install]", "WantedBy=sockets.target", ""]),
            nombre + ".service": "\n".join(["[Unit]", f"Description=AgentesNexo: núcleo ({cfg.slug})", f"Requires={nombre}.socket", "",
                                             "[Service]", f"ExecStart={eco} nucleo --socket {sock} --inactivo-min 10"] + comun + [""]),
            f"eco-latido-{cfg.slug}.service": "\n".join(["[Unit]", f"Description=AgentesNexo: latido ({cfg.slug})", "", "[Service]",
                                                          "Type=oneshot", f"ExecStart={eco} latido", f"WorkingDirectory={cfg.raiz}", "Nice=10"]
                                                         + comun + [""]),
            f"eco-latido-{cfg.slug}.timer": "\n".join(["[Unit]", f"Description=AgentesNexo: latido cada minuto ({cfg.slug})", "",
                                                        "[Timer]", "OnBootSec=1min", "OnUnitActiveSec=1min", "AccuracySec=10s", "",
                                                        "[Install]", "WantedBy=timers.target", ""]),
        }
    if sistema == "launchd":
        uid, gid = identidad.uid_de(nu), identidad.gid_de(gc)
        sockd = {"SockPathName": sock, "SockPathMode": 0o660}
        if uid is not None and gid is not None:
            sockd.update(SockPathOwner=uid, SockPathGroup=gid)
        env = {"ECO_RAIZ": cfg.raiz, "HOME": casa}
        n = {"Label": f"com.{cfg.slug}.eco.nucleo", "UserName": nu, "ProgramArguments": [eco, "nucleo", "--launchd", "--inactivo-min", "10"],
             "Sockets": {"Nucleo": sockd}, "inetdCompatibility": {"Wait": True}, "EnvironmentVariables": env, "Umask": 0o027}
        l = {"Label": f"com.{cfg.slug}.eco.latido-nucleo", "UserName": nu, "ProgramArguments": [eco, "latido"], "StartInterval": 60,
             "WorkingDirectory": cfg.raiz, "EnvironmentVariables": env, "Umask": 0o027, "Nice": 10}
        return {f"com.{cfg.slug}.eco.nucleo.plist": _plist(n), f"com.{cfg.slug}.eco.latido-nucleo.plist": _plist(l)}
    raise ValueError("sistema: systemd o launchd")


def _plist(d):
    """Un plist XML de launchd (dicts, listas, textos, enteros y verdadero/falso). comun/ no usa plistlib (frontera del paquete)."""
    def esc(t):
        return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def val(v, sang):
        if isinstance(v, bool):
            return sang + ("<true/>" if v else "<false/>")
        if isinstance(v, int):
            return f"{sang}<integer>{v}</integer>"
        if isinstance(v, dict):
            return "\n".join([sang + "<dict>"] + [f"{sang}\t<key>{esc(k)}</key>\n{val(x, sang + chr(9))}" for k, x in v.items()] + [sang + "</dict>"])
        if isinstance(v, list):
            return "\n".join([sang + "<array>"] + [val(x, sang + "\t") for x in v] + [sang + "</array>"])
        return f"{sang}<string>{esc(v)}</string>"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0">\n' + val(d, "") + "\n</plist>\n")


def ruta_socket(raiz):
    return os.environ.get("ECO_SOCKET") or os.path.join(raiz, "nucleo.sock")


def main(argv):
    """eco nucleo (--socket <ruta> | --launchd) [--inactivo-min N]   (lo lanza systemd o launchd)
    eco nucleo --unidades systemd|launchd                                  (las unidades para instalarlo)"""
    args = list(argv)
    inactivo = 10.0
    if "--inactivo-min" in args:
        i = args.index("--inactivo-min")
        try:
            inactivo = float(args[i + 1])
        except (IndexError, ValueError):
            inactivo = -1
        del args[i:i + 2]
    if os.environ.get("ECO_AGENTE") or os.environ.get("ECO_DESDE_NUCLEO"):
        print("eco nucleo: lo lanza el sistema con el usuario del núcleo, no un agente", file=sys.stderr)
        return 3
    if args[:1] == ["--unidades"] and len(args) == 2 and args[1] in ("systemd", "launchd"):
        cfg = config.cargar()
        if not identidad.por_agente(cfg):
            print("eco nucleo: esta raíz está en el modo de un solo usuario", file=sys.stderr)
            return 2
        for nombre, texto in unidades(cfg, args[1]).items():
            print(f"### {nombre}\n{texto}")
        return 0
    if inactivo <= 0 or not ((len(args) == 2 and args[0] == "--socket") or args == ["--launchd"]):
        print("uso: eco nucleo (--socket <ruta> | --launchd) [--inactivo-min 10] | eco nucleo --unidades systemd|launchd", file=sys.stderr)
        return 2
    cfg = config.cargar()
    if not identidad.por_agente(cfg):
        print("eco nucleo: esta raíz está en el modo de un solo usuario (usuarios.modo no es por_agente)", file=sys.stderr)
        return 2
    srv = _socket_systemd()
    if srv is None:
        srv = _socket_launchd() if args[0] == "--launchd" else _socket_propio(args[1])
    return Nucleo(cfg.raiz, inactivo * 60, args[1] if args[0] == "--socket" else None).correr(srv)


# --- el cliente (lo usa eco.py antes de cargar el resto del kit) ---
def cliente(ruta, argv):
    """Manda la orden al núcleo y devuelve su código de salida. Lo que el núcleo escribe sale por la salida de este proceso."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(ruta)
    except OSError as ex:
        print(f"eco: el núcleo no atiende en {ruta} ({ex.strerror or ex})", file=sys.stderr)
        return 2
    entorno = {k: os.environ[k] for k in ENTORNO_PERMITIDO if k in os.environ}
    try:
        cwd = os.getcwd()
    except OSError:
        cwd = None
    enviar(s, b"h", json.dumps({"v": 1, "argv": list(argv), "cwd": cwd, "entorno": entorno, "como": os.environ.get("ECO_AGENTE") or None}))
    candado = threading.Lock()

    def entrada():
        try:
            while True:
                d = os.read(0, 65536)
                if not d:
                    break
                enviar(s, b"i", d, candado)
            enviar(s, b"e", b"", candado)
        except OSError:
            pass

    threading.Thread(target=entrada, daemon=True).start()
    codigo = 2
    try:
        while True:
            t, d = recibir(s, TIPOS_NUCLEO)
            if t is None:
                print("eco: el núcleo cortó la conexión", file=sys.stderr)
                break
            if t == b"x":
                codigo = int(d.decode() or 2)
                break
            dest = sys.stdout if t == b"o" else sys.stderr
            dest.buffer.write(d)
            dest.flush()
    except (OSError, ValueError):
        print("eco: falló la conexión con el núcleo", file=sys.stderr)
    finally:
        s.close()
    return codigo


def destino(argv):
    """La ruta del socket si esta orden tiene que ir al núcleo, o None si corre acá (modo de un solo usuario, el propio
    núcleo, root o un proceso que ya lanzó el núcleo). No es la barrera de seguridad: la barrera son los permisos de la raíz.
    Un agente que se saltee esto se queda sin poder escribir."""
    if os.environ.get("ECO_DESDE_NUCLEO") or not hasattr(os, "getuid") or argv[:1] == ["nucleo"]:
        return None
    if os.environ.get("ECO_SOCKET") and os.getuid() != 0:  # el lanzador (o una prueba) lo nombra: va siempre al núcleo
        return os.environ["ECO_SOCKET"]
    try:
        raiz = config.raiz_actual()
    except Exception:
        return None
    ruta = ruta_socket(raiz)
    try:
        if not os.path.exists(ruta) or os.getuid() in (0, os.stat(raiz).st_uid):
            return None
    except OSError:
        return None
    return ruta
