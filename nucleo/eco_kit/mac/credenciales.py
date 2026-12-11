"""Credenciales: una llave del modelo y un token de bot por agente. El kit anota huellas, nunca valores. Cargar una
credencial exige una terminal interactiva o la llave del dueño presentada a la API: un agente no puede hacerlo.

Fase 3 (PLAN 2.2, S13): con `credenciales_en: "llavero"` (lo de por defecto en la configuración versión 2) cada credencial
es una entrada del llavero de macOS (mac/llavero.py). Con "archivo" (versión 1 y pruebas del kit), un archivo 600 en
credenciales/. La llave del modelo la lee solo el proceso que la usa, por entorno."""
import getpass, hashlib, os, stat, sys
from ..comun import config
from ..comun.salida import Negado, ErrorUso, tabla


def huella(valor):
    return hashlib.sha256(valor.encode()).hexdigest()[:8]


def leer(ruta):
    """Único punto de lectura de una credencial. Devuelve '' si falta."""
    try:
        with open(ruta) as f:
            txt = f.read().strip()
    except OSError:
        return ""
    if txt.startswith("TELEGRAM_BOT_TOKEN="):
        txt = txt.split("=", 1)[1].strip()
    return txt


def _llavero():
    """mac/llavero.py (security) o, en Linux, linux/llavero.py (secret-tool). En Windows, como estaba."""
    from .. import plataforma
    if plataforma.ES_LINUX:
        return plataforma.modulo("llavero")
    from . import llavero
    return llavero


def en_llavero(cfg, clase=None):
    """El token de un bot queda siempre en credenciales/canales/<agente>/.env (600): el plugin oficial de Telegram lo lee de ahí."""
    if clase == "bot":
        return False
    from .. import plataforma
    if plataforma.ES_LINUX and cfg.d.get("credenciales_en", "llavero" if cfg.esquema >= 2 else "archivo") == "llavero":
        # pedido 1 de NexOS: el Secret Service si responde; si no (servidor, sin sesión gráfica), el archivo 600
        return plataforma.modulo("llavero").disponible(cfg)
    return cfg.d.get("credenciales_en", "llavero" if cfg.esquema >= 2 else "archivo") == "llavero"


def leer_de(cfg, quien, clase):
    """Lectura de una credencial por quién y clase, del llavero o del archivo según la configuración."""
    if en_llavero(cfg, clase):
        llavero = _llavero()
        return llavero.leer(cfg, quien, clase)
    ruta, _ = destino(cfg, quien, clase)
    return leer(ruta)


def leer_modelo(cfg, n):
    """La llave del agente; si no tiene una propia, la de la primera cuenta de su respaldo (PLAN 2.8).

    Solo pruebas con el motor real (fase 4): `pruebas.llave_archivo` es la ruta de un archivo 600 del dueño que se lee al
    correr, sin copiarlo a ningún lado; la llave va por entorno al proceso del motor y a nada más."""
    arch = (cfg.d.get("pruebas") or {}).get("llave_archivo")
    if arch:
        st = os.stat(arch)
        if stat.S_IMODE(st.st_mode) & 0o077 or st.st_uid != os.getuid():
            raise Negado("pruebas.llave_archivo tiene que ser un archivo 600 del usuario")
        return leer(arch)
    propia = leer_de(cfg, n, "modelo")
    if propia:
        return propia
    from ..comun import cuentas
    cuenta, _ = cuentas.activa(cfg, n)   # fase 8b: la cuenta con la que corre ahora (la principal o la del cambio)
    return leer_de_cuenta(cfg, cuenta) if cuenta else ""


def _ruta_cuenta(cfg, cuenta):
    return cfg.r("credenciales", f"cuenta-{cuenta}.modelo")


def leer_de_cuenta(cfg, cuenta):
    if en_llavero(cfg, "modelo"):
        llavero = _llavero()
        return llavero.leer(cfg, f"cuenta-{cuenta}", "modelo")
    return leer(_ruta_cuenta(cfg, cuenta))


