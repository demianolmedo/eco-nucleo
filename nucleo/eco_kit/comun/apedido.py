"""Agentes "a pedido" (NexOS, pedido 6 de la sección 10g): sin un proceso vivo por agente. Los turnos los corre un lanzador
de afuera (en NexOS, el panel), que toma los mensajes de la cola (`eco decir --cola` / `--entregado`, modo "entrega": "cola")
y avisa cuándo empieza y termina cada turno con `eco turno empezar|terminar <agente>`.

Se activa con la implementación de sesiones "apedido" (ECO_SESIONES=apedido, comun/sesiones_apedido.py). Entonces:
- el estado de cada agente sale de aquí, no de una sesión: "pausa" si está pausado; "pide-permiso" si algo suyo espera el OK
  del dueño; "trabajando" si tiene un turno en curso; "sin-conexion" si el panel dice que la conexión no anda; "esperando" si
  tiene algo en su cola; "listo" si no tiene nada (ecosistema isla y app, fase 1; antes era "dormido");
- decir deja todo en la cola (mac/decir.modo_cola) y el latido no abre ni vigila sesiones;
- Pausar deja la cola quieta: `eco decir --cola` no le muestra nada al lanzador y `eco turno empezar` se niega. Lo que
  llega mientras tanto se guarda; al Reanudar vuelve a aparecer en orden.

Un turno marcado y nunca terminado no queda "trabajando" para siempre: si el lanzador dio su pid y ese proceso ya no está,
o si pasó el tope (`apedido.tope_turno_min`, 60 por defecto), el turno se da por terminado.
Este archivo no importa nada de eco_kit.mac (frontera de comun/): la cola se lee directo de registro/cola/<agente>/.
"""
import json, os, re, sys, time
from . import config, identidad
from .salida import Negado, ErrorUso, anotar

NOMBRE_SESIONES = "apedido"
TOPE_TURNO_MIN = 60


def activo():
    from . import sesiones
    try:
        return sesiones.nombre() == NOMBRE_SESIONES
    except RuntimeError:
        return False


def _ruta(cfg, n):
    return cfg.r("registro", "apedido", f"{n}.json")


def _leer(cfg, n):
    try:
        with open(_ruta(cfg, n)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, n, d):
    ruta = _ruta(cfg, n)
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(d, f)
    os.replace(ruta + ".tmp", ruta)


def _vivo(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except (PermissionError, OSError, ValueError, TypeError):
        return True  # existe pero es de otro usuario, o no se puede saber: no se da por muerto


def tope_s(cfg):
    return float(((cfg.d.get("apedido") or {}).get("tope_turno_min")) or TOPE_TURNO_MIN) * 60


def en_turno(cfg, n, ahora=None):
    """True si el agente tiene un turno en curso (y no quedó colgado: pid muerto o pasado el tope)."""
    t = _leer(cfg, n).get("turno")
    if not t:
        return False
    if t.get("pid") and not _vivo(t["pid"]):
        return False
    return (ahora or time.time()) - float(t.get("desde", 0)) <= tope_s(cfg)


def ultima(cfg, n):
    """Cuándo terminó su último turno (epoch) o None."""
    return _leer(cfg, n).get("ultimo_fin")


def pendientes(cfg, n):
    """Cuántos mensajes tiene en su cola (registro/cola/<n>/, los deja mac/decir.py en el modo cola)."""
    d = identidad.dir_cola(cfg, n)
    try:
        return sum(1 for a in os.listdir(d) if re.fullmatch(r"[0-9]{8}\.json", a))
    except OSError:
        return 0


def estado(cfg, n, ahora=None, panel=False, ok=None):
    """El estado del agente para el mapa y la ficha, o None si no se usa el modo a pedido.

    Ecosistema isla y app, fase 1: a pedido nadie queda prendido, así que un agente sin turno no está "dormido" sino "listo"
    (tiene una conexión que anda y no hace nada). En orden: "pausa"; "pide-permiso" (algo suyo espera el OK del dueño: un
    pedido abierto del núcleo o una tarjeta de la isla); "trabajando" (turno en curso); "sin-conexion" (el panel informa que
    la conexión que usan los pedidos no anda); "esperando" (mensajes en su cola); "listo".
    Sin el archivo del panel no se sabe si la conexión anda: se da por buena (no se asusta con un "sin conexión" que no se midió).
    `panel` y `ok` dejan pasar lo ya leído cuando se pide el estado de todo el equipo."""
    if not activo():
        return None
    from . import conexiones
    if cfg.agente(n).get("pausado"):
        return "pausa"
    if panel is False:
        panel = conexiones.leer(cfg)
    if n in (conexiones.esperando_ok(cfg, panel) if ok is None else ok):
        return "pide-permiso"
    if en_turno(cfg, n, ahora):
        return "trabajando"
    if conexiones.anda(panel) is False:
        return "sin-conexion"
    return "esperando" if pendientes(cfg, n) else "listo"


ESTADOS_RESUMEN = ("pide-permiso", "sin-conexion", "trabajando", "esperando", "listo", "pausa")


def resumen(estados):
    """Para el encabezado de Equipo: {total, <estado>: cuántos}. Lo que necesita al dueño va primero en ESTADOS_RESUMEN."""
    res = {"total": len(estados)}
    for e in ESTADOS_RESUMEN:
        res[e] = sum(1 for x in estados if x == e)
    return res


def empezar(cfg, n, pid=None, ahora=None):
    cfg.agente(n)
    if cfg.agente(n).get("pausado"):
        raise Negado(f"{n} está en pausa: no se le dan turnos hasta que lo reanudes")
    if pid is not None and not re.fullmatch(r"[0-9]{1,10}", str(pid)):
        raise ErrorUso("--pid es un número")
    d = _leer(cfg, n)
    d["turno"] = {"desde": ahora or time.time(), **({"pid": int(pid)} if pid is not None else {})}
    _guardar(cfg, n, d)
    anotar(cfg.r("registro", "apedido.log"), f"TURNO empieza agente={n}" + (f" pid={pid}" if pid is not None else ""))
    marcar_ocupado(cfg)


def marcar_ocupado(cfg, forzar=False):
    """Pedido 10: registro/ocupado (buscador.ocupado) lo toca quien atiende pedidos, para que el índice en tandas no compita
    con un turno. En el modo por agente solo el núcleo escribe registro/: lo hace `eco turno empezar` (y `eco turno ocupado`
    para lo que el lanzador atiende fuera de un turno), que el lanzador pide por el socket."""
    ruta = cfg.r("registro", "ocupado")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "a"):
        pass
    os.utime(ruta, None)


