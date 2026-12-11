"""Cambio de cuenta automático y vuelta a la principal (fase 8b, PLAN 2.8). Lo corre el latido cada minuto y el motor al
terminar cada turno.

Reglas (todas con prueba en test_cambio_cuenta.py):
1. Entre turnos, nunca a mitad de una tarea: si el agente está trabajando, se espera a que termine el turno.
2. Umbral ajustable (`cupo.umbral`), 90 % por defecto.
3. Al cruzarlo se cambia enseguida, con un handoff corto (guardar también gasta de la cuenta que se acaba).
4. Mismo rol y misma memoria: el agente es el mismo, solo cambia la cuenta con la que corre; recibe su handoff al despertar.
5. Vuelve sola a la principal cuando esa se renueva.
6. Cada cambio y cada vuelta van a Actividad (tipo "cambio-cuenta") y por Telegram, con el motivo y hasta cuándo.
7. Si ninguna cuenta del orden tiene cupo, el agente queda "Sin cupo" y se avisa una vez.
8. Plan B, el otro motor: el orden puede seguir en una cuenta de otro motor con adaptador. El agente se duerme en el suyo (con
   su handoff) y despierta en el otro con el perfil y las instrucciones de ese motor; la memoria es la misma carpeta
   (motores/base.memoria_comun). motores/base.de devuelve el motor de la cuenta activa.
"""
import json, os, time
from . import cupo, cuentas

PEDIDO_CORTO = ("[ECO cuenta] Tu cuenta llegó a su límite y vas a seguir con otra. Guarda YA un handoff CORTO (5 líneas: qué "
                "hacías, qué sigue, archivos) con la skill guardar-handoff y no empieces nada nuevo. Responde LISTO.")
ESPERA_HANDOFF_S = 120


def _sin_cupo_ruta(cfg):
    return cfg.r("registro", "cuentas", "sin-cupo.json")


def _leer(ruta):
    try:
        return json.load(open(ruta))
    except (OSError, ValueError):
        return {}


def _escribir(ruta, d):
    os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
    with open(ruta + ".tmp", "w") as f:
        json.dump(d, f)
    os.replace(ruta + ".tmp", ruta)


def con_cupo(cfg, cuenta, ahora):
    m = cupo.medir(cfg, cuenta, ahora, agotada=cupo.agotada(cfg, cuenta, ahora))
    return not m["agotada"] and (m["pct"] is None or m["pct"] < cupo.umbral(cfg)), m


def _cuando(t):
    return time.strftime("%d-%m %H:%M", time.localtime(t)) if t else "sin fecha conocida"


def _avisar(cfg, n, texto, enviar):
    from . import actividad, avisar
    actividad.anotar(cfg, "sistema", texto, para=n, tipo="cambio-cuenta")
    (enviar or (lambda t: avisar.enviar(cfg, t)))(texto)


def decidir(cfg, n, ahora=None):
    """Qué toca, sin hacer nada: ("quedarse"|"cambiar"|"volver"|"sin-cupo", (cuenta, modelo)|None, medición de la actual)."""
    ahora = ahora or time.time()
    o = cuentas.orden(cfg, n)
    if len(o) == 0:
        return "quedarse", None, None
    if (cfg.d.get("cupo") or {}).get("automatico", True) is False:
        # "Cambio automático: Apagado": nunca cambia sola. Si la cuenta en uso se agota, queda Sin cupo y se avisa una vez.
        c = cuentas.activa(cfg, n)[0]
        m = cupo.medir(cfg, c, ahora, agotada=cupo.agotada(cfg, c, ahora))
        agotada = m["agotada"] or (m["pct"] is not None and m["pct"] >= 100)  # el umbral no cuenta: solo el límite de verdad
        return ("sin-cupo" if agotada else "quedarse"), None, m
    from ..motores import base
    o = [x for x in o if cuentas.motor_de_cuenta(cfg, x[0]) in base.nombres()]  # sin adaptador (local): todavía no
    actual = cuentas.activa(cfg, n)
    ok_actual, m = con_cupo(cfg, actual[0], ahora)
    if o and actual != o[0]:
        ok_p, _ = con_cupo(cfg, o[0][0], ahora)
        if ok_p:
            return "volver", o[0], m
    if ok_actual:
        return "quedarse", None, m
    for x in o:
        if x != actual and con_cupo(cfg, x[0], ahora)[0]:
            return "cambiar", x, m
    return "sin-cupo", None, m


