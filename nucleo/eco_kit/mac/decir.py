"""Mensajes entre agentes. La identidad la pone este código (renglón [ECO ...]); las marcas falsas se anulan.

Entrega inmediata si el destinatario está libre; si no, el mensaje queda en una cola mínima que el latido
entrega cuando se libera (un agente no puede quedarse esperando media hora dentro de una orden).

Modo sin sesiones vivas (NexOS, pedido 9; config "entrega": "cola"): decir nunca abre, despierta ni teclea en una sesión.
Deja el mensaje en registro/cola/<para>/<id 8 dígitos>.json y lo entrega el lanzador (el panel de NexOS), que lee esa
carpeta en orden de nombre (el id es un contador con candado: orden de llegada) y marca cada uno con
`eco decir --entregado <para> <id>`. El latido no entrega la cola en este modo.
"""
import json, os, re, sys, time, unicodedata
from ..comun import config, identidad
from ..comun.salida import ErrorUso, Negado, anotar
from . import sesion, candado

INVISIBLES = re.compile(r"[​-‏⁠-⁤﻿­]")
MARCA = re.compile(r"[\[【⟦⦃〚]\s*E\s*C\s*O", re.I)


def neutralizar(texto):
    """Anula cualquier cosa que se parezca a la marca [ECO ...] dentro del texto de un mensaje."""
    t = INVISIBLES.sub("", unicodedata.normalize("NFKC", texto))
    return MARCA.sub("(marca anulada: ECO", t)


def _nuevo_id(cfg):
    ruta = cfg.r("registro", "a2a-id.txt")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    from .. import plataforma
    with open(ruta, "a+") as f:
        plataforma.bloquear(f)
        f.seek(0)
        n = int(f.read().strip() or 0) + 1
        f.seek(0)
        f.truncate()
        f.write(str(n))
    return n


def _enviados_ultima_hora(cfg, de):
    desde = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3600))
    try:
        with open(cfg.r("registro", "a2a.log")) as f:
            return sum(1 for l in f if l[:19] >= desde and f" de={de} " in l and " ACEPTADO " in l)
    except OSError:
        return 0


def modo_cola(cfg):
    from ..comun import apedido  # NexOS pedido 6: con agentes a pedido no hay sesión donde entregar: siempre la cola
    # pedido 10: con un usuario por agente, el núcleo no puede teclear en la sesión de otro usuario: siempre la cola
    return cfg.d.get("entrega", "sesion") == "cola" or apedido.activo() or identidad.por_agente(cfg)


