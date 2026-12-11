"""El hilo entre motores (NexOS, pedido 3; para la app, el "plan B, el otro motor").

El hilo es del equipo, no del motor: después de cada pedido se anota el turno (pedido, respuesta, pasos y qué motor lo atendió).
Cuando entra otro motor, `armar` le da un bloque de relevo para poner delante del primer pedido:
aviso de 1 línea, el handoff si es reciente (10 KB), los últimos 6 turnos textuales (400 caracteres por parte, o solo los que ese
motor no vio), el estado vigente (lo amarillo y lo rojo) y hasta 4 punteros.

- Sin resumen hecho por un modelo por defecto: el motor que sale suele irse sin cupo. Si quien llama pasa `resumir` (el modelo
  local), resume lo anterior a esos 6 turnos en 150 palabras; si falla o no está, van solo los turnos.
- Mientras no cambia el motor, no hay relevo (`armar` devuelve None): cero costo.
- Cuándo se cambia lo decide quien llama, con las reglas de `cambio_cuenta`: entre turnos, nunca a mitad de una acción.

Registro: <raíz>/registro/turnos/<agente>.jsonl (fuera de conversaciones/, para que el buscador no lo indexe dos veces).
El texto legible de cada turno va además a conversaciones/ con `conversaciones.anotar`, si están activas."""
import json, os, re, sys, time
from . import config, conversaciones, estado, handoff

TURNOS_MAX, PARTE_MAX, PUNTEROS_MAX, RESUMEN_PALABRAS = 6, 400, 4, 150
# Historial (sección Conversaciones de la app): TODO pedido queda anotado, también el que falló, pidió permiso o recibió
# "Ahora no", con su canal y su estado. Campos opcionales: un turno viejo (sin ellos) es "hecho" y de canal desconocido.
CANALES = ("isla", "telegram", "app", "voz", "terminal", "agente")   # "agente": lo que se pidieron entre agentes
ESTADOS = ("hecho", "fallo", "pide_permiso", "ahora_no", "cancelado")
RE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
MOTOR = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")


def _ruta(cfg, agente):
    return cfg.r("registro", "turnos", agente + ".jsonl")


def _corto(t, n=PARTE_MAX):
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _validar(cfg, agente, motor):
    if agente not in cfg.nombres():
        raise ValueError("agente desconocido")
    if not isinstance(motor, str) or not MOTOR.match(motor):
        raise ValueError("motor inválido")


def turnos(cfg, agente):
    """Todos los turnos del agente, en orden. Ignora líneas rotas (un corte a mitad de escritura no rompe el hilo)."""
    res = []
    try:
        with open(_ruta(cfg, agente), errors="ignore") as f:
            for linea in f:
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(d, dict) and isinstance(d.get("n"), int):
                    res.append(d)
    except OSError:
        pass
    return res


CONTEXTO = re.compile(r"^\s*\[(m[aá]quina|equipo|cerebro)\][^\n]*(\n[ \t]+[^\n]*)*\n?", re.M | re.I)


def anotar_turno(cfg, agente, motor, pedido, respuesta, pasos=None, cuando=None, canal=None, estado="hecho", id_=None, error=None,
                 inicio=None, maquina=False):
    """Anota un pedido y devuelve su número. `pasos`: lista de textos de una línea (lo que hizo el agente).
    Historial: `canal` (isla, telegram, app, voz, terminal), `estado` (hecho, fallo, pide_permiso, ahora_no, cancelado),
    `id_` (el del pedido en quien lo atendió: si el mismo pedido cambia de estado, se anota otra línea con el mismo id y vale
    la última), `error` (texto corto, si falló) e `inicio` (cuándo empezó). Un pedido sin motor (directo) va con motor
    "directo"."""
    _validar(cfg, agente, motor)
    # los renglones de contexto ([máquina], [equipo], [cerebro]) no son lo que pidió la persona: no se guardan
    pedido = CONTEXTO.sub("", pedido or "").strip()
    if canal is not None and canal not in CANALES:
        raise ValueError("canal: isla, telegram, app, voz, terminal o agente")
    if estado not in ESTADOS:
        raise ValueError("estado: hecho, fallo, pide_permiso, ahora_no o cancelado")
    if id_ is not None and not (isinstance(id_, str) and RE_ID.match(id_)):
        raise ValueError("id inválido")
    previos = turnos(cfg, agente)
    n = (previos[-1]["n"] if previos else 0) + 1
    cuando = cuando or time.time()
    d = {"n": n, "motor": motor, "cuando": round(cuando, 3), "pedido": _corto(pedido, 4000), "respuesta": _corto(respuesta, 4000),
         "pasos": [_corto(p, 200) for p in (pasos or [])][:20]}
    if canal:
        d["canal"] = canal
    if estado != "hecho":
        d["estado"] = estado
    if id_:
        d["id"] = id_
    if error:
        d["error"] = _corto(error, 300)
    if isinstance(inicio, (int, float)) and not isinstance(inicio, bool) and 0 < inicio <= cuando:
        d["inicio"] = round(inicio, 3)
    if maquina:            # auditoría final, A2: contestó con la bitácora del equipo
        d["maquina"] = True
    ruta = _ruta(cfg, agente)
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
    _novedad_equipo(cfg, agente, estado, pedido, cuando)
    if estado == "hecho" and (maquina or conversaciones.activas(cfg)):
        # lo que contestó con la bitácora queda para Nexo (fuente "maquina": coordinador y auditor), no en las conversaciones
        base = None
        if maquina:
            from . import maquina as maq
            base = maq.carpeta_conversaciones(cfg)
        conversaciones.anotar(cfg, agente, "dueño", pedido, cuando, base=base)
        cola = (" Pasos: " + "; ".join(d["pasos"])) if d["pasos"] else ""
        conversaciones.anotar(cfg, agente, f"{agente} ({motor}, turno {n})", respuesta + cola, cuando, base=base)
    return n


