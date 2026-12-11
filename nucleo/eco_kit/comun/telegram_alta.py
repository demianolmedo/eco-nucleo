"""Alta de un bot de Telegram por agente desde el asistente (fase 5, E10).

- `validar`: la llave tiene forma de llave y getMe la acepta. Se guarda en credenciales/canales/<agente>/.env (600), la
  carpeta de estado del plugin oficial (TELEGRAM_STATE_DIR), y a la ventana vuelve solo su huella y el usuario del bot.
- `detectar`: getUpdates ANTES de arrancar la sesión del agente (nunca dos lectores del mismo bot a la vez). Devuelve
  quién le escribió por chat privado, para que el dueño confirme "Sí, soy yo". Los grupos se ignoran.
- `confirmar`: marca como leídas esas actualizaciones (offset), para que el plugin no las vuelva a recibir.
- `admitido` y `entregar`: el portero de E10 que usa el puente propio (fase 8): un mensaje de un identificador que no
  está en la lista de permitidos, o de un grupo, no llega al agente. El plugin oficial aplica la misma regla con el
  access.json que arma el plan (dmPolicy "allowlist", allowFrom con identificadores numéricos y groups vacío).
Directo a api.telegram.org: nada pasa por servidores nuestros. La llave nunca se imprime ni se registra.
"""
import hashlib, json, os, re, urllib.error, urllib.parse, urllib.request

FORMA = re.compile(r"\d{6,12}:[A-Za-z0-9_-]{30,50}")


class LlaveInvalida(Exception):
    pass


class SinRed(Exception):
    pass


class LectorOcupado(Exception):
    """La sesión del agente ya está leyendo ese bot: no se abre un segundo lector."""


def _api(cfg):
    return (cfg.d.get("avisos") or {}).get("api_base", "https://api.telegram.org").rstrip("/")


def huella(llave):
    return hashlib.sha256(llave.encode()).hexdigest()[:8]


def carpeta(cfg, agente):
    """Carpeta de estado del plugin oficial para ese agente (TELEGRAM_STATE_DIR), dentro de credenciales/ (700)."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,24}", agente or ""):
        raise ValueError("agente inválido")
    d = cfg.canal_dir(agente)
    os.makedirs(d, mode=0o700, exist_ok=True)
    os.chmod(cfg.r("credenciales"), 0o700)
    os.chmod(d, 0o700)
    return d


def ruta_llave(cfg, agente):
    return os.path.join(carpeta(cfg, agente), ".env")


def leer_llave(cfg, agente):
    try:
        with open(ruta_llave(cfg, agente)) as f:
            for l in f:
                if l.startswith("TELEGRAM_BOT_TOKEN="):
                    return l.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def _llamar(cfg, llave, metodo, datos=None, espera=10):
    cuerpo = urllib.parse.urlencode(datos or {}).encode()
    try:
        with urllib.request.urlopen(f"{_api(cfg)}/bot{llave}/{metodo}", cuerpo, timeout=espera) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as ex:   # Telegram responde 401/404 con JSON cuando la llave no sirve
        try:
            return json.loads(ex.read().decode())
        except ValueError:
            return {"ok": False}
    except (urllib.error.URLError, OSError, TimeoutError):
        raise SinRed("sin conexión con Telegram")   # sin la URL: lleva la llave


def validar(cfg, agente, llave):
    """getMe. Si sirve, guarda la llave (600) y devuelve {agente, usuario, huella}."""
    llave = (llave or "").strip()
    if not FORMA.fullmatch(llave):
        raise LlaveInvalida("la llave no tiene forma de llave de bot")
    r = _llamar(cfg, llave, "getMe")
    if not r.get("ok") or not (r.get("result") or {}).get("is_bot"):
        raise LlaveInvalida("Telegram no aceptó la llave")
    usuario = str(r["result"].get("username") or "")[:64]
    ruta = ruta_llave(cfg, agente)
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"TELEGRAM_BOT_TOKEN={llave}\n")
    os.replace(ruta + ".tmp", ruta)
    return {"agente": agente, "usuario": usuario, "huella": huella(llave)}


def _sesion_abierta(cfg, agente):
    try:
        from . import sesiones
        return agente in cfg.nombres() and sesiones.existe(cfg, cfg.sesion(agente))
    except Exception:
        return False


def detectar(cfg, agente):
    """El último que le escribió al bot por chat privado: {id, nombre, update_id} o None si todavía no llegó nada."""
    if _sesion_abierta(cfg, agente):
        raise LectorOcupado("la sesión del agente ya lee este bot")
    llave = leer_llave(cfg, agente)
    if not llave:
        raise LookupError("ese agente no tiene llave de bot")
    r = _llamar(cfg, llave, "getUpdates", {"timeout": 0, "allowed_updates": json.dumps(["message"])})
    if not r.get("ok"):
        raise LlaveInvalida("Telegram no aceptó la llave")
    for u in reversed(r.get("result") or []):
        m = u.get("message") or {}
        de, chat = m.get("from") or {}, m.get("chat") or {"type": "private"}
        if chat.get("type") != "private" or de.get("is_bot") or not isinstance(de.get("id"), int) or de["id"] <= 0:
            continue
        nombre = " ".join(x for x in (de.get("first_name"), de.get("last_name")) if x).strip() or str(de.get("username") or "")
        return {"id": de["id"], "nombre": nombre[:120], "update_id": int(u.get("update_id", 0))}
    return None


def confirmar(cfg, agente, uid, update_id=None):
    """Marca leídas las actualizaciones hasta update_id (si se conoce) y devuelve el identificador confirmado."""
    if not isinstance(uid, int) or uid <= 0:
        raise ValueError("identificador inválido")
    if update_id:
        llave = leer_llave(cfg, agente)
        if llave:
            try:
                _llamar(cfg, llave, "getUpdates", {"offset": int(update_id) + 1, "timeout": 0})
            except SinRed:
                pass
    return uid


# ---------------- E10: el portero ----------------
def admitido(permitidos, update):
    """True solo para un mensaje de chat privado cuyo remitente está en la lista de permitidos (identificadores numéricos)."""
    m = (update or {}).get("message") or {}
    de, chat = m.get("from") or {}, m.get("chat") or {}
    ids = {int(x) for x in permitidos if str(x).lstrip("-").isdigit()}
    return chat.get("type") == "private" and isinstance(de.get("id"), int) and de["id"] in ids and chat.get("id") == de["id"]


def entregar(permitidos, updates, al_agente):
    """Pasa al agente solo lo admitido. Devuelve (entregados, descartados)."""
    si = no = 0
    for u in updates or []:
        if admitido(permitidos, u):
            al_agente(((u.get("message") or {}).get("text") or "")[:4000])
            si += 1
        else:
            no += 1
    return si, no
