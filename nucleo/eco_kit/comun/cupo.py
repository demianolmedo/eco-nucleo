"""Medidor de cupo por cuenta (fase 8b, PLAN 2.8) y avisos al 80 % y al 90 %, una vez cada uno por ventana.

- Suscripción cuyo motor informa el cupo (Claude Code, a su línea de estado): lee registro/cupo/<cuenta>.json, que deja el script de la línea de estado (motores/linea_estado.py)
  con lo que el propio motor informa. Una ventana cuyo `resets_at` ya pasó se da por renovada (el motor la deja de mandar).
- Cuenta sin lectura (ChatGPT en Codex, sin S14 confirmado): sin porcentaje. Se sabe que se agotó cuando un turno falla por cupo
  (el motor dice "sin-cupo"). Nunca se inventa un número.
- Clave de API: gasto ESTIMADO por turno con el precio por millón de tokens que ponga el usuario (`cuentas[].precio_por_millon`)
  contra su tope mensual (`tope_mensual`). Sin precio, sin estimación.
Nunca se lee el cupo llamando a un servicio no documentado ni usando el token por fuera del motor.
"""
import json, os, time

UMBRAL_POR_DEFECTO = 90
AVISOS = (80, 90)


def umbral(cfg):
    u = (cfg.d.get("cupo") or {}).get("umbral", UMBRAL_POR_DEFECTO)
    return u if isinstance(u, (int, float)) and 50 <= u <= 100 else UMBRAL_POR_DEFECTO