NOVEDAD = {"hecho": "termino", "pide_permiso": "espera", "fallo": "fallo"}


def _novedad_equipo(cfg, agente, estado, pedido, cuando):
    """Conciencia de la máquina: lo que terminó, espera o falló otro agente queda para Nexo (solo en NexOS, con la isla).
    Nunca rompe el turno."""
    if agente == cfg.coordinador or estado not in NOVEDAD:
        return
    try:
        from . import capacidades, maquina
        if capacidades.hay_isla(cfg):
            maquina.novedad_equipo(cfg, agente, NOVEDAD[estado], pedido, cuando)
    except Exception:      # noqa: BLE001
        pass


def ultimo_visto(cfg, agente, motor):
    """El número del último turno que atendió ese motor (0 si nunca participó)."""
    return max((t["n"] for t in turnos(cfg, agente) if t.get("motor") == motor), default=0)


def _estado(cfg):
    b = estado.bloque(cfg)
    return "\n".join(l for l in b.splitlines() if l not in (estado.INI, estado.FIN) and not l.startswith("## "))


PLANTILLA_HANDOFF = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                 "plantillas", "memoria", "handoff_latest.md")
MARCA_PLANTILLA = "todavía no hay trabajo previo"


def es_de_plantilla(txt):
    """True si el handoff es el que dejó la instalación (nunca se guardó uno real): no aporta nada al relevo."""
    try:
        if " ".join(txt.split()) == " ".join(open(PLANTILLA_HANDOFF, errors="ignore").read().split()):
            return True
    except OSError:
        pass
    return MARCA_PLANTILLA in txt.split("\n---", 1)[0]


def _handoff(cfg, agente, desde=0):
    """El handoff si es reciente (48 h), si no es el de la plantilla y, para un motor que vuelve, solo si cambió después de su último turno.
    Sin el frontmatter y con los títulos un nivel más abajo, para que no se mezclen con los del relevo."""
    h = handoff.antiguedad_h(cfg, agente)
    if h is None or h > handoff.VIEJO_H:
        return None
    try:
        if os.path.getmtime(handoff.ruta(cfg, agente)) <= desde:
            return None
        txt = open(handoff.ruta(cfg, agente), errors="ignore").read()[: handoff.MAX_KB * 1024]
    except OSError:
        return None
    if es_de_plantilla(txt):
        return None
    if txt.startswith("---\n") and "\n---" in txt[4:]:
        txt = txt[4:].split("\n---", 1)[1]
    return re.sub(r"^(#{1,5}) ", r"#\1 ", txt, flags=re.M).strip() or None


