"""Tareas fijas: renglones de registro/tareas-fijas.json que despacha el latido. Sobreviven a /clear, a reinicios
de la sesión y de la Mac, porque no viven en la sesión ni crean tareas de launchd propias.

El cron (5 campos) se interpreta en la zona horaria de la configuración.
"""
import datetime, hashlib, json, os, sys, time
from ..comun import config, avisar
from ..comun.salida import ErrorUso, anotar, tabla
from . import decir

LIMITES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]


def _campo(expr, lo, hi):
    valores = set()
    for parte in expr.split(","):
        paso = 1
        if "/" in parte:
            parte, p = parte.split("/", 1)
            paso = int(p)
        if parte == "*":
            a, b = lo, hi
        elif "-" in parte:
            a, b = (int(x) for x in parte.split("-", 1))
        else:
            a = b = int(parte)
        if not (lo <= a <= b <= hi) or paso < 1:
            raise ValueError(expr)
        valores.update(range(a, b + 1, paso))
    return valores


def parsear(cron):
    campos = cron.split()
    if len(campos) != 5:
        raise ErrorUso("el cron lleva 5 campos: minuto hora día-del-mes mes día-de-la-semana")
    try:
        c = [_campo(x, lo, hi) for x, (lo, hi) in zip(campos, LIMITES)]
    except ValueError as ex:
        raise ErrorUso(f"campo de cron no válido: {ex}")
    c[4] = {0 if d == 7 else d for d in c[4]}
    return c, campos


def toca(cron, dt):
    c, campos = parsear(cron)
    dia_sem = (dt.weekday() + 1) % 7  # domingo = 0
    dia = (dt.day in c[2]) if campos[4] == "*" else (dia_sem in c[4]) if campos[2] == "*" else (dt.day in c[2] or dia_sem in c[4])
    return dt.minute in c[0] and dt.hour in c[1] and dt.month in c[3] and dia


def _ruta(cfg):
    return cfg.r("registro", "tareas-fijas.json")


# fase 11b: las tareas de una plantilla por rubro las escribe el plan en registro/tareas-plantilla.json (así entran al mismo
# plan que los agentes y se van con Deshacer). Aquí aparecen con id "pl-<clave>". Lo que cambia después (parar, la última
# corrida, reasignar, borrar) se guarda en tareas-fijas.json como superposición {"plantilla": true, ...}: la marca "borrada"
# gana mientras exista la base (reaplicar el mismo plan no la revive) y una superposición sin base se descarta.
SUPERPUESTOS = ("parada", "ultima", "agente", "hasta")


def _ruta_plantilla(cfg):
    return cfg.r("registro", "tareas-plantilla.json")


def _base_plantilla(cfg):
    try:
        with open(_ruta_plantilla(cfg)) as f:
            lista = json.load(f)
    except (OSError, ValueError):
        return {}
    res = {}
    for t in lista if isinstance(lista, list) else []:
        if isinstance(t, dict) and t.get("clave") and t.get("agente") and t.get("cron") and t.get("texto"):
            res[f"pl-{t['clave']}"] = {"agente": t["agente"], "cron": t["cron"], "texto": t["texto"], "titulo": t.get("titulo", ""),
                                       "hasta": None, "creada": t.get("creada", ""), "plantilla": True}
    return res


