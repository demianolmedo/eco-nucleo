"""Buzón del dueño (1.1.2): lo que un agente le dice al dueño con `eco decir dueno "..."`.

El dueño no es un agente: no tiene sesión ni panel. El mensaje queda en registro/PARA-EL-DUENO.md (para leerlo a mano),
en registro/dueno-buzon.jsonl (para contarlo y marcarlo) y, si hay bot de avisos, también se le manda por ahí.

    eco dueno leer [--todo]       muestra los mensajes sin leer (con --todo, también los ya vistos)
    eco dueno visto <id>|todo     los marca como leídos

Solo el dueño (sin ECO_AGENTE, desde su terminal) o el coordinador pueden leerlo y marcarlo.
"""
import json, os, sys, time
from .. import plataforma
from . import config
from .salida import ErrorUso, Negado, anotar

DUENO = "dueno"
TOPE_TEXTO = 8000


def _abrir_600(ruta):
    """Abre para agregar, con permisos 600 (y los corrige si el archivo ya existía con otros, como en 1.1.2)."""
    fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    os.fchmod(fd, 0o600)
    return os.fdopen(fd, "a")


def _buzon(cfg):
    return cfg.r("registro", "dueno-buzon.jsonl")


def _vistos_ruta(cfg):
    return cfg.r("registro", "dueno-vistos.txt")


def _cabecera(m):
    return (f"## {m['fecha']} · de {m['de']} · id {m['id']}" + (f" · respuesta-a {m['respuesta_a']}" if m.get("respuesta_a") else ""))


def dejar(cfg, de, ident, texto, respuesta_a=None):
    """Guarda un mensaje para el dueño. `texto` ya viene neutralizado. Devuelve el registro guardado."""
    if len(texto) > TOPE_TEXTO:
        texto = texto[:TOPE_TEXTO] + f"\n(recortado: el mensaje pasaba de {TOPE_TEXTO} caracteres)"
    m = {"id": ident, "de": de, "fecha": time.strftime("%Y-%m-%d %H:%M"), "texto": texto}
    if respuesta_a:
        m["respuesta_a"] = str(respuesta_a)
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with _abrir_600(_buzon(cfg)) as f:
        plataforma.bloquear(f)
        f.write(json.dumps(m, ensure_ascii=False) + "\n")
        with _abrir_600(cfg.r("registro", "PARA-EL-DUENO.md")) as md:
            if md.tell() == 0:
                md.write("# Mensajes de los agentes para el dueño\n\nPara verlos y marcarlos: `eco dueno leer` y `eco dueno visto <id>|todo`.\n")
            md.write("\n" + _cabecera(m) + "\n" + texto.rstrip("\n") + "\n")
    return m


def _todos(cfg):
    res = []
    try:
        with open(_buzon(cfg)) as f:
            for l in f:
                try:
                    res.append(json.loads(l))
                except ValueError:
                    continue
    except OSError:
        pass
    return res


def _vistos(cfg):
    try:
        with open(_vistos_ruta(cfg)) as f:
            return {l.strip() for l in f if l.strip()}
    except OSError:
        return set()


def pendientes(cfg):
    v = _vistos(cfg)
    return [m for m in _todos(cfg) if str(m.get("id")) not in v]


def marcar(cfg, que):
    """Marca como leído un id o 'todo'. Devuelve cuántos quedaron marcados ahora."""
    pend = pendientes(cfg)
    if que == "todo":
        ids = [str(m["id"]) for m in pend]
    else:
        if not str(que).isdigit():
            raise ErrorUso("visto espera un id (número) o 'todo'")
        if not any(str(m.get("id")) == str(que) for m in _todos(cfg)):
            raise ErrorUso(f"no hay un mensaje para el dueño con id {que}")
        ids = [str(que)] if any(str(m["id"]) == str(que) for m in pend) else []
    if ids:
        with _abrir_600(_vistos_ruta(cfg)) as f:
            plataforma.bloquear(f)
            f.write("".join(i + "\n" for i in ids))
        anotar(cfg.r("registro", "a2a.log"), f"VISTO por el dueño: {', '.join(ids)}")
    return len(ids)


def publicar_contador(cfg):
    """Lo llama el latido. Deja 'pendientes del dueño: N' en registro/ y, si está configurado
    (avisos.pendientes_publico: una ruta absoluta FUERA de la raíz), también ahí con permisos 644, para que otro usuario
    del sistema lo pueda leer sin entrar a la raíz. Devuelve N."""
    pend = pendientes(cfg)
    n = len(pend)
    linea = f"pendientes del dueño: {n}"
    if pend:
        linea += f" (el más viejo: id {pend[0]['id']}, {pend[0]['fecha']}, de {pend[0]['de']})"
    linea += f"; actualizado {time.strftime('%Y-%m-%d %H:%M')}\n"
    destinos = [cfg.r("registro", "dueno-pendientes.txt")]
    publico = (cfg.d.get("avisos") or {}).get("pendientes_publico")
    if publico:
        destinos.append(publico)
    for ruta in destinos:
        tmp = ruta + ".tmp"
        with open(tmp, "w") as f:
            f.write(linea)
        os.chmod(tmp, 0o644 if ruta == publico else 0o600)
        os.replace(tmp, ruta)
    return n


def _autorizado(cfg):
    quien = os.environ.get("ECO_AGENTE")
    if quien and quien != cfg.coordinador:
        raise Negado("el buzón del dueño solo lo leen el dueño y el coordinador")


def main(argv):
    cfg = config.cargar()
    if not argv or argv[0] not in ("leer", "visto"):
        print("uso: eco dueno leer [--todo] | eco dueno visto <id>|todo", file=sys.stderr)
        return 2
    _autorizado(cfg)
    if argv[0] == "visto":
        if len(argv) != 2:
            raise ErrorUso("uso: eco dueno visto <id>|todo")
        n = marcar(cfg, argv[1])
        print(f"marcados como leídos: {n}; quedan sin leer: {len(pendientes(cfg))}")
        publicar_contador(cfg)
        return 0
    todo = "--todo" in argv[1:]
    v = _vistos(cfg)
    lista = _todos(cfg) if todo else pendientes(cfg)
    if not lista:
        print("No hay mensajes sin leer para el dueño." if not todo else "No hay mensajes para el dueño.")
        return 0
    for m in lista:
        marca = " (visto)" if str(m["id"]) in v else ""
        print(_cabecera(m) + marca)
        print(m["texto"].rstrip("\n"))
        print()
    print(f"sin leer: {len(pendientes(cfg))}. Para marcarlos: eco dueno visto <id>|todo")
    return 0