def armar(cfg, agente, motor, visto=None, punteros=None, resumir=None):
    """El texto del relevo para el motor que entra, o None si no hace falta (hilo vacío, o el último turno ya fue de ese motor).

    visto: el último turno que ese motor vio (por defecto, el último que atendió según el registro).
    punteros: los del recordatorio automático, [(ruta, pedazo)] o textos; se usan hasta 4.
    resumir: función opcional (texto -> texto) del modelo local para lo anterior a los 6 turnos; solo con un motor nuevo."""
    _validar(cfg, agente, motor)
    # el relevo, solo con lo que se respondió; lo "directo" (sin motor: "subí el volumen") no es un cambio de motor ni va en el
    # relevo: si contara, el próximo pedido al motor de siempre armaría un relevo entero sin necesidad
    todos = [t for t in turnos(cfg, agente) if t.get("estado", "hecho") == "hecho" and t.get("motor") != "directo"]
    if not todos or todos[-1].get("motor") == motor:
        return None
    if visto is None:
        visto = ultimo_visto(cfg, agente, motor)
    nuevos = [t for t in todos if t["n"] > visto]
    if not nuevos:
        return None
    mostrar, antes = nuevos[-TURNOS_MAX:], nuevos[:-TURNOS_MAX]
    otros = []
    for t in reversed(nuevos):
        if t["motor"] != motor and t["motor"] not in otros:
            otros.append(t["motor"])
    de = " y ".join(otros[:2]) or "otro motor"
    if visto:
        partes = [f"[Relevo] Vuelves a esta conversación: desde tu último turno ({visto}) siguió {de}. Estos son los turnos que no viste."]
    else:
        partes = [f"[Relevo] Sigues una conversación que venía con otro motor ({de}). Mismo agente, misma memoria: retoma desde aquí."]
    desde = max((t.get("cuando", 0) for t in todos if t["n"] == visto), default=0)
    h = _handoff(cfg, agente, desde)
    if h:
        partes.append("## Handoff\n" + h)
    if antes and resumir and not visto:
        texto = "\n".join(f"Pedido: {t['pedido']}\nRespuesta: {t['respuesta']}" for t in antes)
        try:
            r = " ".join(str(resumir(texto) or "").split()[:RESUMEN_PALABRAS])
        except Exception:
            r = ""
        if r:
            partes.append(f"## Antes (resumen de {len(antes)} turnos)\n{r}")
    elif antes:
        partes.append(f"(Hay {len(antes)} turnos anteriores que no van acá; se pueden buscar en las conversaciones.)")
    bloques = []
    for t in mostrar:
        lin = [f"### Turno {t['n']} ({t['motor']}, {time.strftime('%Y-%m-%d %H:%M', time.localtime(t.get('cuando', 0)))})",
               "Pedido: " + _corto(t["pedido"]), "Respuesta: " + _corto(t["respuesta"])]
        if t.get("pasos"):
            lin.append("Pasos: " + _corto("; ".join(t["pasos"])))
        bloques.append("\n".join(lin))
    partes.append(f"## Últimos turnos ({len(mostrar)})\n" + "\n\n".join(bloques))
    partes.append("## Estado vigente\n" + _estado(cfg))
    ps = []
    for p in (punteros or [])[:PUNTEROS_MAX]:
        ps.append(f"- {p[0]}: {_corto(p[1], 200)}" if isinstance(p, (list, tuple)) and len(p) == 2 else f"- {_corto(str(p), 240)}")
    if ps:
        partes.append("## Punteros\n" + "\n".join(ps))
    return "\n\n".join(partes) + "\n"


def main(argv):
    """eco relevo armar <agente> <motor> [--visto N]   |   eco relevo turno <agente> <motor>  (JSON por stdin: pedido, respuesta, pasos)"""
    cfg = config.cargar()
    try:
        if argv[:1] == ["armar"] and len(argv) in (3, 5):
            visto = None
            if len(argv) == 5:
                if argv[3] != "--visto" or not argv[4].isdigit():
                    raise ValueError("uso")
                visto = int(argv[4])
            t = armar(cfg, argv[1], argv[2], visto)
            if t:
                sys.stdout.write(t)
            return 0
        if argv[:1] == ["turno"] and len(argv) == 3:
            d = json.loads(sys.stdin.read() or "{}")
            if not isinstance(d, dict) or not isinstance(d.get("pedido"), str) or not isinstance(d.get("respuesta", ""), str):
                raise ValueError("el JSON lleva pedido (texto) y respuesta (texto; vacía si no terminó)")
            print(anotar_turno(cfg, argv[1], argv[2], d["pedido"], d.get("respuesta", ""), d.get("pasos") if isinstance(d.get("pasos"), list) else None,
                               canal=d.get("canal"), estado=d.get("estado", "hecho"), id_=d.get("id"), error=d.get("error"),
                               inicio=d.get("inicio"), maquina=d.get("maquina") is True))
            return 0
    except ValueError as ex:
        if str(ex) != "uso":
            print(f"eco relevo: {ex}", file=sys.stderr)
            return 2
    print("uso: eco relevo armar <agente> <motor> [--visto N] | eco relevo turno <agente> <motor> < turno.json", file=sys.stderr)
    return 2