def _encolar(cfg, para, ident, de, texto, mensaje, respuesta_a):
    """Escribe el mensaje completo (se entiende solo, sin el log) de una vez: el lanzador nunca ve un archivo a medias."""
    d = identidad.dir_cola(cfg, para)
    os.makedirs(d, mode=0o700, exist_ok=True)
    ruta = os.path.join(d, f"{ident:08d}.json")
    datos = {"id": ident, "de": de, "para": para, "mensaje": mensaje, "texto": neutralizar(texto), "respuesta_a": respuesta_a,
             "desde": time.time()}
    # pedido 10: en el modo por agente la carpeta es del núcleo con el grupo del agente (2750): el archivo, 640, lo lee ese agente
    fd = os.open(ruta + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640 if identidad.por_agente(cfg) else 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(datos, f, ensure_ascii=False)
    os.replace(ruta + ".tmp", ruta)
    return ruta


def cola(cfg, para):
    """Los mensajes pendientes para `para`, en orden de llegada. Si está en pausa, ninguno (NexOS pedido 6: Pausar deja la
    cola quieta; lo que llega se guarda y vuelve a aparecer al Reanudar)."""
    if cfg.agente(para).get("pausado"):
        return []
    d = identidad.dir_cola(cfg, para)
    res = []
    for arch in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not re.fullmatch(r"[0-9]{8}\.json", arch):
            continue
        try:
            with open(os.path.join(d, arch)) as f:
                res.append(json.load(f))
        except (OSError, ValueError):
            continue
    return res


def marcar_entregado(cfg, para, ident):
    """El lanzador avisa que ya le entregó el mensaje a `para`: sale de la cola y queda su línea en a2a.log."""
    cfg.agente(para)
    if not re.fullmatch(r"[0-9]{1,12}", str(ident)):
        raise ErrorUso("el id es un número")
    ruta = os.path.join(identidad.dir_cola(cfg, para), f"{int(ident):08d}.json")
    if not os.path.exists(ruta):
        raise ErrorUso(f"no hay un mensaje {ident} en la cola de {para}")
    os.remove(ruta)
    anotar(cfg.r("registro", "a2a.log"), f"ENTREGADO id={int(ident)} para={para} (lanzador)")


def armar(de, ident, texto, respuesta_a=None, marca=None):
    cab = marca or (f"[ECO de={de} id={ident}" + (f" respuesta-a={respuesta_a}" if respuesta_a else "") + "]")
    return cab + "\n" + neutralizar(texto)


def _teclear(cfg, para, mensaje):
    """Escribe en la sesión del destinatario (con su candado tomado), por su motor. True si quedó entregado."""
    return sesion.teclear(cfg, para, mensaje)


def entregar(cfg, para, mensaje, espera_s):
    """Intenta entregar ahora. Devuelve 'entregado', 'ocupado' o 'fallo: ...'."""
    from . import despiertos
    if not sesion.abierta(cfg, para) and (despiertos.dormido(cfg, para) or para not in despiertos.deben_estar_despiertos(cfg)):
        # fase 3 (PLAN 2.6): un mensaje a un dormido lo despierta; si no hay lugar, queda en la cola
        ok, det = despiertos.despertar(cfg, para)
        if not ok:
            return "ocupado"
    try:
        with candado.de(cfg, para, espera_s=min(espera_s, 30)):
            e = sesion.esperar_libre(cfg, para, espera_s)
            if e != "libre":
                return "ocupado" if e in ("ocupado", "pide-permiso", "desconocido", "sin-cupo", "caida") else f"fallo: {e}"
            return "entregado" if _teclear(cfg, para, mensaje) else "fallo: el texto quedó en el cuadro de entrada"
    except TimeoutError:
        return "ocupado"


def decir(cfg, para, texto, de, respuesta_a=None, marca=None, espera_s=45):
    """Manda un mensaje. Devuelve (estado, id): estado es 'entregado', 'en cola' o 'para el dueño'."""
    from ..comun import dueno as buzon
    if para != buzon.DUENO:
        cfg.agente(para)
    log = cfg.r("registro", "a2a.log")
    if de == para:
        raise ErrorUso("un agente no se escribe a sí mismo" if de != buzon.DUENO else "el dueño no se escribe a sí mismo")
    if de in cfg.nombres() and _enviados_ultima_hora(cfg, de) >= cfg.mant["a2a_por_hora"]:
        anotar(log, f"TOPE de={de} para={para} llegó al tope de {cfg.mant['a2a_por_hora']} mensajes por hora")
        from ..comun import avisar
        avisar.problema(cfg, f"a2a-tope-{de}", f"El agente {de} llegó al tope de {cfg.mant['a2a_por_hora']} mensajes por hora a otros agentes. Puede ser un bucle.")
        raise Negado(f"llegaste al tope de {cfg.mant['a2a_por_hora']} mensajes por hora; puede ser un bucle: detente y avisa")
    ident = _nuevo_id(cfg)
    mensaje = armar(de, ident, texto, respuesta_a, marca)
    resumen = neutralizar(texto).replace("\n", " ")[:120]
    anotar(log, f"ACEPTADO de={de} para={para} id={ident}" + (f" respuesta-a={respuesta_a}" if respuesta_a else "") + f" :: {resumen}")
    if para == buzon.DUENO:
        return _al_dueno(cfg, de, ident, neutralizar(texto), respuesta_a, log)
    if modo_cola(cfg):
        _encolar(cfg, para, ident, de, texto, mensaje, respuesta_a)
        anotar(log, f"EN COLA id={ident} para={para} (entrega por el lanzador)")
        return "en cola", ident
    r = entregar(cfg, para, mensaje, espera_s)
    if r == "entregado":
        anotar(log, f"ENTREGADO id={ident} para={para}")
        return "entregado", ident
    d = identidad.dir_cola(cfg, para)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"{ident:08d}.json"), "w") as f:
        json.dump({"id": ident, "de": de, "para": para, "mensaje": mensaje, "desde": time.time()}, f, ensure_ascii=False)
    anotar(log, f"EN COLA id={ident} para={para} ({r})")
    return "en cola", ident


def _al_dueno(cfg, de, ident, texto, respuesta_a, log):
    """1.1.2: el dueño no es un agente. El mensaje queda en registro/PARA-EL-DUENO.md y, si hay bot de avisos, va también ahí."""
    from ..comun import dueno as buzon, avisar
    buzon.dejar(cfg, de, ident, texto, respuesta_a)
    anotar(log, f"PARA EL DUEÑO id={ident} (registro/PARA-EL-DUENO.md)")
    estado = "para el dueño"
    if (cfg.d.get("avisos") or {}).get("canal", "telegram") == "telegram":
        cab = f"Mensaje de {de} (id {ident}" + (f", respuesta a {respuesta_a}" if respuesta_a else "") + "):\n"
        if avisar.enviar(cfg, cab + texto):
            estado = "para el dueño y enviado"
    try:
        buzon.publicar_contador(cfg)
    except OSError as ex:  # el contador lo vuelve a intentar el latido
        anotar(log, f"no se pudo actualizar el contador del dueño ({type(ex).__name__})")
    return estado, ident


