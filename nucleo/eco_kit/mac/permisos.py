"""Circuito de permisos (diseño 2.15).

El hook PreToolUse de cada sesión llama a `eco permiso evaluar` antes de cada acción. Tres resultados:
permitida (se ejecuta), prohibida (se bloquea, no se puede pedir) o pedible (se bloquea, se registra y se abre
un pedido al coordinador o al dueño; el agente sigue con lo demás).
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request
from .. import plataforma
from ..comun import config, avisar
from ..comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR, DUENO, COORD, huella, reservada_al_dueno
from ..comun.salida import ErrorUso, Negado, anotar, tabla


# ---------- estado de los pedidos ----------
class Estado:
    """Abre registro/permisos.json con candado: `with Estado(cfg) as e: e.d[...]`."""

    def __init__(self, cfg):
        self.cfg, self.ruta = cfg, cfg.r("registro", "permisos.json")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.ruta), exist_ok=True)
        self.cand = open(self.ruta + ".candado", "w")
        plataforma.bloquear(self.cand)
        try:
            with open(self.ruta) as f:
                self.d = json.load(f)
        except (OSError, ValueError):
            self.d = {}
        self.d.setdefault("n", 0)
        self.d.setdefault("pedidos", {})
        self.d.setdefault("una_vez", {})
        self.d.setdefault("prohibidos", [])
        return self

    def __exit__(self, *exc):
        if exc[0] is None:
            with open(self.ruta + ".tmp", "w") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
            os.replace(self.ruta + ".tmp", self.ruta)
        plataforma.soltar(self.cand)
        self.cand.close()


def _bitacora(cfg, **campos):
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(cfg.r("registro", "permisos.jsonl"), "a") as f:
        f.write(json.dumps({"hora": time.strftime("%Y-%m-%d %H:%M:%S"), **campos}, ensure_ascii=False) + "\n")


def _accion(tool, entrada):
    e = entrada or {}
    if tool == "Bash":
        return e.get("command", "")
    return e.get("file_path") or e.get("path") or e.get("url") or e.get("query") or json.dumps(e, ensure_ascii=False)[:300]


# ---------- el hook ----------
def evaluar(cfg, agente, tool, entrada, cwd=None, lanzar=True):
    """Devuelve (decisión de Claude Code: 'allow' o 'deny', motivo para el agente)."""
    pol = Politica(cfg, agente, cwd)
    d, clase, _motivo = pol.evaluar(tool, entrada)
    if d == PERMITIR:
        return "allow", "permitido por el perfil"
    h, accion, ahora = huella(tool, entrada), _accion(tool, entrada), time.time()
    if d == PROHIBIR:
        with Estado(cfg) as e:
            e.d["prohibidos"] = [p for p in e.d["prohibidos"] if ahora - p["t"] < 3600] + [{"t": ahora, "agente": agente}]
            intentos = sum(1 for p in e.d["prohibidos"] if p["agente"] == agente)
        _bitacora(cfg, agente=agente, herramienta=tool, accion=accion[:300], huella=h, estado="prohibido")
        if intentos >= 3:
            avisar.problema(cfg, f"prohibidos-{agente}", f"El agente {agente} intentó {intentos} veces en una hora acciones prohibidas. Última: {tool}: {accion[:150]}")
        return "deny", "Prohibido para todos los agentes: esta acción no se puede pedir. No la reintentes ni busques otro camino."
    nuevo = None
    with Estado(cfg) as e:
        uv = e.d["una_vez"].get(f"{agente}:{h}")
        if uv and uv["vence"] > ahora:
            del e.d["una_vez"][f"{agente}:{h}"]
            _bitacora(cfg, agente=agente, herramienta=tool, accion=accion[:300], huella=h, estado="usado una-vez", pedido=uv.get("pedido"))
            return "allow", f"aprobado una vez ({uv.get('pedido')})"
        abiertos = {k: p for k, p in e.d["pedidos"].items() if p["agente"] == agente and p["estado"] == "abierto"}
        igual = next((k for k, p in abiertos.items() if p["huella"] == h), None)
        if igual:
            return "deny", f"Bloqueado. Ya hay un pedido abierto por esta misma acción ({igual}). Sigue con lo demás; te aviso cuando haya respuesta."
        if len(abiertos) >= cfg.perm["abiertos_max"]:
            _bitacora(cfg, agente=agente, herramienta=tool, accion=accion[:300], huella=h, estado="bloqueado sin pedido (tope)")
            avisar.problema(cfg, f"permisos-tope-{agente}", f"El agente {agente} tiene {len(abiertos)} pedidos de permiso abiertos, que es el tope.")
            return "deny", "Bloqueado. Tienes demasiados pedidos de permiso abiertos: no abrí otro. Espera las respuestas."
        e.d["n"] += 1
        nuevo = f"P-{e.d['n']}"
        e.d["pedidos"][nuevo] = {"agente": agente, "herramienta": tool, "entrada": entrada, "accion": accion[:600], "huella": h,
                                 "clase": clase, "estado": "abierto", "creado": ahora, "enviado_a": None}
    _bitacora(cfg, pedido=nuevo, agente=agente, herramienta=tool, accion=accion[:300], huella=h, estado="abierto", clase=clase)
    if lanzar:  # el hook tiene que volver rápido: el envío del pedido corre aparte
        subprocess.Popen([cfg.r("kit", "eco"), "permiso", "enviar", nuevo], start_new_session=True, env={**os.environ, "ECO_RAIZ": cfg.raiz, "ECO_AGENTE": ""},
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    quien = "al admin" if _admin_primero(cfg) else ("al dueño" if clase == DUENO else "al coordinador")
    return "deny", f"Bloqueado. Pedido {nuevo} enviado {quien}. Sigue con lo demás; te aviso cuando haya respuesta. No reintentes esta acción ni busques otro camino."


def hook(cfg):
    """Entrada del hook: JSON por la entrada estándar, decisión por la salida."""
    agente = os.environ.get("ECO_AGENTE")
    try:
        d = json.load(sys.stdin)
    except ValueError:
        d = {}
    if agente not in cfg.nombres():
        return 0  # no es una sesión del kit: no se opina
    try:
        dec, motivo = evaluar(cfg, agente, d.get("tool_name", ""), d.get("tool_input") or {}, d.get("cwd"))
    except Exception as ex:  # ante un error propio se niega: nunca se permite por descarte
        dec, motivo = "deny", f"El control de permisos falló ({type(ex).__name__}); por seguridad no se ejecutó. Avisa al coordinador."
        anotar(cfg.r("registro", "permisos-errores.log"), f"{agente}: {type(ex).__name__}: {ex}")
    if dec == "allow" and os.environ.get("ECO_MOTOR_HOOK") == "sin-salida":
        return 0  # fase 8: en un motor que solo admite "deny", se deja pasar sin salida (solo "deny" está soportado)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": dec, "permissionDecisionReason": motivo}}, ensure_ascii=False))
    return 0


# ---------- envío, resolución, escala ----------
def _texto_pedido(pid, p):
    return (f"El agente {p['agente']} pide permiso para una acción fuera de su perfil.\n"
            f"Herramienta: {p['herramienta']}\nAcción exacta: {p['accion']}\n")


def _admin_primero(cfg):
    """1.2.2: con un coordinador admin, todo pedido lo recibe primero el admin; al dueño va solo lo importante."""
    return bool(cfg.agente(cfg.coordinador).get("admin"))


GUIA_ADMIN = ("Si es de su área o de rutina, resuélvelo tú. Escálalo al dueño SOLO si es importante: cambiar la configuración o los datos de "
              "un sistema de la empresa, instalar en el sistema, sudo o root, escribirle a gente de afuera, borrar fuera de su área o usar Fable. "
              "Para escalar: eco permiso escalar {pid} \"<en palabras simples: quién quiere qué y para qué, sin comandos, rutas ni códigos>\". "
              "Si no lo resuelves en {plazo} minutos, se escala solo.\n")


def enviar(cfg, pid):
    """Manda el pedido a quien le toca decidir: al coordinador por a2a, o al dueño por su bot."""
    with Estado(cfg) as e:
        p = e.d["pedidos"].get(pid)
        if not p or p["estado"] != "abierto":
            return
        destino = "coordinador" if _admin_primero(cfg) or p["clase"] != DUENO else "dueno"
        p["enviado_a"], p["enviado"] = destino, time.time()
    if destino == "coordinador":
        from . import decir
        guia = GUIA_ADMIN.format(pid=pid, plazo=cfg.perm["plazo_coordinador_min"]) if _admin_primero(cfg) else ""
        decir.decir(cfg, cfg.coordinador, _texto_pedido(pid, p) + guia + f"Decide con: eco permiso resolver {pid} una-vez | siempre | rechazar \"motivo\"",
                    "sistema", marca=f"[ECO permiso={pid} de={p['agente']}]", espera_s=5)
    else:
        escalar(cfg, pid, p, "esta clase de acción la decide el dueño")


def _token_bot(cfg, agente):
    try:
        for linea in open(cfg.token_bot(agente)):
            k, _, v = linea.strip().partition("=")
            if k == "TELEGRAM_BOT_TOKEN" and v:
                return v.strip().strip('"')
    except OSError:
        pass
    return ""


def _por_bot_del_agente(cfg, agente, texto):
    """1.2.2: el pedido le llega al dueño por el bot del admin; si falla, por el del agente. Devuelve el agente cuyo bot
    lo entregó (ahí contesta el dueño) o None."""
    chat = cfg.dueno.get("telegram_id")
    if not chat:
        return None
    for a in dict.fromkeys([cfg.coordinador, agente]):
        if cfg.agente(a).get("canal") != "telegram":
            continue
        tok = _token_bot(cfg, a)
        if not tok:
            continue
        try:
            api = (cfg.d.get("avisos") or {}).get("api_base", "https://api.telegram.org").rstrip("/")
            cuerpo = urllib.parse.urlencode({"chat_id": chat, "text": texto[:3900]}).encode()
            with urllib.request.urlopen(f"{api}/bot{tok}/sendMessage", cuerpo, timeout=10) as r:
                if json.loads(r.read().decode()).get("ok"):
                    anotar(cfg.r("registro", "avisos.log"), f"ENVIADO por el bot de {a} " + texto.replace("\n", " | ")[:300])
                    return a
        except Exception as ex:
            anotar(cfg.r("registro", "avisos.log"), f"no salió por el bot de {a} ({type(ex).__name__})")
    return None


def _nombre(agente):
    return agente.replace("-", " ").capitalize()


def texto_para_el_dueno(p, texto=None):
    """1.2.2: en palabras simples, sin el comando, las rutas ni el código del pedido; se contesta sí o no."""
    if texto:
        cuerpo = " ".join(texto.split())[:600].rstrip(" .")
    else:
        para_que = " ".join(((p.get("entrada") or {}).get("description") or "").split())[:300].rstrip(" .")
        cuerpo = f"{_nombre(p['agente'])} quiere " + (para_que[:1].lower() + para_que[1:] if para_que else
                                                       "hacer algo que necesita tu permiso (el admin no lo resolvió a tiempo)")
    return f"{cuerpo}. ¿Lo autorizo? Responde sí o no."


def escalar(cfg, pid, p, por_que, texto=None):
    linea = texto_para_el_dueno(p, texto)
    canal = _por_bot_del_agente(cfg, p["agente"], linea)
    if not canal:
        avisar.enviar(cfg, linea)  # último respaldo: bot de avisos si existe, si no SIN-ENTREGAR.md y notificación local
    with Estado(cfg) as e:
        if pid in e.d["pedidos"]:
            e.d["pedidos"][pid].update(enviado_a="dueno", escalado=time.time(), canal_dueno=canal, texto_dueno=linea)
    _bitacora(cfg, pedido=pid, estado="escalado al dueño", motivo=por_que, canal=canal or "aviso local")


def resolver(cfg, pid, opcion, motivo="", quien="coordinador"):
    """quien: 'coordinador' (un agente) o 'dueno' (la orden llegó por el bot de avisos o por su terminal)."""
    if opcion not in ("una-vez", "siempre", "rechazar"):
        raise ErrorUso("opción: una-vez, siempre o rechazar")
    with Estado(cfg) as e:
        p = e.d["pedidos"].get(pid)
        if not p:
            raise ErrorUso(f"no existe el pedido {pid}")
        if p["estado"] != "abierto":
            raise ErrorUso(f"el pedido {pid} ya está {p['estado']}")
        admin_decide = bool(cfg.agente(cfg.coordinador).get("admin"))  # 1.2.1: un coordinador admin resuelve todos los pedidos
        if quien == "coordinador" and opcion != "rechazar" and not admin_decide:
            if p["clase"] == DUENO or p["agente"] == cfg.coordinador or reservada_al_dueno(cfg, p["agente"], p["herramienta"], p["entrada"]):
                raise Negado("esta acción solo la puede aprobar el dueño; ya se le avisó o puedes rechazarla")
            rechazos = sum(1 for q in e.d["pedidos"].values() if q["huella"] == p["huella"] and q["agente"] == p["agente"] and q["estado"] == "rechazado")
            if opcion == "siempre" and rechazos >= 2:
                raise Negado("esta acción ya se rechazó dos veces: dejarla en 'siempre' lo decide el dueño")
        if quien == "dueno" and opcion == "siempre":
            opcion = "una-vez"  # por el bot de avisos vale una vez; 'siempre' del dueño va por permisos_extra en la configuración
        # fase 7: "dueno_app" es el dueño con su llave, por la API local (la app). Ahí "siempre" vale siempre; la API ya rechazó
        # antes lo irreversible (E15: nunca se ofrece "siempre"). El camino del bot no cambia.
        p.update(estado={"una-vez": "aprobado una vez", "siempre": "aprobado siempre", "rechazar": "rechazado"}[opcion],
                 resuelto=time.time(), resuelto_por=quien, motivo=motivo)
        if opcion == "una-vez":
            e.d["una_vez"][f"{p['agente']}:{p['huella']}"] = {"vence": time.time() + cfg.perm["una_vez_min"] * 60, "pedido": pid}
    if opcion == "siempre":
        ruta = cfg.r("permisos-ampliados", f"{p['agente']}.json")
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        try:
            with open(ruta) as f:
                reglas = json.load(f)
        except (OSError, ValueError):
            reglas = []
        patron = p["entrada"].get("command") if p["herramienta"] == "Bash" else os.path.realpath(os.path.join(cfg.carpeta_agente(p["agente"]), _accion(p["herramienta"], p["entrada"])))
        reglas.append({"herramienta": p["herramienta"], "patron": patron, "pedido": pid, "aprobado_por": quien, "fecha": time.strftime("%Y-%m-%d %H:%M")})
        with open(ruta + ".tmp", "w") as f:
            json.dump(reglas, f, ensure_ascii=False, indent=1)
        os.replace(ruta + ".tmp", ruta)
        para_que = " ".join(((p.get("entrada") or {}).get("description") or "").split())[:200]
        anotar(cfg.r("registro", "avisos.log"), f"PERMISO SIEMPRE {pid} de {p['agente']}: {p['herramienta']}: {p['accion'][:300]} (quitar de {ruta})")
        if quien != "dueno_app":  # si lo decidió el propio dueño en la app, no hace falta avisarle a él mismo
            avisar.enviar(cfg, f"El admin dejó permitido para siempre algo que pidió {_nombre(p['agente'])}"
                               + (f": {para_que}" if para_que else "") + ". El detalle queda en el registro de permisos.")
    _bitacora(cfg, pedido=pid, estado=p["estado"], por=quien, motivo=motivo)
    resultado = {"una-vez": "aprobado-una-vez: reintenta ahora esa misma acción (vale 60 minutos, un uso)",
                 "siempre": "aprobado-siempre: ya puedes hacer esa acción", "rechazar": f"rechazado: {motivo or 'sin motivo'}"}[opcion]
    acc = p["accion"] if len(p["accion"]) <= 200 else p["accion"][:200] + "… (recortada)"  # 1.2.2: el recorte se marca (id 283)
    from . import decir
    decir.decir(cfg, p["agente"], f"Tu pedido {pid} ({p['herramienta']}: {acc}) quedó {resultado}", "sistema",
                marca=f"[ECO permiso={pid} resultado={opcion}]", espera_s=5)
    return p["estado"]


ORDEN_CHAT = re.compile(r'\A\s*<channel source="plugin:telegram:telegram"([^>]*)>\s*(aprobar|rechazar|s[ií]|no)(?:\s+(P-\d{1,6}))?\s*[.!]?\s*(?:</channel>)?\s*\Z', re.I)


def desde_chat(cfg, agente, mensaje):
    """1.2.1/1.2.2: el dueño contesta "sí" o "no" en el chat del bot por el que le llegó el pedido (normalmente el del admin).
    La identidad es el user_id que pone el plugin de Telegram; el mensaje tiene que ser solo la respuesta, y solo vale si ese bot
    tiene un pedido abierto escalado al dueño. Si hay más de uno, el agente pregunta en palabras cuál. Lo llama el hook
    UserPromptSubmit (eco buscar --pista). Sigue valiendo "aprobar P-n" / "rechazar P-n"."""
    m = ORDEN_CHAT.match(mensaje or "")
    if not m or agente not in cfg.nombres():
        return []
    uid = re.search(r'\buser_id="(\d+)"', m.group(1))
    if not uid or not cfg.dueno.get("telegram_id") or uid.group(1) != str(cfg.dueno["telegram_id"]):
        return []
    orden = "aprobar" if m.group(2).lower() in ("aprobar", "si", "sí") else "rechazar"
    with Estado(cfg) as e:
        abiertos = {k: dict(p) for k, p in e.d["pedidos"].items() if p["estado"] == "abierto" and p.get("escalado")
                    and (p.get("canal_dueno") or p["agente"]) == agente}
    pid = m.group(3).upper() if m.group(3) else None
    if pid and pid not in abiertos:
        return [f"[permiso] {pid} no es un pedido abierto que le llegó al dueño por este chat: no apliqué nada."]
    if not pid:
        if not abiertos:
            return []  # un "sí" o "no" de conversación normal
        if len(abiertos) > 1:
            lista = "; ".join(f"{k} = {p.get('texto_dueno') or p['accion'][:120]}" for k, p in abiertos.items())
            como = ("Cuando conteste, resuélvelo con eco permiso resolver <P-n> una-vez | rechazar." if agente == cfg.coordinador else
                    "Cuando conteste, pásale al admin por SendMessage cuál era y qué dijo.")
            return [f"[permiso] El dueño contestó '{m.group(2)}' pero hay {len(abiertos)} pedidos esperando: {lista}. No apliqué nada. "
                    f"Pregúntale en palabras cuál (por ejemplo: ¿el de X o el de Y?), sin códigos. {como}"]
        pid = next(iter(abiertos))
    try:
        resolver(cfg, pid, "una-vez" if orden == "aprobar" else "rechazar", "decisión del dueño por chat", quien="dueno")
    except (ErrorUso, Negado) as ex:
        return [f"[permiso] No pude aplicar la respuesta del dueño a {pid}: {ex}"]
    que = abiertos[pid].get("texto_dueno") or abiertos[pid]["accion"][:120]
    if orden == "aprobar":
        return [f"[permiso] El dueño autorizó {pid} ({que}). El agente que lo pidió ya fue avisado. "
                "Confírmale en el chat, en palabras simples y sin el código, que quedó autorizado."]
    return [f"[permiso] El dueño no autorizó {pid} ({que}). El agente que lo pidió ya fue avisado. "
            "Confírmale en el chat, en palabras simples y sin el código, que no se hace."]


def mantenimiento(cfg):
    """Lo llama el latido: escala lo que el coordinador no resolvió, vence lo viejo y aplica las órdenes del dueño."""
    ahora = time.time()
    with Estado(cfg) as e:
        abiertos = {k: dict(p) for k, p in e.d["pedidos"].items() if p["estado"] == "abierto"}
        e.d["una_vez"] = {k: v for k, v in e.d["una_vez"].items() if v["vence"] > ahora}
    for pid, p in abiertos.items():
        if ahora - p["creado"] > cfg.perm["vencimiento_h"] * 3600:
            with Estado(cfg) as e:
                e.d["pedidos"][pid].update(estado="vencido", resuelto=ahora)
            _bitacora(cfg, pedido=pid, estado="vencido")
            from . import decir
            decir.decir(cfg, p["agente"], f"Tu pedido {pid} venció sin respuesta. Si todavía lo necesitas, coméntaselo a la persona.", "sistema",
                        marca=f"[ECO permiso={pid} resultado=vencido]", espera_s=5)
        elif p.get("enviado_a") == "coordinador" and not p.get("escalado") and ahora - p["creado"] > cfg.perm["plazo_coordinador_min"] * 60:
            escalar(cfg, pid, p, f"el coordinador no lo resolvió en {cfg.perm['plazo_coordinador_min']} minutos")
        elif p.get("enviado_a") is None and ahora - p["creado"] > 90:
            enviar(cfg, pid)  # el envío aparte no llegó a correr
    otras = []
    for orden, ident in avisar.leer_respuestas(cfg):
        if ident.startswith("P-"):
            try:
                resolver(cfg, ident, "una-vez" if orden == "aprobar" else "rechazar", "decisión del dueño", quien="dueno")
            except (ErrorUso, Negado) as ex:
                avisar.enviar(cfg, f"No pude aplicar '{orden} {ident}': {ex}")
        else:
            otras.append((orden, ident))
    return otras


def main(argv):
    cfg = config.cargar()
    yo = os.environ.get("ECO_AGENTE") or None
    if argv[:1] == ["evaluar"]:
        if "--motor" in argv:  # fase 8: el adaptador indica su motor; para el que no admite "allow", se deja pasar sin salida
            from ..motores import base
            if not base.modulo(argv[argv.index("--motor") + 1]).MOTOR.capacidades().get("sesion_viva", True):
                os.environ["ECO_MOTOR_HOOK"] = "sin-salida"
        return hook(cfg)
    if argv[:1] == ["enviar"] and len(argv) == 2:
        enviar(cfg, argv[1])
        return 0
    if argv[:1] == ["resolver"] and len(argv) >= 3:
        if yo and yo != cfg.coordinador:
            raise Negado("solo el coordinador (o el dueño) resuelve pedidos de permiso")
        est = resolver(cfg, argv[1], argv[2], " ".join(argv[3:]), quien="coordinador" if yo else "dueno")
        print(f"{argv[1]}: {est}")
        return 0
    if argv[:1] == ["escalar"] and len(argv) >= 3:  # 1.2.2: el admin le pasa al dueño lo importante, en palabras simples
        if yo and yo != cfg.coordinador:
            raise Negado("solo el coordinador escala pedidos al dueño")
        with Estado(cfg) as e:
            p = dict(e.d["pedidos"].get(argv[1]) or {})
        if not p or p.get("estado") != "abierto":
            raise ErrorUso(f"no hay un pedido abierto {argv[1]}")
        texto = " ".join(argv[2:])
        if re.search(r"\bP-\d+|/[\w.-]+/", texto):
            raise ErrorUso("el texto para el dueño va en palabras simples: sin códigos de pedido ni rutas")
        escalar(cfg, argv[1], p, "el admin lo escaló", texto)
        print(f"{argv[1]}: escalado al dueño")
        return 0
    if argv[:1] == ["pedir"] and len(argv) >= 3:
        if yo not in cfg.nombres():
            raise ErrorUso("eco permiso pedir lo usa un agente")
        tool, accion = argv[1], " ".join(argv[2:])
        entrada = {"command": accion} if tool == "Bash" else {"file_path": accion}
        print(evaluar(cfg, yo, tool, entrada)[1])
        return 0
    if argv[:1] == ["listar"]:
        with Estado(cfg) as e:
            ped = e.d["pedidos"]
        filas = [(k, p["agente"], p["estado"], p["clase"] or "-", f"{p['herramienta']}: {p['accion'][:70]}") for k, p in ped.items()
                 if (not yo or yo == cfg.coordinador or p["agente"] == yo) and ("--todos" in argv or p["estado"] == "abierto")]
        print(tabla(filas, ("pedido", "agente", "estado", "decide", "acción")) if filas else "sin pedidos abiertos")
        return 0
    print('uso: eco permiso resolver <P-n> una-vez|siempre|rechazar ["motivo"] | escalar <P-n> "texto simple" | listar [--todos] | pedir <herramienta> <acción>', file=sys.stderr)
    return 2
