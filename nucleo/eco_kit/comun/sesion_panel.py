"""Iniciar sesión en un motor sin terminal, en NexOS (las cuentas son del panel: panel/conexiones.json).

El núcleo no corre el login: se lo pide al panel por su socket (aprobaciones.sock), con la misma comprobación de que del
otro lado está el proceso principal de nexos-panel.service. El panel corre el login del motor en segundo plano, con una
seudoterminal, en la carpeta de esa conexión, y nunca devuelve el token: solo el estado, el enlace y, para Codex, el código
de un solo uso. Iniciar va con una solicitud "sesion" verificada por la isla (cambia con qué cuenta piensa un agente).

Preguntas (JSON de una línea): sesion_iniciar {conexion, solicitud}, sesion_estado {conexion}, sesion_codigo {conexion,
codigo}, sesion_cancelar {conexion}. Respuesta: {conexion, estado, enlace?, codigo_usuario?, pide_codigo, error?}.

- La sesión abierta vence sola a los 10 minutos sin terminar: el núcleo la cancela (y el panel cierra la seudoterminal).
- El código que pega la persona solo pasa: no se escribe en ningún archivo ni en el registro.
- En Actividad queda "Inició sesión en Claude, conexión X": sin cuenta ni correo.
Este archivo no importa nada de eco_kit.mac (frontera de comun/)."""
import re, secrets, threading, time
from . import verificacion

ESTADOS = ("esperando_navegador", "esperando_codigo", "lista", "fallo", "cancelada")
VENCE_S = 600
RE_ENLACE = re.compile(r"^https://[A-Za-z0-9.-]{1,80}(/[A-Za-z0-9/._?=&%~:+-]{0,2048})?$")   # un OAuth largo entra entero
RE_CODIGO_USUARIO = re.compile(r"^[A-Z0-9]{4}-[A-Z0-9]{4,6}$")
class _Nombres(dict):
    """El nombre para mostrar de un motor, sin nombrarlo acá (solo los adaptadores nombran a un motor)."""
    def get(self, k, defecto=None):
        return k.capitalize() if isinstance(k, str) and k else defecto


NOMBRE_MOTOR = _Nombres()

_abiertas = {}          # conexion -> {"t": inicio, "motor", "anotada": bool}; vive en el proceso del servicio
_candado = threading.Lock()


def _limpia(r, conexion):
    """Solo lo que la app puede mostrar: nada que no esté en el formato pasa."""
    if not isinstance(r, dict) or r.get("conexion") != conexion or r.get("estado") not in ESTADOS:
        return {"conexion": conexion, "estado": "fallo", "pide_codigo": False, "error": "el panel contestó algo que no se entiende"}
    res = {"conexion": conexion, "estado": r["estado"], "pide_codigo": r.get("pide_codigo") is True}
    if isinstance(r.get("enlace"), str) and RE_ENLACE.match(r["enlace"]):
        res["enlace"] = r["enlace"]
    if isinstance(r.get("codigo_usuario"), str) and RE_CODIGO_USUARIO.match(r["codigo_usuario"]):
        res["codigo_usuario"] = r["codigo_usuario"]
    if isinstance(r.get("error"), str):
        res["error"] = " ".join(r["error"].split())[:160]
    return res


def _preguntar(cfg, pregunta, conexion, **campos):
    r, motivo = verificacion.hablar(cfg, {"pregunta": pregunta, "conexion": conexion, "nonce": secrets.token_hex(16), **campos})
    if r is None:
        return {"conexion": conexion, "estado": "fallo", "pide_codigo": False, "error": motivo[:160]}
    return _limpia(r, conexion)


def _al_dia(cfg, conexion, res):
    """Anota "Inició sesión" una vez y olvida la sesión cuando termina."""
    from . import actividad
    with _candado:
        ab = _abiertas.get(conexion)
        if not ab:
            return res
        if res["estado"] == "lista" and not ab["anotada"]:
            ab["anotada"] = True
            actividad.anotar(cfg, "sistema", f"Inició sesión en {NOMBRE_MOTOR.get(ab['motor'], ab['motor'])}, conexión {conexion}")
        if res["estado"] in ("lista", "fallo", "cancelada"):
            _abiertas.pop(conexion, None)
    return res


def iniciar(cfg, conexion, motor, solicitud):
    """Con el sí verificado de la solicitud "sesion": el panel abre el login. Lo llama el ejecutor de esa solicitud."""
    with _candado:
        _abiertas[conexion] = {"t": time.time(), "motor": motor, "anotada": False}
    return _al_dia(cfg, conexion, _preguntar(cfg, "sesion_iniciar", conexion, solicitud=solicitud))


def estado(cfg, conexion, ahora=None):
    vencer(cfg, ahora)
    with _candado:
        abierta = conexion in _abiertas
    if not abierta:
        return {"conexion": conexion, "estado": "cancelada", "pide_codigo": False}
    return _al_dia(cfg, conexion, _preguntar(cfg, "sesion_estado", conexion))


def codigo(cfg, conexion, texto):
    """El código que pegó la persona: solo pasa al panel (no se guarda ni se registra)."""
    with _candado:
        if conexion not in _abiertas:
            return {"conexion": conexion, "estado": "cancelada", "pide_codigo": False}
    return _al_dia(cfg, conexion, _preguntar(cfg, "sesion_codigo", conexion, codigo=texto))


def cancelar(cfg, conexion):
    with _candado:
        _abiertas.pop(conexion, None)
    _preguntar(cfg, "sesion_cancelar", conexion)
    return {"conexion": conexion, "estado": "cancelada", "pide_codigo": False}


def vencer(cfg, ahora=None):
    """Las sesiones abiertas hace más de 10 minutos sin terminar se cancelan (el panel cierra la seudoterminal)."""
    ahora = ahora or time.time()
    with _candado:
        viejas = [c for c, ab in _abiertas.items() if ahora - ab["t"] > VENCE_S]
    for c in viejas:
        cancelar(cfg, c)
    return viejas


def abiertas():
    with _candado:
        return dict(_abiertas)
