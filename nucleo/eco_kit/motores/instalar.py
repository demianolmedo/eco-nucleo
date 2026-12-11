"""Instalar el motor oficial y abrir su inicio de sesión (fase 5). Solo el asistente lo usa, con la llave del dueño.

Diferencia con install.sh (THREAT-MODEL.md, "Instalar el motor"): install.sh ejecuta el binario que baja antes de
que nadie mire su firma. Aquí se usa el mismo origen oficial, pero NADA se ejecuta sin verificar antes:
  1. el manifest de la versión fijada, por HTTPS, desde el host fijo del fabricante (INST_HOST del adaptador);
  2. el binario de esa versión y plataforma, a una carpeta propia dentro de la raíz (instalador/descargas, 700),
     nunca a la carpeta de descargas del motor en el HOME del usuario;
  3. antes de ejecutarlo: sha256 igual al del manifest y la firma:
     - Mac: `codesign --verify --strict`, el requisito con el TeamIdentifier de Anthropic fijado (codesign -R) y la
       evaluación de Gatekeeper para binarios sueltos (`spctl -a -t open --context context:primary-signature`; la
       variante `-t exec` rechaza cualquier binario de línea de órdenes: "does not seem to be an app");
     - Windows: `Get-AuthenticodeSignature` con estado Valid y firmante "Anthropic, PBC";
     si algo no coincide, el archivo se borra y no se ejecuta;
  4. recién entonces `<binario> install <versión>` (deja el binario en ~/.local/bin) y se borra la descarga.
Nunca se modifica el binario. Sin red, el error es "sin-internet" y no queda nada a medias.

El inicio de sesión corre `<binario> auth login` en una seudoterminal, con CLAUDE_CONFIG_DIR en la carpeta de la cuenta
(<raíz>/<DIR_CUENTAS del adaptador>/<id>/, 700; PLAN 2.8), nunca en la común ni en la del usuario. El motor abre el navegador y ofrece
"Paste code here if prompted": el código que pega el dueño se escribe en esa terminal. El final se detecta con
`<binario> auth status` (loggedIn). La app nunca lee ni copia el token: queda donde lo guarda el motor.
Lo que el motor imprime no se guarda en ningún registro.
"""
import hashlib, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.request

from . import base as _base

_M = _base.modulo(_base.por_defecto())   # solo el adaptador nombra al motor: de él salen origen, versión y firmante
HOST = _M.INST_HOST
BASE = _M.INST_BASE
VERSION = _M.INST_VERSION
EQUIPO_ANTHROPIC = _M.INST_EQUIPO_MAC
FIRMANTE_WIN = _M.INST_FIRMANTE_WIN
REQUISITO_MAC = ('anchor apple generic and certificate 1[field.1.2.840.113635.100.6.2.6] exists and '
                 f'certificate leaf[field.1.2.840.113635.100.6.1.13] exists and certificate leaf[subject.OU] = "{EQUIPO_ANTHROPIC}"')
TAM_MAX = 1024 * 1024 * 1024         # tope de descarga: 1 GB
ETAPAS = ("quieto", "descargando", "firma", "instalando", "listo", "error")
ERRORES = ("sin-internet", "firma", "instalacion")
RE_VERSION = re.compile(r"\d+\.\d+\.\d+")


class ErrorInstalar(Exception):
    def __init__(self, tipo, detalle=""):
        super().__init__(detalle or tipo)
        self.tipo, self.detalle = tipo, detalle[:300]


# ---------------- plataforma, red y archivos ----------------
def plataforma():
    import platform
    m = platform.machine().lower()
    arq = "arm64" if m in ("arm64", "aarch64") else "x64"
    if sys.platform == "darwin":
        return f"darwin-{arq}"
    if sys.platform.startswith("win"):
        return f"win32-{arq}"
    raise ErrorInstalar("instalacion", f"plataforma sin soporte: {sys.platform}")