def guardar_de_cuenta(cfg, cuenta, valor):
    """La clave de una cuenta de cuentas[]: una entrada por cuenta (E19), que leen los agentes que la usan."""
    if not any(c["id"] == cuenta for c in cfg.cuentas):
        raise ErrorUso("no existe esa cuenta")
    if len(valor) < 20 or any(c.isspace() for c in valor):
        raise ErrorUso("eso no parece una credencial (muy corta o con espacios); no guardé nada")
    if en_llavero(cfg, "modelo"):
        llavero = _llavero()
        if not llavero.guardar(cfg, f"cuenta-{cuenta}", "modelo", valor):
            raise ErrorUso("no pude guardar la credencial en el llavero")
    else:
        _escribir(_ruta_cuenta(cfg, cuenta), valor)
    from ..comun.salida import anotar
    anotar(cfg.r("registro", "credenciales.log"), f"guardada la clave de la cuenta {cuenta} huella {huella(valor)}")
    return huella(valor)


def borrar_de_cuenta(cfg, cuenta):
    """E19: quitar una cuenta borra su entrada del llavero (o su archivo 600). True si habia algo."""
    habia = bool(leer_de_cuenta(cfg, cuenta))
    if en_llavero(cfg, "modelo"):
        llavero = _llavero()
        llavero.borrar(cfg, f"cuenta-{cuenta}", "modelo")
    else:
        try:
            os.remove(_ruta_cuenta(cfg, cuenta))
        except OSError:
            pass
    from ..comun.salida import anotar
    anotar(cfg.r("registro", "credenciales.log"), f"borrada la clave de la cuenta {cuenta}" if habia else f"la cuenta {cuenta} no tenía clave")
    return habia


def guardar(cfg, quien, clase, valor):
    """Guarda sin mostrar nada. Devuelve la huella."""
    if len(valor) < 20 or any(c.isspace() for c in valor):
        raise ErrorUso("eso no parece una credencial (muy corta o con espacios); no guardé nada")
    if en_llavero(cfg, clase):
        llavero = _llavero()
        destino(cfg, quien, clase)  # valida quién y clase
        if not llavero.guardar(cfg, quien, clase, valor):
            raise ErrorUso("no pude guardar la credencial en el llavero")
    else:
        ruta, formato = destino(cfg, quien, clase)
        _escribir(ruta, formato.format(valor))
    from ..comun.salida import anotar
    anotar(cfg.r("registro", "credenciales.log"), f"guardada {quien} ({clase}) huella {huella(valor)}")
    return huella(valor)


def _escribir(ruta, contenido):
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    os.chmod(os.path.dirname(ruta), 0o700)
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(contenido + "\n")
    os.replace(ruta + ".tmp", ruta)


def destino(cfg, quien, clase):
    if quien == "avisos":
        return cfg.token_avisos(), "{}"
    cfg.agente(quien)
    if clase == "modelo":
        return cfg.llave_modelo(quien), "{}"
    if clase == "bot":
        if cfg.agente(quien)["canal"] != "telegram":
            raise ErrorUso(f"{quien} no tiene canal de Telegram")
        return cfg.token_bot(quien), "TELEGRAM_BOT_TOKEN={}"
    raise ErrorUso("clase de credencial: modelo o bot")


def poner(cfg, quien, clase, desde_stdin=False):
    """1.1.0: `--stdin` lee la credencial de una tubería (por ejemplo desde un archivo 600 del dueño), para que nunca pase
    por una pantalla ni por el registro de un agente. Se niega dentro de la sesión de un agente (ECO_AGENTE) y el hook
    de permisos ya prohíbe `eco credencial` a todos los agentes."""
    if desde_stdin:
        if os.environ.get("ECO_AGENTE"):
            raise Negado("las credenciales las carga el dueño; un agente no puede (ni por stdin)")
        ruta, formato = destino(cfg, quien, clase)
        valor = sys.stdin.readline().strip()
    else:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise Negado("las credenciales las carga el dueño en su terminal; un agente no puede")
        ruta, formato = destino(cfg, quien, clase)
        valor = getpass.getpass(f"Pega la credencial ({'avisos' if quien == 'avisos' else quien + ', ' + clase}); no se va a mostrar: ").strip()
    h = guardar(cfg, quien, clase, valor)
    print(("guardada en el llavero" if en_llavero(cfg, clase) else f"guardada en {ruta} (600)") + f". Huella: {h}")
    return 0