def revisar(cfg, n, ahora=None, enviar=None, espera_s=None):
    """Aplica la decisión si el agente está entre turnos. Devuelve {"accion", "hecho": bool, "detalle"}."""
    from .. import plataforma
    sesion, despiertos = plataforma.modulo("sesion"), plataforma.modulo("despiertos")
    ahora = ahora or time.time()
    accion, destino, m = decidir(cfg, n, ahora)
    sc = _leer(_sin_cupo_ruta(cfg))
    if accion == "quedarse":
        if n in sc:
            sc.pop(n)
            _escribir(_sin_cupo_ruta(cfg), sc)
        return {"accion": accion, "hecho": False, "detalle": "con cupo"}
    if accion == "sin-cupo":
        if n not in sc:  # regla 7: un solo aviso
            vuelve = min((t for t in (cupo.medir(cfg, c, ahora)["renueva"] for c, _ in cuentas.orden(cfg, n)) if t), default=None)
            _avisar(cfg, n, f"{n} quedó Sin cupo: ninguna cuenta de su orden tiene cupo. Vuelve a trabajar el {_cuando(vuelve)}.", enviar)
            sc[n] = {"desde": ahora, "vuelve": vuelve}
            _escribir(_sin_cupo_ruta(cfg), sc)
        return {"accion": accion, "hecho": False, "detalle": "Sin cupo"}
    abierta = sesion.abierta(cfg, n)
    if abierta and sesion.estado(cfg, n) not in ("libre", "sin-cupo", "caida"):
        return {"accion": accion, "hecho": False, "detalle": "trabajando: cambia al terminar el turno"}  # regla 1
    if abierta:
        ok, det = despiertos.dormir(cfg, n, ESPERA_HANDOFF_S if espera_s is None else espera_s, pedido=PEDIDO_CORTO, forzar=True)
        if not ok:
            return {"accion": accion, "hecho": False, "detalle": det}
    anterior = cuentas.activa(cfg, n)
    if accion == "volver":
        motivo = f"la cuenta {destino[0]} se renovó"
        texto = f"{n} volvió a su cuenta principal {destino[0]} ({motivo})."
        vuelve = None
    else:
        motivo = f"la cuenta {anterior[0]} llegó al {m['pct']:.0f} % de su cupo" if m and m["pct"] is not None and not m["agotada"] \
            else f"la cuenta {anterior[0]} se quedó sin cupo"
        vuelve = (m["renueva"] if m else None) or cupo.hasta_agotada(cfg, anterior[0])
        principal = cuentas.orden(cfg, n)[0][0]
        if m and m["renueva"]:
            hasta = f"Vuelve a {principal} cuando se renueve, el {_cuando(vuelve)}."
        else:
            hasta = f"Vuelve a {principal} cuando se renueve; la hora no se sabe y se vuelve a probar el {_cuando(vuelve)}."
        texto = f"{n} pasó de la cuenta {anterior[0]} a {destino[0]}: {motivo}. {hasta}"
    from ..motores import base
    motor_antes = base.nombre_de(cfg, n)
    cuentas.guardar_activa(cfg, n, destino[0], destino[1], motivo, vuelve)
    if base.nombre_de(cfg, n) != motor_antes:
        preparar_motor(cfg, n)
        texto += f" Sigue en {base.nombre_de(cfg, n)}, con la misma memoria."
    sc.pop(n, None)
    _escribir(_sin_cupo_ruta(cfg), sc)
    _avisar(cfg, n, texto, enviar)
    if abierta:
        ok, det = despiertos.despertar(cfg, n)
        if not ok:
            return {"accion": accion, "hecho": True, "detalle": f"cambió, pero no pude abrirlo: {det}"}
    return {"accion": accion, "hecho": True, "detalle": texto}


def preparar_motor(cfg, n):
    """Al pasar a otro motor: el archivo de instrucciones de ese motor (el que declara su adaptador, con el mismo texto que genera el plan
    para él). El perfil de permisos de cada motor ya lo arma su adaptador al abrir; la configuración y la memoria no se tocan."""
    from ..motores import base
    from ..instalador import plan
    a = cfg.agente(n)
    extra = [cfg.r("agentes", n, x) for x in ("identidad.md", "reglas.md")] if cfg.esquema >= 2 else []
    ruta, txt = base.modulo(base.nombre_de(cfg, n)).archivo_instrucciones(cfg, a, plan.instrucciones_cuerpo(cfg, a), extra)
    destino = cfg.r(ruta)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino + ".tmp", "w") as f:
        f.write(txt)
    os.replace(destino + ".tmp", destino)


def revisar_todos(cfg, ahora=None, enviar=None, espera_s=5):
    """Lo corre el latido. Espera poco al handoff: si no llegó, el pedido queda hecho y el próximo latido sigue esperándolo."""
    res = {}
    for n in cfg.nombres():
        if cuentas.orden(cfg, n) and not cfg.agente(n).get("pausado"):
            res[n] = revisar(cfg, n, ahora, enviar, espera_s)
    for c in cfg.cuentas:  # los avisos del 80 % y del 90 %, una vez por ventana
        cupo.avisar_umbral(cfg, cupo.medir(cfg, c["id"], ahora), enviar)
    return res