def _abrir_https(url, timeout=60):
    """Solo HTTPS y solo el host fijo; las redirecciones a otro host se rechazan."""
    if not url.startswith(BASE + "/"):
        raise ErrorInstalar("instalacion", "URL fuera del origen oficial")

    class SinSalto(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            if not newurl.startswith(f"https://{HOST}/"):
                raise ErrorInstalar("instalacion", "redirección fuera del origen oficial")
            return super().redirect_request(req, fp, code, msg, hdrs, newurl)
    return urllib.request.build_opener(SinSalto).open(urllib.request.Request(url, headers={"User-Agent": "instalador"}), timeout=timeout)


def _leer(abrir, url, limite):
    try:
        with abrir(url) as r:
            datos = r.read(limite + 1)
    except ErrorInstalar:
        raise
    except (urllib.error.URLError, OSError, TimeoutError) as ex:
        raise ErrorInstalar("sin-internet", type(ex).__name__)
    if len(datos) > limite:
        raise ErrorInstalar("instalacion", "respuesta más grande que lo esperado")
    return datos


def manifest(version, abrir=None):
    if not RE_VERSION.fullmatch(str(version)):
        raise ErrorInstalar("instalacion", "versión: X.Y.Z")
    try:
        m = json.loads(_leer(abrir or _abrir_https, f"{BASE}/{version}/manifest.json", 1024 * 1024))
    except ValueError:
        raise ErrorInstalar("instalacion", "manifest ilegible")
    if m.get("version") != version or not isinstance(m.get("platforms"), dict):
        raise ErrorInstalar("instalacion", "manifest de otra versión")
    return m


def entrada(m, plat):
    e = m["platforms"].get(plat) or {}
    if not re.fullmatch(r"[a-f0-9]{64}", str(e.get("checksum", ""))) or not isinstance(e.get("size"), int) or not 0 < e["size"] <= TAM_MAX:
        raise ErrorInstalar("instalacion", f"el manifest no trae {plat}")
    if e.get("binary") not in _M.INST_BINARIOS:
        raise ErrorInstalar("instalacion", "nombre de binario inesperado")
    return e


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def carpeta_descargas(cfg):
    d = cfg.r("instalador", "descargas")
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def descargar(abrir, url, destino, tam):
    """Baja a <destino>.parcial y renombra al final: un corte de red no deja un binario a medias."""
    parcial = destino + ".parcial"
    try:
        with (abrir or _abrir_https)(url) as r, open(parcial, "wb") as f:
            leidos = 0
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                leidos += len(b)
                if leidos > tam:
                    raise ErrorInstalar("instalacion", "el binario es más grande que lo que dice el manifest")
                f.write(b)
        if leidos != tam:
            raise ErrorInstalar("sin-internet", "descarga incompleta")
        os.replace(parcial, destino)
    except ErrorInstalar:
        _borrar(parcial)
        raise
    except (urllib.error.URLError, OSError, TimeoutError) as ex:
        _borrar(parcial)
        raise ErrorInstalar("sin-internet", type(ex).__name__)


def _borrar(ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass


# ---------------- firma ----------------
def firma_mac(ruta, correr=subprocess.run):
    """(ok, detalle). Las tres comprobaciones tienen que pasar."""
    ordenes = (["codesign", "--verify", "--strict", "--verbose=2", ruta],
               ["codesign", "--verify", "--strict", "-R=" + REQUISITO_MAC, ruta],
               ["spctl", "-a", "-t", "open", "--context", "context:primary-signature", "-vv", ruta])
    for o in ordenes:
        r = correr(o, capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return False, f"{o[0]} {o[1]}: código {r.returncode}"
    return True, f"firmado por el equipo {EQUIPO_ANTHROPIC}"


def firma_win(ruta, correr=subprocess.run):
    ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:ECO_RUTA_FIRMA; "
          "[pscustomobject]@{estado=[string]$s.Status; sujeto=[string]$s.SignerCertificate.Subject} | ConvertTo-Json -Compress")
    r = correr(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=120,
               env={**os.environ, "ECO_RUTA_FIRMA": ruta})
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        return False, "Get-AuthenticodeSignature ilegible"
    ok = d.get("estado") == "Valid" and re.search(r"(^|,\s*)(CN|O)=\"?" + re.escape(FIRMANTE_WIN) + r"\"?(,|$)", d.get("sujeto", "")) is not None
    return ok, f"estado {d.get('estado')}"


def verificar_firma(ruta, plat, correr=subprocess.run):
    return firma_win(ruta, correr) if plat.startswith("win32") else firma_mac(ruta, correr)


# ---------------- estado (lo lee GET /v1/motores/{m}/instalar) ----------------
def _ruta_estado(cfg):
    return cfg.r("registro", "instalacion.json")


def estado(cfg):
    try:
        with open(_ruta_estado(cfg)) as f:
            d = json.load(f)
        if d.get("etapa") in ETAPAS:
            return {"etapa": d["etapa"], "error": d.get("error") if d.get("error") in ERRORES else None, "version": d.get("version")}
    except (OSError, ValueError):
        pass
    return {"etapa": "quieto", "error": None, "version": None}


def _poner(cfg, etapa, error=None, version=None):
    os.makedirs(os.path.dirname(_ruta_estado(cfg)), exist_ok=True)
    tmp = _ruta_estado(cfg) + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"etapa": etapa, "error": error, "version": version, "t": time.time()}, f)
    os.replace(tmp, _ruta_estado(cfg))


