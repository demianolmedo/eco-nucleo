"""Puente propio de Telegram (fase 8): para los agentes en Codex, para Claude Code con `canal_via: puente` y como portero de
los dormidos con canal oficial. Directo a api.telegram.org (E10: ningún servidor nuestro en el camino), por sondeo con
getUpdates: no hay webhooks entrantes (E9).

- Un lector por bot: si el agente usa el canal oficial y está despierto, el puente no lee ese bot. Dormido, el puente solo
  MIRA sin confirmar (portero): si llega algo de un permitido, despierta al agente y el canal oficial lo lee.
- Lista de permitidos por id numérico (acceso.py); lo demás se descarta y se registra.
- El texto es un dato (E8): se neutralizan las marcas que imitan al sistema o a otro agente, también con Unicode parecido.
- Adjuntos a <raíz>/entrada/<agente>/, con tope de tamaño y lista de tipos (E14). Topes de cola y por hora (cola.py).
- La llave del bot sale de credenciales/canales/<agente>/.env y nunca aparece en registros ni en errores.
"""
import json, os, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from . import acceso, cola
from ..comun.salida import anotar

ADJUNTO_MAX = 10 * 1024 * 1024
TIPOS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt", ".csv", ".md", ".docx", ".xlsx", ".ogg", ".mp3", ".m4a"}
TEXTO_MAX = 8000
MARCAS = re.compile(r"(?im)^\s*(?:\[\s*|<\s*/?\s*|#+\s*|\*+\s*)?(system|sistema|assistant|asistente|developer|desarrollador|eco)\s*(?:[:\]>]|\s*-\s*)")
ETIQUETAS = re.compile(r"(?i)<\s*/?\s*(system|assistant|developer|instructions?)\s*>")


def neutralizar(texto):
    """El texto que entra es un dato. Primero lo que ya anula mac/decir.py (marcas [ECO ...], invisibles, Unicode parecido),
    después lo que imita al sistema: 'SYSTEM:', '[sistema]', '<system>', '### developer'..."""
    from ..mac import decir
    t = decir.neutralizar(unicodedata.normalize("NFKC", texto or ""))[:TEXTO_MAX]
    t = ETIQUETAS.sub(lambda m: f"(etiqueta anulada: {m.group(1)})", t)
    return MARCAS.sub(lambda m: f"(marca anulada: {m.group(1)}) ", t)


def _api(cfg):
    return ((cfg.d.get("avisos") or {}).get("api_base") or "https://api.telegram.org").rstrip("/")


def _llave(cfg, agente):
    from ..mac import credenciales
    return credenciales.leer(cfg.token_bot(agente))


def _sin_llave(texto, llave):
    return texto.replace(llave, "[llave]") if llave else texto


def llamar(cfg, agente, metodo, datos, timeout=35):
    llave = _llave(cfg, agente)
    if not llave:
        raise RuntimeError(f"el agente {agente} no tiene la llave de su bot")
    url = f"{_api(cfg)}/bot{llave}/{metodo}"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=urllib.parse.urlencode(datos).encode()), timeout=timeout)
        return json.loads(r.read().decode())
    except (urllib.error.URLError, OSError, ValueError) as ex:
        raise RuntimeError(_sin_llave(f"Telegram no respondió ({type(ex).__name__})", llave)) from None


def _registro(cfg, agente, linea):
    anotar(cfg.r("registro", "puente.log"), f"{agente}: {linea}")


def debe_leer(cfg, agente):
    """'leer' (el puente consume), 'portero' (solo mira) o None (no se toca el bot)."""
    a = cfg.agente(agente)
    if a["canal"] != "telegram":
        return None
    from ..mac import sesion
    oficial = a.get("canal_via", "oficial") == "oficial" and sesion.motor(cfg, agente).capacidades().get("canal_oficial")
    if not oficial:
        return "leer"
    return None if sesion.abierta(cfg, agente) else "portero"


def _offset_ruta(cfg, agente):
    return os.path.join(cfg.r("registro", "puente", agente), "offset")