def _leer_archivo(cfg, cuenta):
    try:
        with open(cfg.r("registro", "cupo", f"{cuenta}.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def tipo_de(cfg, cuenta):
    return next((c["tipo"] for c in cfg.cuentas if c["id"] == cuenta), None)


def medir(cfg, cuenta, ahora=None, agotada=False):
    """{"cuenta", "medido", "ventanas": {five_hour|seven_day: {pct, renueva}}, "pct": máximo vigente o None, "renueva": cuándo
    baja el máximo, "estimado": bool, "agotada": bool}."""
    ahora = ahora or time.time()
    tipo = tipo_de(cfg, cuenta)
    res = {"cuenta": cuenta, "tipo": tipo, "medido": False, "ventanas": {}, "pct": None, "renueva": None, "estimado": False, "agotada": bool(agotada)}
    from . import cuentas
    if cuentas.es_suscripcion(tipo):  # solo hay archivo si el motor informa el cupo a la línea de estado (hoy, Claude Code)
        d = _leer_archivo(cfg, cuenta)
        if d:
            for v, w in (d.get("ventanas") or {}).items():
                vigente = w["resets_at"] > ahora
                res["ventanas"][v] = {"pct": w["used_percentage"] if vigente else 0.0, "renueva": w["resets_at"], "renovada": not vigente}
            if res["ventanas"]:
                res["medido"] = True
                v_max = max(res["ventanas"].values(), key=lambda w: w["pct"])
                res["pct"], res["renueva"] = v_max["pct"], v_max["renueva"]
    elif cuentas.es_clave(tipo):
        c = next(c for c in cfg.cuentas if c["id"] == cuenta)
        precio, tope = c.get("precio_por_millon"), c.get("tope_mensual")
        gasto = _gasto_estimado(cfg, cuenta, precio, ahora) if precio else None
        if gasto is not None and tope:
            res.update(medido=True, estimado=True, gasto=round(gasto, 2), tope=tope, pct=min(100.0, 100.0 * gasto / tope))
    if res["agotada"]:
        res["pct"] = 100.0 if res["pct"] is None else max(res["pct"], 100.0)
    return res


def _gasto_estimado(cfg, cuenta, precio, ahora):
    """Tokens informados por el motor en los turnos de este mes (registro/cupo/<cuenta>.uso.jsonl) por el precio del usuario."""
    mes = time.strftime("%Y-%m", time.localtime(ahora))
    tot = 0
    try:
        for l in open(cfg.r("registro", "cupo", f"{cuenta}.uso.jsonl")):
            d = json.loads(l)
            if time.strftime("%Y-%m", time.localtime(d["t"])) == mes:
                tot += d.get("tokens", 0)
    except (OSError, ValueError):
        return 0.0
    return tot / 1e6 * float(precio)


def anotar_uso(cfg, cuenta, tokens, ahora=None):
    os.makedirs(cfg.r("registro", "cupo"), mode=0o700, exist_ok=True)
    with open(cfg.r("registro", "cupo", f"{cuenta}.uso.jsonl"), "a") as f:
        f.write(json.dumps({"t": ahora or time.time(), "tokens": int(tokens)}) + "\n")


def _agotadas_ruta(cfg):
    return cfg.r("registro", "cupo", "agotadas.json")


REINTENTO_S = 3600   # sin hora de renovación en el error: se vuelve a probar la cuenta al cabo de una hora


def marcar_agotada(cfg, cuenta, renueva=None, ahora=None):
    """Un turno falló por cupo (Codex: turn.failed; Claude: el aviso de límite). Queda agotada hasta `renueva` o una hora."""
    ahora = ahora or time.time()
    try:
        d = json.load(open(_agotadas_ruta(cfg)))
    except (OSError, ValueError):
        d = {}
    d[cuenta] = {"desde": ahora, "hasta": renueva or ahora + REINTENTO_S, "con_hora": bool(renueva)}
    os.makedirs(os.path.dirname(_agotadas_ruta(cfg)), mode=0o700, exist_ok=True)
    with open(_agotadas_ruta(cfg) + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(_agotadas_ruta(cfg) + ".tmp", _agotadas_ruta(cfg))


def hasta_agotada(cfg, cuenta):
    try:
        return (json.load(open(_agotadas_ruta(cfg))).get(cuenta) or {}).get("hasta")
    except (OSError, ValueError):
        return None


def agotada(cfg, cuenta, ahora=None):
    try:
        d = json.load(open(_agotadas_ruta(cfg))).get(cuenta)
    except (OSError, ValueError):
        return False
    return bool(d) and d["hasta"] > (ahora or time.time())


def _avisos_ruta(cfg):
    return cfg.r("registro", "cupo", "avisos.json")


def avisar_umbral(cfg, m, enviar=None):
    """Avisos al 80 % y al 90 %, una vez cada uno por ventana (la ventana se reconoce por su `renueva`). Devuelve los enviados."""
    from . import avisar, actividad
    enviar = enviar or (lambda t: avisar.enviar(cfg, t))
    if not m["medido"] or m["pct"] is None:
        return []
    try:
        hechos = json.load(open(_avisos_ruta(cfg)))
    except (OSError, ValueError):
        hechos = {}
    enviados = []
    for nivel in AVISOS:
        clave = f"{m['cuenta']}:{nivel}:{m['renueva']}"
        if m["pct"] >= nivel and clave not in hechos:
            cuando = time.strftime("%d-%m %H:%M", time.localtime(m["renueva"])) if m.get("renueva") else "sin fecha"
            t = (f"La cuenta {m['cuenta']} va por el {m['pct']:.0f} % de su cupo" + (" (estimado)" if m.get("estimado") else "") +
                 f". Se renueva el {cuando}.")
            enviar(t)
            actividad.anotar(cfg, "sistema", f"Cupo: {t}", tipo="aviso")
            hechos[clave] = time.time()
            enviados.append(nivel)
    os.makedirs(os.path.dirname(_avisos_ruta(cfg)), mode=0o700, exist_ok=True)
    with open(_avisos_ruta(cfg) + ".tmp", "w") as f:
        json.dump(hechos, f)
    os.replace(_avisos_ruta(cfg) + ".tmp", _avisos_ruta(cfg))
    return enviados


def main(argv):
    if argv[:1] == ["linea"]:
        from ..motores import linea_estado
        return linea_estado.main(argv[1:])
    from . import config
    cfg = config.cargar()
    for c in cfg.cuentas:
        m = medir(cfg, c["id"])
        pct = "sin lectura" if m["pct"] is None else "%.0f %%" % m["pct"]
        print(f"{c['id']:20} {pct}" + (" (estimado)" if m["estimado"] else ""))
    return 0