def entregar_cola(cfg):
    """Lo llama el latido: entrega lo que está en cola, en orden; lo que superó el plazo queda 'no entregado'.
    En el modo cola no hace nada: entrega el lanzador."""
    if modo_cola(cfg):
        return []
    log = cfg.r("registro", "a2a.log")
    no_entregados = []
    for para in cfg.nombres():
        d = identidad.dir_cola(cfg, para)
        if not os.path.isdir(d):
            continue
        for arch in sorted(os.listdir(d)):
            ruta = os.path.join(d, arch)
            try:
                with open(ruta) as f:
                    m = json.load(f)
            except (OSError, ValueError):
                os.remove(ruta)
                continue
            if time.time() - m["desde"] > cfg.mant["plazo_entrega_min"] * 60 and not m.get("demorado"):
                # 1.2.1: la cola no vence ni tira mensajes; se avisa una vez y el mensaje sigue esperando
                m["demorado"] = True
                with open(ruta, "w") as f:
                    json.dump(m, f, ensure_ascii=False)
                anotar(log, f"DEMORADO id={m['id']} para={para}: sigue ocupado tras {cfg.mant['plazo_entrega_min']} min; sigue en cola")
                no_entregados.append(m)
            if entregar(cfg, para, m["mensaje"], espera_s=5) == "entregado":
                os.remove(ruta)
                anotar(log, f"ENTREGADO id={m['id']} para={para} (desde la cola)")
            else:
                break  # se respeta el orden: no se adelanta el siguiente
    return no_entregados


def main(argv):
    cfg = config.cargar()
    if argv[:1] in (["--entregado"], ["--cola"]):
        if os.environ.get("ECO_AGENTE"):
            raise Negado("la cola la maneja el lanzador, no un agente")
        if argv[0] == "--entregado" and len(argv) == 3:
            marcar_entregado(cfg, argv[1], argv[2])
            print(f"entregado: {argv[2]} a {argv[1]}")
            return 0
        if argv[0] == "--cola" and len(argv) in (2, 3) and argv[2:] in ([], ["--json"]):
            pend = cola(cfg, argv[1])
            if argv[2:]:
                print(json.dumps(pend, ensure_ascii=False))
            else:
                for m in pend:
                    print(f"{m['id']}\tde {m['de']}" + (f" (respuesta a {m['respuesta_a']})" if m.get("respuesta_a") else "") + f"\t{m.get('texto', '')[:120]}")
                print(f"pendientes para {argv[1]}: {len(pend)}")
            return 0
        print("uso: eco decir --cola <agente> [--json] | eco decir --entregado <agente> <id>   (solo el lanzador)", file=sys.stderr)
        return 2
    respuesta_a = None
    if "--respuesta-a" in argv:
        i = argv.index("--respuesta-a")
        respuesta_a = argv[i + 1] if i + 1 < len(argv) else ""
        if not re.fullmatch(r"[0-9]{1,12}", respuesta_a):
            raise ErrorUso("--respuesta-a espera el id (número) del mensaje que se contesta")
        del argv[i:i + 2]
    if len(argv) < 2:
        print('uso: eco decir <agente>|dueno "texto" [--respuesta-a <id>]', file=sys.stderr)
        return 2
    de = os.environ.get("ECO_AGENTE") or "dueno"
    if de != "dueno":
        cfg.agente(de)
    estado, ident = decir(cfg, argv[0], " ".join(argv[1:]), de, respuesta_a)
    if estado.startswith("para el dueño"):
        print(f"dejado para el dueño (id {ident}) en registro/PARA-EL-DUENO.md" + ("; también se le envió por el bot de avisos" if estado.endswith("enviado") else ""))
    elif estado == "entregado":
        print(f"entregado a {argv[0]} (id {ident})")
    elif modo_cola(cfg):
        print(f"en cola (id {ident}): se le entrega a {argv[0]} en orden de llegada")
    else:
        print(f"en cola (id {ident}): {argv[0]} está ocupado; se le entrega apenas quede libre (la cola no vence). "
              "Para que le llegue mientras trabaja, usá SendMessage.")
    return 0