def revisar(cfg):
    """Devuelve (filas, problemas). Fila: (quién, clase, estado, huella)."""
    filas, problemas, vistas = [], [], {}
    esperadas = [(a["nombre"], "modelo", cfg.llave_modelo(a["nombre"])) for a in cfg.agentes]
    esperadas += [(a["nombre"], "bot", cfg.token_bot(a["nombre"])) for a in cfg.agentes if a["canal"] == "telegram"]
    if ((cfg.d.get("avisos") or {}).get("canal", "telegram")) == "telegram":  # 1.1.0: avisos sin bot; 1.2.3b: con "coordinador" usa el del coordinador
        esperadas.append(("avisos", "bot", cfg.token_avisos()))
    misma_llave = (cfg.d.get("pruebas") or {}).get("misma_llave", False)
    compartida = bool(cfg.d.get("llave_compartida"))  # 1.1.0: una sola llave del modelo para todos (decisión del dueño)
    for quien, clase, ruta in esperadas:
        v = leer_de(cfg, quien, clase)
        if not v:
            filas.append((quien, clase, "FALTA", "-"))
            problemas.append(f"falta la credencial de {quien} ({clase})")
            continue
        from .. import plataforma
        if en_llavero(cfg, clase):
            modo = 0o600
        elif plataforma.ES_WINDOWS:  # fase 4: en Windows, la ACL solo del usuario (icacls) hace de 600
            modo = 0o600 if plataforma.modulo("credenciales").solo_del_usuario(ruta) else 0o644
        else:
            modo = stat.S_IMODE(os.stat(ruta).st_mode)
        est = "bien"
        if modo != 0o600:
            est = f"permisos {oct(modo)[2:]}"
            problemas.append(f"{ruta}: permisos {oct(modo)[2:]}, deben ser 600")
        h = huella(v)
        if h in vistas and clase == "modelo" and compartida and vistas[h].endswith("(modelo)"):
            est = "compartida"  # aviso, no falla: la instalación eligió una llave para todos; revocarla corta a todos
        elif h in vistas and not (clase == "modelo" and misma_llave):
            est = "REPETIDA"
            problemas.append(f"{quien} ({clase}) tiene la misma credencial que {vistas[h]}: cada agente lleva la suya")
        vistas.setdefault(h, f"{quien} ({clase})")
        filas.append((quien, clase, est, h))
    return filas, problemas


def escanear(cfg):
    from ..comun.credenciales_escaneo import escanear as esc
    zonas = [cfg.r(z) for z in ("cerebro", "registro", "auditoria", "agentes", "config.json")] + [cfg.memoria(n) for n in cfg.nombres()]
    return esc([z for z in zonas if os.path.exists(z)])


def main(argv):
    cfg = config.cargar()
    stdin = "--stdin" in argv
    argv = [x for x in argv if x != "--stdin"]
    if argv[:1] == ["poner"] and len(argv) in (2, 3):
        return poner(cfg, argv[1], argv[2] if len(argv) == 3 else "bot", desde_stdin=stdin)
    if argv[:1] == ["revisar"]:
        filas, problemas = revisar(cfg)
        print(tabla(filas, ("quién", "clase", "estado", "huella")))
        for p in problemas:
            print("PROBLEMA:", p)
        return 1 if problemas else 0
    if argv[:1] == ["escanear"]:
        h = escanear(cfg)
        for arch, linea, clase in h:
            print(f"{arch}:{linea}: {clase}")
        print(f"escaneo: {len(h)} textos con forma de credencial")
        return 1 if h else 0
    print("uso: eco credencial poner <agente> modelo|bot [--stdin] | poner avisos [--stdin] | revisar | escanear", file=sys.stderr)
    return 2