# ---------------- instalar ----------------
def instalar(cfg, version=VERSION, abrir=None, correr=subprocess.run, plat=None, avisar=None):
    """Corre los 4 pasos. Devuelve el estado final; nunca deja un binario sin verificar en disco."""
    plat = plat or plataforma()
    aviso = avisar or (lambda etapa: None)
    destino = os.path.join(carpeta_descargas(cfg), f"motor-{version}-{plat}" + (".exe" if plat.startswith("win32") else ""))
    try:
        _poner(cfg, "descargando", version=version); aviso("descargando")
        e = entrada(manifest(version, abrir), plat)
        descargar(abrir, f"{BASE}/{version}/{plat}/{e['binary']}", destino, e["size"])
        _poner(cfg, "firma", version=version); aviso("firma")
        if sha256(destino) != e["checksum"]:
            raise ErrorInstalar("firma", "sha256 distinto del manifest")
        ok, det = verificar_firma(destino, plat, correr)
        if not ok:
            raise ErrorInstalar("firma", det)
        _poner(cfg, "instalando", version=version); aviso("instalando")
        os.chmod(destino, 0o700)
        entorno = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")}
        r = correr([destino, "install", version], capture_output=True, text=True, timeout=600, cwd=os.path.dirname(destino),
                   env={**entorno, "DISABLE_AUTOUPDATER": "1"})
        if r.returncode != 0:
            raise ErrorInstalar("instalacion", f"install: código {r.returncode}")
        _poner(cfg, "listo", version=version); aviso("listo")
        return estado(cfg)
    except ErrorInstalar as ex:
        _poner(cfg, "error", ex.tipo); aviso("error")
        return {**estado(cfg), "detalle": ex.detalle}
    finally:
        _borrar(destino)
        _borrar(destino + ".parcial")


def simular(cfg, modo):
    """Solo en modo de prueba (pruebas.instalar_motor): recorre las etapas sin bajar ni ejecutar nada."""
    def correr():
        for etapa in ("descargando", "firma", "instalando"):
            if modo == "sin-internet" and etapa == "firma":
                return _poner(cfg, "error", "sin-internet")
            if modo == "firma" and etapa == "instalando":
                return _poner(cfg, "error", "firma")
            _poner(cfg, etapa, version=VERSION)
            time.sleep(0.2)
        _poner(cfg, "listo", version=VERSION)
    _poner(cfg, "descargando", version=VERSION)
    threading.Thread(target=correr, daemon=True).start()
    return estado(cfg)


