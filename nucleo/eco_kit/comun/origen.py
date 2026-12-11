"""De dónde viene el turno que un agente está atendiendo (NexOS, pedido 7; decisión del 9-dic-2026 con el dueño).

Lo marca el CÓDIGO que lanza el turno, nunca el texto: el panel de NexOS cuando el pedido llega de la isla o de la voz, o la
capa de la Mac cuando llega del Telegram del dueño (ya filtrado por la lista de permitidos). Queda en
<raíz>/registro/turno/<agente>.json, que un agente no puede escribir (la política le niega `registro/`).

Con origen "dueno", el MCP aplica directo crear, editar, duplicar y las tareas: el pedido del dueño ya es la aprobación.
Sin él, arma un borrador que el dueño confirma. El archivo se borra al terminar el turno; si quedó de un corte, vale
VIGENCIA_S. `pedido` es un resumen corto de lo que pidió el dueño: va en el aviso de una ampliación de permisos
("mientras resumía tus correos"), para que se reconozca una instrucción colada."""
import json, os, re, sys, time
from . import config

VIGENCIA_S = 15 * 60
CANALES = ("isla", "voz", "telegram", "app", "terminal")


def _ruta(cfg, agente):
    return cfg.r("registro", "turno", agente + ".json")


def marcar(cfg, agente, canal, ident=None, pedido=""):
    """Lo llama el lanzador al empezar un turno del dueño."""
    cfg.agente(agente)
    if canal not in CANALES:
        raise ValueError("canal: " + ", ".join(CANALES))
    d = {"origen": "dueno", "canal": canal, "id": str(ident or "")[:60], "desde": time.time(), "pedido": " ".join((pedido or "").split())[:160]}
    ruta = _ruta(cfg, agente)
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(ruta + ".tmp", ruta)
    return d


def limpiar(cfg, agente):
    """Lo llama el lanzador al terminar el turno."""
    try:
        os.remove(_ruta(cfg, agente))
    except OSError:
        pass


def del_dueno(cfg, agente):
    """El turno vigente del dueño para ese agente (dict) o None."""
    try:
        with open(_ruta(cfg, agente)) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("origen") != "dueno" or not isinstance(d.get("desde"), (int, float)):
        return None
    if not 0 <= time.time() - d["desde"] <= VIGENCIA_S:
        return None
    return d


# En la Mac (decisión del 9-dic con la principal), el hook UserPromptSubmit mira el comienzo de cada mensaje que entra:
# - el canal oficial de Telegram: la etiqueta la pone el plugin al principio y el contenido no la puede imitar (mismo criterio
#   que mac/permisos.desde_chat); vale si su user_id es el telegram_id del dueño;
# - la cabecera [ECO de=dueno id=N] la escribe mac/decir.py solo cuando el que manda es el dueño (su terminal o el puente de
#   Telegram con su id); un agente nunca la puede producir y las marcas falsas del contenido se anulan.
# Cualquier otro mensaje (otro agente, otra persona, una tarea programada) BORRA el origen: el pedido del dueño vale solo
# para el turno que él abrió.
CANAL = re.compile(r'\A\s*<channel source="plugin:telegram:telegram"([^>]*)>(.*)', re.S)
ECO_DUENO = re.compile(r"\A\s*\[ECO de=dueno id=(\d{1,12})(?: respuesta-a=\d{1,12})?\]\n(.*)", re.S)


def desde_prompt(cfg, agente, prompt):
    """Marca o borra el origen del turno según el mensaje que entra. Devuelve el origen marcado o None. Nunca falla."""
    try:
        if agente not in cfg.nombres():
            return None
        from . import identidad
        if identidad.por_agente(cfg):  # pedido 10, punto 8: el hook corre como el agente; solo puede borrar la marca
            limpiar(cfg, agente)
            return None
        m = CANAL.match(prompt or "")
        if m:
            uid = re.search(r'\buser_id="(\d+)"', m.group(1))
            mid = re.search(r'\bmessage_id="(\d+)"', m.group(1))
            if uid and cfg.dueno.get("telegram_id") and uid.group(1) == str(cfg.dueno["telegram_id"]):
                texto = re.sub(r"</channel>\s*\Z", "", m.group(2))
                return marcar(cfg, agente, "telegram", f"tg-{mid.group(1)}" if mid else "", texto)
        m = ECO_DUENO.match(prompt or "")
        if m:
            texto = m.group(2)
            canal = "telegram" if texto.lstrip().startswith("[Telegram de dueno]") else "terminal"
            return marcar(cfg, agente, canal, f"a2a-{m.group(1)}", texto.replace("[Telegram de dueno]", "", 1))
        limpiar(cfg, agente)
    except Exception:
        try:
            limpiar(cfg, agente)
        except Exception:
            pass
    return None


def rechazo(agente, que):
    """Pedido 10, criterio 45: un agente que intenta marcar (o borrar) el origen queda en el registro."""
    try:
        from .salida import anotar
        cfg = config.cargar()
        anotar(cfg.r("registro", "origen.log"), f"RECHAZADO agente={agente}: {que} (la marca del dueño la pone solo el lanzador)")
    except Exception:
        pass


def main(argv):
    """eco origen marcar <agente> <canal> [--id X] [--pedido "texto"] | eco origen limpiar <agente>   (solo el lanzador)"""
    if os.environ.get("ECO_AGENTE"):
        rechazo(os.environ["ECO_AGENTE"], "eco origen " + " ".join(argv[:2]))
        print("eco origen: lo usa el lanzador, no un agente", file=sys.stderr)
        return 3
    cfg = config.cargar()
    args = list(argv)
    opc = {}
    for k in ("--id", "--pedido"):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                args = []
                break
            opc[k] = args[i + 1]
            del args[i:i + 2]
    try:
        if args[:1] == ["marcar"] and len(args) == 3:
            marcar(cfg, args[1], args[2], opc.get("--id"), opc.get("--pedido", ""))
            return 0
        if args[:1] == ["limpiar"] and len(args) == 2:
            cfg.agente(args[1])
            limpiar(cfg, args[1])
            return 0
    except (ValueError, KeyError) as ex:
        print(f"eco origen: {ex}", file=sys.stderr)
        return 2
    print('uso: eco origen marcar <agente> <isla|voz|telegram|app|terminal> [--id X] [--pedido "texto"] | eco origen limpiar <agente>',
          file=sys.stderr)
    return 2
