"""Avisos al dueño, con repetición, 'resuelto' y respaldo en archivo.

Canales (avisos.canal): "telegram" = bot de avisos propio (lee también `aprobar <id>` y `rechazar <id>`);
"coordinador" (1.2.3b) = por el bot del coordinador, SOLO con sendMessage (nunca getUpdates: el plugin del agente ya lee ese
bot), y además por a2a al coordinador para que lo derive al área; lo crítico va también a los agentes de avisos.criticos_a.
Con "coordinador", aprobar y rechazar permisos los hace el coordinador (eco permiso resolver); "ninguno" = solo archivo.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from . import config
from .salida import anotar

ESPERAS = [3600, 6 * 3600, 24 * 3600]  # reaviso a la hora, a las 6 h y a las 24 h; después, una vez por día
notificador_local = None  # lo fija la capa de plataforma (notificación de macOS)
a2a = None  # 1.2.3b: lo fija la capa de plataforma (decir.decir); comun no importa nada de mac


def _api(cfg):
    return (cfg.d.get("avisos") or {}).get("api_base", "https://api.telegram.org").rstrip("/")


def _canal(cfg):
    return (cfg.d.get("avisos") or {}).get("canal", "telegram")


def _token_env(ruta):
    """TELEGRAM_BOT_TOKEN de un .env de canal (nunca se imprime)."""
    try:
        with open(ruta) as f:
            for l in f:
                if l.startswith("TELEGRAM_BOT_TOKEN="):
                    return l.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _token(cfg):
    if _canal(cfg) == "coordinador":  # 1.2.3b
        return _token_env(cfg.token_bot(cfg.coordinador))
    try:
        with open(cfg.token_avisos()) as f:
            return f.read().strip()
    except OSError:
        return ""


def _llamar(cfg, metodo, datos, espera=10):
    tok = _token(cfg)
    if not tok:
        raise OSError("falta el token del bot de avisos")
    cuerpo = urllib.parse.urlencode(datos).encode()
    with urllib.request.urlopen(f"{_api(cfg)}/bot{tok}/{metodo}", cuerpo, timeout=espera) as r:
        return json.loads(r.read().decode())


def _a_agentes(cfg, texto, critico):
    """1.2.3b: con canal coordinador, el aviso llega también al coordinador por a2a (para derivarlo) y, si es crítico, a los
    agentes de avisos.criticos_a (por a2a y, si ese agente tiene bot, a sus personas por su bot, solo sendMessage)."""
    if _canal(cfg) != "coordinador" or not a2a:
        return
    dest = [cfg.coordinador] + ([a for a in (cfg.d.get("avisos") or {}).get("criticos_a", []) if a != cfg.coordinador] if critico else [])
    for a in dest:
        try:
            a2a(cfg, a, f"[aviso{' crítico' if critico else ''}] {texto}"[:3900], "sistema", marca="[ECO aviso]", espera_s=5)
        except Exception as ex:
            anotar(cfg.r("registro", "avisos.log"), f"AVISO SIN a2a a {a} ({type(ex).__name__})")
        if critico and a != cfg.coordinador:
            tok = _token_env(cfg.token_bot(a))
            for p in cfg.d.get("personas") or []:
                if tok and p.get("agente") == a and p.get("telegram_id"):
                    try:
                        cuerpo = urllib.parse.urlencode({"chat_id": p["telegram_id"], "text": texto[:3900]}).encode()
                        urllib.request.urlopen(f"{_api(cfg)}/bot{tok}/sendMessage", cuerpo, timeout=10).read()
                    except Exception as ex:
                        anotar(cfg.r("registro", "avisos.log"), f"AVISO CRÍTICO SIN bot de {a} ({type(ex).__name__})")


def enviar(cfg, texto, critico=False, a_agentes=True):
    """Manda un mensaje al dueño. Si no se puede, lo deja en SIN-ENTREGAR.md y como notificación local.
    1.2.3b: con canal coordinador también lo deriva por a2a (a_agentes=False para avisos de la propia cola, sin bucle)."""
    log = cfg.r("registro", "avisos.log")
    if a_agentes:
        _a_agentes(cfg, texto, critico)
    try:
        r = _llamar(cfg, "sendMessage", {"chat_id": cfg.dueno.get("telegram_id"), "text": texto[:3900]})
        if r.get("ok"):
            anotar(log, "ENVIADO " + texto.replace("\n", " | ")[:300])
            return True
        motivo = str(r.get("description", "respuesta sin ok"))
    except Exception as ex:  # red caída, token malo, etc.
        motivo = type(ex).__name__
    anotar(log, f"SIN ENTREGAR ({motivo}) " + texto.replace("\n", " | ")[:300])
    with open(cfg.r("registro", "SIN-ENTREGAR.md"), "a") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} ({motivo}): {texto}\n")
    if notificador_local:
        try:
            notificador_local(f"Ecosistema {cfg.nombre}", texto[:200])
        except Exception:
            pass
    return False


def _estado(cfg):
    try:
        with open(cfg.r("registro", "avisos.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, e):
    ruta = cfg.r("registro", "avisos.json")
    with open(ruta + ".tmp", "w") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)
    os.replace(ruta + ".tmp", ruta)


CRITICAS = ("prueba-diaria", "prohibidos-", "credenciales-escritas", "root-claves", "root-tapada-nueva")  # 1.2.3b


def es_critico(clave):
    return any(clave == c or (c.endswith("-") and clave.startswith(c)) for c in CRITICAS)


def problema(cfg, clave, texto, ahora=None):
    """Avisa de un problema identificado por `clave`: al detectarlo y, si sigue, con espera creciente."""
    ahora = ahora or time.time()
    e = _estado(cfg)
    p = e.get(clave)
    if p is None:
        e[clave] = {"primero": ahora, "ultimo": ahora, "veces": 1, "bien": 0, "texto": texto}
        _guardar(cfg, e)
        enviar(cfg, texto, critico=es_critico(clave))
        return True
    p["bien"] = 0
    veces = p["veces"]
    umbral = p["primero"] + ESPERAS[veces - 1] if veces <= len(ESPERAS) else p["ultimo"] + 24 * 3600
    if ahora >= umbral:
        p.update(ultimo=ahora, veces=veces + 1, texto=texto)
        _guardar(cfg, e)
        enviar(cfg, f"Sigue sin resolverse (aviso {veces + 1}): {texto}")
        return True
    _guardar(cfg, e)
    return False


def bien(cfg, clave):
    """La comprobación de `clave` pasó. A la segunda vez seguida, avisa 'resuelto' una sola vez."""
    e = _estado(cfg)
    p = e.get(clave)
    if p is None:
        return False
    p["bien"] = p.get("bien", 0) + 1
    if p["bien"] >= 2:
        del e[clave]
        _guardar(cfg, e)
        enviar(cfg, f"Resuelto: {p.get('texto', clave)}")
        return True
    _guardar(cfg, e)
    return False


ORDEN = re.compile(r"^\s*(aprobar|rechazar)\s+([PV]-[A-Za-z0-9.\-]+)\s*$", re.I)


def leer_respuestas(cfg):
    """Lee lo que le llegó al bot de avisos. Devuelve [(orden, id)] solo del dueño y solo con las dos órdenes válidas.
    1.2.3b: con canal coordinador o ninguno no lee nada (el bot es del coordinador y lo lee su plugin)."""
    if _canal(cfg) != "telegram":
        return []
    ruta = cfg.r("registro", "avisos-desde.txt")
    try:
        desde = int(open(ruta).read().strip())
    except (OSError, ValueError):
        desde = 0
    try:
        r = _llamar(cfg, "getUpdates", {"offset": desde, "timeout": 0}, espera=8)
    except Exception:
        return []
    ordenes = []
    for u in r.get("result", []):
        desde = max(desde, u.get("update_id", 0) + 1)
        m = u.get("message") or {}
        quien = str((m.get("from") or {}).get("id", ""))
        if not cfg.dueno.get("telegram_id") or quien != str(cfg.dueno["telegram_id"]):
            anotar(cfg.r("registro", "avisos.log"), f"IGNORADO mensaje al bot de avisos de un remitente que no es el dueño ({quien})")
            continue
        o = ORDEN.match(m.get("text") or "")
        if o:
            ordenes.append((o.group(1).lower(), o.group(2)[0].upper() + o.group(2)[1:]))
        else:
            try:
                _llamar(cfg, "sendMessage", {"chat_id": quien, "text": "Este bot solo entiende: aprobar <id> o rechazar <id>. Para lo demás, escríbele a tu coordinador."})
            except Exception:
                pass
    with open(ruta, "w") as f:
        f.write(str(desde))
    return ordenes


def resumen_diario(cfg, ahora=None):
    """1.2.3b: resumen de los avisos de las últimas 24 h para los agentes de avisos.criticos_a (y el coordinador)."""
    ahora = ahora or time.time()
    corte = time.strftime("%Y-%m-%d %H:%M", time.localtime(ahora - 86400))
    lineas = []
    try:
        with open(cfg.r("registro", "avisos.log")) as f:
            for l in f:
                if l[:16] >= corte and (" ENVIADO " in l or " SIN ENTREGAR " in l):
                    lineas.append(l.strip()[:240])
    except OSError:
        pass
    texto = f"Resumen diario de avisos ({len(lineas)} en 24 h)" + (":\n" + "\n".join("- " + l for l in lineas[-30:]) if lineas else ": sin avisos.")
    if _canal(cfg) == "coordinador" and a2a:
        for a in (cfg.d.get("avisos") or {}).get("criticos_a", []):
            try:
                a2a(cfg, a, texto[:3900], "sistema", marca="[ECO aviso]", espera_s=5)
            except Exception as ex:
                anotar(cfg.r("registro", "avisos.log"), f"RESUMEN SIN a2a a {a} ({type(ex).__name__})")
    return texto


def main(argv):
    if not argv:
        print("uso: eco avisar \"texto\"", file=sys.stderr)
        return 2
    return 0 if enviar(config.cargar(), " ".join(argv)) else 1