def _crudo(cfg):
    try:
        with open(_ruta(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def leer(cfg):
    d = _crudo(cfg)
    res = {k: v for k, v in d.items() if not (isinstance(v, dict) and v.get("plantilla"))}
    for k, base in _base_plantilla(cfg).items():
        sup = d.get(k) or {}
        if sup.get("borrada"):
            continue
        res[k] = {**base, **{x: sup[x] for x in SUPERPUESTOS if x in sup}}
    return res


def guardar(cfg, d):
    base = _base_plantilla(cfg)
    salida = {k: v for k, v in d.items() if k not in base and not (isinstance(v, dict) and v.get("plantilla"))}
    for k, b in base.items():
        if k in d and any(d[k].get(x) != b.get(x) for x in ("cron", "texto")):
            raise ErrorUso(f"la tarea {k} viene de una plantilla: su cuándo y su texto cambian desde la plantilla, no aquí")
    for k, b in base.items():
        if k in d:
            sup = {x: d[k][x] for x in SUPERPUESTOS if x in d[k] and d[k][x] != b.get(x)}
            if sup:
                salida[k] = {"plantilla": True, **sup}
        else:
            salida[k] = {"plantilla": True, "borrada": True}
    os.makedirs(os.path.dirname(_ruta(cfg)), exist_ok=True)
    with open(_ruta(cfg) + ".tmp", "w") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)
    os.replace(_ruta(cfg) + ".tmp", _ruta(cfg))


def crear(cfg, agente, cron, texto, hasta=None):
    cfg.agente(agente)
    parsear(cron)
    if hasta:
        datetime.date.fromisoformat(hasta)
    d = leer(cfg)
    tid = hashlib.sha256(f"{agente}{cron}{texto}{time.time()}".encode()).hexdigest()[:8]
    d[tid] = {"agente": agente, "cron": cron, "texto": texto, "hasta": hasta, "creada": time.strftime("%Y-%m-%d %H:%M")}
    guardar(cfg, d)
    anotar(cfg.r("registro", "tareas.log"), f"CREADA {tid} para {agente}: {cron} :: {texto[:100]}")
    return tid


def despachar(cfg, desde, hasta_ts):
    """Entrega las tareas que tocaban en (desde, hasta_ts]. Devuelve [(id, resultado)]."""
    d, tz, hechos = leer(cfg), cfg.zoneinfo(), []
    if not d:
        return hechos
    atraso = cfg.mant["atraso_tarea_h"] * 3600
    primero = int(max(desde, hasta_ts - 7 * 24 * 3600) // 60 + 1) * 60
    cambios = False
    for tid, t in list(d.items()):
        minuto = primero
        while minuto <= hasta_ts:
            dt = datetime.datetime.fromtimestamp(minuto, tz)
            if (not t.get("hasta") or dt.date().isoformat() <= t["hasta"]) and toca(t["cron"], dt):
                edad = hasta_ts - minuto
                if edad > atraso:
                    hechos.append((tid, "perdida"))
                    anotar(cfg.r("registro", "tareas.log"), f"PERDIDA {tid}: tocaba {dt:%Y-%m-%d %H:%M} con la Mac apagada")
                    avisar.problema(cfg, f"tarea-perdida-{tid}-{dt:%Y%m%d%H%M}", f"La tarea fija {tid} de {t['agente']} tocaba el {dt:%d-%m %H:%M} y no se entregó: la Mac estaba apagada.")
                else:
                    nota = " (atrasada: tocaba %s)" % dt.strftime("%H:%M") if edad > 150 else ""
                    estado, ident = decir.decir(cfg, t["agente"], t["texto"] + nota, "sistema", marca=f"[ECO tarea={tid}]", espera_s=5)
                    hechos.append((tid, estado))
                    anotar(cfg.r("registro", "tareas.log"), f"DESPACHADA {tid} a {t['agente']}: {estado} (id {ident}){nota}")
                    t["ultima"] = dt.strftime("%Y-%m-%d %H:%M")
                    cambios = True
            minuto += 60
        if t.get("hasta") and datetime.datetime.fromtimestamp(hasta_ts, tz).date().isoformat() > t["hasta"]:
            del d[tid]
            cambios = True
            anotar(cfg.r("registro", "tareas.log"), f"CUMPLIDA {tid}: pasó su fecha final")
    if cambios:
        guardar(cfg, d)
    return hechos


def main(argv):
    cfg = config.cargar()
    yo = os.environ.get("ECO_AGENTE") or None
    area = yo is not None and yo != cfg.coordinador  # 1.2.1: un área crea y borra solo sus propias tareas
    if argv[:1] == ["crear"] and len(argv) >= 4 and area and argv[1] != yo:
        raise ErrorUso(f"solo puedes crear tareas para ti ({yo}); para otro agente, pídeselo por SendMessage")
    if argv[:1] == ["crear"] and len(argv) >= 4:
        hasta = None
        if "--hasta" in argv:
            i = argv.index("--hasta")
            hasta = argv[i + 1]
            del argv[i:i + 2]
        print("tarea creada:", crear(cfg, argv[1], argv[2], " ".join(argv[3:]), hasta))
        return 0
    if argv[:1] == ["listar"]:
        d = leer(cfg)
        filas = [(k, v["agente"], v["cron"], v.get("hasta") or "-", v.get("ultima") or "-", v["texto"][:60]) for k, v in d.items()
                 if len(argv) < 2 or v["agente"] == argv[1]]
        print(tabla(filas, ("id", "agente", "cron", "hasta", "última", "pedido")) if filas else "sin tareas fijas")
        return 0
    if argv[:1] == ["borrar"] and len(argv) == 2:
        d = leer(cfg)
        if argv[1] not in d:
            raise ErrorUso("no existe esa tarea")
        if area and d[argv[1]].get("agente") != yo:
            raise ErrorUso("esa tarea es de otro agente: solo puedes borrar las tuyas")
        del d[argv[1]]
        guardar(cfg, d)
        print("borrada")
        return 0
    print('uso: eco tarea crear <agente> "<cron>" "<pedido>" [--hasta AAAA-MM-DD] | listar [agente] | borrar <id>', file=sys.stderr)
    return 2