def instalar_en_fondo(cfg, **k):
    """Para la API: corre en un hilo y responde enseguida (la ventana sigue el avance con GET)."""
    if estado(cfg)["etapa"] in ("descargando", "firma", "instalando"):
        return estado(cfg)
    _poner(cfg, "descargando", version=k.get("version", VERSION))
    threading.Thread(target=instalar, args=(cfg,), kwargs=k, daemon=True).start()
    return estado(cfg)


# ---------------- inicio de sesión ----------------
_logins = {}   # raíz -> proceso de `auth login` en curso


def dir_cuenta(cfg, cuenta="principal"):
    if not re.fullmatch(r"[a-z0-9-]{1,40}", cuenta):
        raise ValueError("cuenta inválida")
    d = cfg.r(_M.DIR_CUENTAS, cuenta)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(d, 0o700)
    return d


def _entorno(cfg, cuenta):
    base = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "USER", "LOGNAME", "TMPDIR") if k in os.environ}
    if cfg.d.get("pruebas"):   # modo de prueba: las variables del guion del motor falso (FALSO_*)
        base.update({k: v for k, v in os.environ.items() if k.startswith("FALSO_")})
    return {**base, "CLAUDE_CONFIG_DIR": dir_cuenta(cfg, cuenta), "DISABLE_AUTOUPDATER": "1"}


def binario(cfg):
    return _M.binario_de(cfg)


def iniciar_sesion(cfg, cuenta="principal"):
    """Lanza `auth login` en una seudoterminal. Lo que imprime se descarta (puede traer la URL con su estado)."""
    import pty
    actual = _logins.get(cfg.raiz)
    if actual and actual["proc"].poll() is None:
        return estado_sesion(cfg, cuenta)
    madre, hija = pty.openpty()
    proc = subprocess.Popen([binario(cfg), "auth", "login"], stdin=hija, stdout=hija, stderr=hija, env=_entorno(cfg, cuenta),
                            cwd=dir_cuenta(cfg, cuenta), start_new_session=True, close_fds=True)
    os.close(hija)
    _logins[cfg.raiz] = {"proc": proc, "fd": madre, "error": False}

    def vaciar():
        while True:
            try:
                if not os.read(madre, 4096):
                    break
            except OSError:
                break
    threading.Thread(target=vaciar, daemon=True).start()
    return estado_sesion(cfg, cuenta)


def pegar_codigo(cfg, codigo, cuenta="principal", espera=20):
    """Escribe el código en la terminal del login y espera a que termine. Nunca lo guarda ni lo registra."""
    if not re.fullmatch(r"[A-Za-z0-9#_-]{6,200}", codigo or ""):
        raise ValueError("código con formato inválido")
    lg = _logins.get(cfg.raiz)
    if not lg or lg["proc"].poll() is not None:
        raise LookupError("no hay un inicio de sesión abierto")
    os.write(lg["fd"], (codigo + "\r").encode())
    try:
        lg["proc"].wait(timeout=espera)
    except subprocess.TimeoutExpired:
        pass
    e = estado_sesion(cfg, cuenta)
    if e["sesion"] == "sin-sesion" and lg["proc"].poll() is not None:
        lg["error"] = True
        e["error"] = True
    return e


def sesion_motor(cfg, cuenta="principal"):
    """`auth status` en la carpeta de la cuenta: "sin-sesion", "suscripcion" o "clave". Nunca lee el token."""
    try:
        r = subprocess.run([binario(cfg), "auth", "status"], capture_output=True, text=True, timeout=20, env=_entorno(cfg, cuenta))
        d = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return "sin-sesion"
    if not d.get("loggedIn"):
        return "sin-sesion"
    return "clave" if "key" in str(d.get("authMethod", "")).lower() else "suscripcion"


def estado_sesion(cfg, cuenta="principal"):
    lg = _logins.get(cfg.raiz)
    vivo = bool(lg and lg["proc"].poll() is None)
    s = sesion_motor(cfg, cuenta)
    if s != "sin-sesion" and vivo:
        lg["proc"].terminate()
        vivo = False
    return {"sesion": s, "esperando": vivo and s == "sin-sesion", "error": bool(lg and lg.get("error")) and s == "sin-sesion"}