def soltar_ocupado(cfg, forzar=False):
    """Lo borra si ya no queda ningún turno abierto (también con `eco turno libre`: mientras haya turnos, sigue ocupado)."""
    if en_turno_todos(cfg):
        return False
    try:
        os.remove(cfg.r("registro", "ocupado"))
    except OSError:
        pass
    return True


def terminar(cfg, n, ahora=None):
    cfg.agente(n)
    d = _leer(cfg, n)
    habia = bool(d.pop("turno", None))
    d["ultimo_fin"] = ahora or time.time()
    _guardar(cfg, n, d)
    anotar(cfg.r("registro", "apedido.log"), f"TURNO termina agente={n}" + ("" if habia else " (no había turno marcado)"))
    soltar_ocupado(cfg)
    return habia


def en_turno_todos(cfg):
    return [n for n in cfg.nombres() if en_turno(cfg, n)]


def _opciones(args, nombres):
    """Saca --x valor de args. None si falta un valor."""
    opc = {}
    for k in nombres:
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                return None
            opc[k] = args[i + 1]
            del args[i:i + 2]
    return opc


def main(argv):
    """eco turno empezar <agente> [--pid N] [--dueno <canal> [--id X] [--pedido "texto"]] | terminar <agente> |
    estado [<agente>] [--json]. Solo el lanzador, no un agente.
    --dueno (pedido 7): el turno es un pedido del dueño por ese canal; se marca DESPUÉS de empezar (si empezar falla, por
    ejemplo por la pausa, no queda ni turno ni origen) y `terminar` lo borra (comun/origen.py)."""
    from . import origen
    cfg = config.cargar()
    if os.environ.get("ECO_AGENTE"):
        origen.rechazo(os.environ["ECO_AGENTE"], "eco turno " + " ".join(argv[:2]) + (" --dueno" if "--dueno" in argv else ""))
        raise Negado("los turnos los marca el lanzador, no un agente")
    args = list(argv)
    opc = _opciones(args, ("--pid", "--dueno", "--id", "--pedido"))
    if opc is not None and args[:1] == ["empezar"] and len(args) == 2 and (("--id" not in opc and "--pedido" not in opc) or "--dueno" in opc):
        if opc.get("--dueno") is not None and opc["--dueno"] not in origen.CANALES:
            raise ErrorUso("--dueno: " + ", ".join(origen.CANALES))
        empezar(cfg, args[1], opc.get("--pid"))
        if "--dueno" in opc:
            origen.marcar(cfg, args[1], opc["--dueno"], opc.get("--id"), opc.get("--pedido", ""))
        print(f"turno de {args[1]}: empezó" + (f" (pedido del dueño por {opc['--dueno']})" if "--dueno" in opc else ""))
        return 0
    if opc == {} and args[:1] == ["terminar"] and len(args) == 2:
        terminar(cfg, args[1])
        origen.limpiar(cfg, args[1])
        print(f"turno de {args[1]}: terminó")
        return 0
    if argv[:1] == ["estado"] and len(argv) <= 3:
        resto = argv[1:]
        como_json = "--json" in resto
        nombres = [x for x in resto if x != "--json"] or cfg.nombres()
        est = {n: {"estado": estado(cfg, n) or "sin-modo-a-pedido", "en_cola": pendientes(cfg, n)} for n in nombres}
        if como_json:
            print(json.dumps(est, ensure_ascii=False))
        else:
            for n, e in est.items():
                print(f"{n}\t{e['estado']}\ten cola: {e['en_cola']}")
        return 0
    if argv in (["ocupado"], ["libre"]):  # pedido 10: el lanzador marca un pedido en curso fuera de un turno (su propio motor)
        (marcar_ocupado if argv[0] == "ocupado" else soltar_ocupado)(cfg, forzar=True)
        print("ocupado: el índice en tandas espera" if argv[0] == "ocupado" else "libre")
        return 0
    print("uso: eco turno empezar <agente> [--pid N] [--dueno <canal> [--id X] [--pedido \"texto\"]] | eco turno terminar <agente> | "
          "eco turno estado [<agente>] [--json] | eco turno ocupado | eco turno libre"
          "   (solo el lanzador; con ECO_SESIONES=apedido)", file=sys.stderr)
    return 2