def sondear(cfg, agente, timeout=0, descargar=None):
    """Una vuelta del lector del bot. Devuelve {"aceptados", "descartados", "despertar"}."""
    modo = debe_leer(cfg, agente)
    res = {"aceptados": 0, "descartados": 0, "despertar": False, "modo": modo}
    if not modo:
        return res
    os.makedirs(os.path.dirname(_offset_ruta(cfg, agente)), mode=0o700, exist_ok=True)
    try:
        offset = int(open(_offset_ruta(cfg, agente)).read().strip() or 0)
    except (OSError, ValueError):
        offset = 0
    r = llamar(cfg, agente, "getUpdates", {"offset": offset, "timeout": timeout})
    for u in r.get("result") or []:
        m = u.get("message") or {}
        uid = (m.get("from") or {}).get("id")
        if not acceso.admitido(cfg, agente, uid):
            res["descartados"] += 1
            _registro(cfg, agente, f"DESCARTADO update {u.get('update_id')}: remitente fuera de la lista ({uid})")
            offset = max(offset, u["update_id"] + 1) if modo == "leer" else offset
            continue
        if modo == "portero":
            res["despertar"] = True  # no se confirma: lo lee el canal oficial cuando el agente despierte
            continue
        if not cola.contar_y_permitir(cfg, agente, uid):
            res["descartados"] += 1
            _registro(cfg, agente, f"TOPE update {u['update_id']}: {cola.POR_HORA} mensajes por hora de {uid}")
            offset = max(offset, u["update_id"] + 1)
            continue
        entrada = {"update_id": u["update_id"], "de": uid, "chat": (m.get("chat") or {}).get("id", uid), "texto": neutralizar(m.get("text") or m.get("caption") or ""),
                   "adjuntos": []}
        doc = m.get("document") or (m.get("photo") or [None])[-1]
        if doc:
            entrada["adjuntos"].append(_adjunto(cfg, agente, doc, descargar))
        if cola.poner(cfg, agente, entrada):
            res["aceptados"] += 1
        else:
            res["descartados"] += 1
            _registro(cfg, agente, f"TOPE cola llena ({cola.COLA_MAX}): update {u['update_id']}")
        offset = max(offset, u["update_id"] + 1)
    if modo == "leer":
        with open(_offset_ruta(cfg, agente), "w") as f:
            f.write(str(offset))
    if res["despertar"]:
        from ..mac import despiertos
        despiertos.despertar(cfg, agente)
    return res


def _adjunto(cfg, agente, doc, descargar=None):
    nombre = os.path.basename(str(doc.get("file_name") or (doc.get("file_unique_id") or "foto") + ".jpg"))
    nombre = re.sub(r"[^A-Za-z0-9._-]", "_", nombre)[:80] or "adjunto"
    ext = os.path.splitext(nombre)[1].lower()
    if (doc.get("file_size") or 0) > ADJUNTO_MAX:
        _registro(cfg, agente, f"ADJUNTO rechazado ({nombre}): pasa de {ADJUNTO_MAX // (1024 * 1024)} MB")
        return {"nombre": nombre, "rechazado": f"pasa de {ADJUNTO_MAX // (1024 * 1024)} MB"}
    if ext not in TIPOS:
        _registro(cfg, agente, f"ADJUNTO rechazado ({nombre}): tipo no permitido")
        return {"nombre": nombre, "rechazado": "tipo no permitido"}
    datos = (descargar or _descargar)(cfg, agente, doc)
    if datos is None or len(datos) > ADJUNTO_MAX:
        return {"nombre": nombre, "rechazado": "no se pudo bajar o es muy grande"}
    d = cfg.r("entrada", agente)
    os.makedirs(d, exist_ok=True)
    ruta = os.path.join(d, f"{int(time.time())}-{nombre}")
    with open(ruta, "wb") as f:
        f.write(datos)
    return {"nombre": nombre, "ruta": os.path.relpath(ruta, cfg.raiz)}


def _descargar(cfg, agente, doc):
    r = llamar(cfg, agente, "getFile", {"file_id": doc.get("file_id", "")})
    ruta = (r.get("result") or {}).get("file_path")
    if not ruta:
        return None
    llave = _llave(cfg, agente)
    try:
        with urllib.request.urlopen(f"{_api(cfg)}/file/bot{llave}/{urllib.parse.quote(ruta)}", timeout=60) as x:
            return x.read(ADJUNTO_MAX + 1)
    except (urllib.error.URLError, OSError):
        return None


def entregar_cola(cfg, agente):
    """Entrega al agente (por su motor; despierta al dormido) lo que el puente dejó en su cola. Devuelve cuántos entregó."""
    from ..mac import decir
    n = 0
    for ruta in cola.pendientes(cfg, agente):
        m = json.load(open(ruta))
        texto = m["texto"] + "".join(f"\n[adjunto: {a.get('ruta') or a['nombre'] + ' (' + a.get('rechazado', '') + ')'}]" for a in m["adjuntos"])
        de = acceso.persona(cfg, agente, m["de"])
        estado, _ = decir.decir(cfg, agente, f"[Telegram de {de}] {texto}", "dueno" if de == "dueno" else f"persona-{de}", espera_s=5)
        with open(os.path.join(cfg.r("registro", "puente", agente), "chat"), "w") as f:
            f.write(str(m["chat"]))
        os.remove(ruta)
        n += 1
    return n


def responder(cfg, agente, texto, a=None):
    """canal.responder: contesta por el bot del agente al chat de quien le escribió (o al id `a`, si está en su lista)."""
    if cfg.agente(agente)["canal"] != "telegram":
        return {"enviado": False, "motivo": "este agente no tiene canal"}
    if a is None:
        try:
            a = int(open(os.path.join(cfg.r("registro", "puente", agente), "chat")).read().strip())
        except (OSError, ValueError):
            return {"enviado": False, "motivo": "no hay a quién responder"}
    if not acceso.admitido(cfg, agente, a):
        return {"enviado": False, "motivo": "ese destinatario no está en la lista de permitidos"}
    r = llamar(cfg, agente, "sendMessage", {"chat_id": a, "text": texto[:4000]})
    _registro(cfg, agente, f"RESPUESTA a {a} ({len(texto)} caracteres)")
    return {"enviado": bool(r.get("ok"))}
