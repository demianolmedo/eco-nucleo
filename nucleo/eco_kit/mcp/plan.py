"""Code Mode, opción (a): el plan declarativo de `ejecutar` (fase 8). Sin código: una lista de pasos del catálogo cerrado.

Reglas (encargo de la fase 8, "Reglas que no se negocian"):
1. El plan es la suma de sus pasos: cada paso pasa por la MISMA decisión que la llamada suelta (operaciones.decidir) y queda en el
   registro como una acción propia, con el id del plan.
2. Catálogo cerrado y de agente: solo operaciones de operaciones.CATALOGO; ni rutas de la API, ni URL, ni lo reservado al dueño.
3. Sin la llave del dueño y sin HTTP: las operaciones son funciones del núcleo, como el agente que lanzó el servidor.
4. Primero se revisa, después se corre: forma, operaciones, argumentos, referencias solo hacia atrás, y la política de cada paso
   cuyos argumentos ya se conocen. Si uno se niega, no corre ninguno.
5. Si un paso falla o se niega a mitad de camino, el plan se detiene ahí y lo dice. Por eso hay a lo sumo un paso que pide
   aprobación, y va último.
6. "Pedir" es negar y dejar el pedido.
7. Los topes cuentan por paso; máximo 8 pasos, 30 s por plan, 16 KB de argumentos y 24 KB de respuesta (se recorta y se dice).
8. Sin recursión: `ejecutar` y `buscar` no son operaciones.
9. Lo que pasa de un paso a otro es un dato: se neutraliza como el texto que entra por Telegram.
10. Nada secreto sale por la respuesta: resultados y registro pasan por el escáner de credenciales.
11. Sin red ni archivos nuevos: un plan solo ordena lo que el agente ya podía hacer.
"""
import json, re, secrets, time
from . import operaciones as ops
from ..comun.salida import ErrorUso, Negado

PASOS_MAX = 8
SEGUNDOS_MAX = 30
ARGS_MAX = 16 * 1024
RESPUESTA_MAX = 24 * 1024
ID = re.compile(r"p\d{1,2}")
CAMPO = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,40}|\d{1,4}")


class PlanInvalido(Exception):
    """El plan no pasa la validación: no corre ningún paso."""


def es_ref(x):
    return isinstance(x, dict) and set(x) == {"de", "campo"}


def _refs(args):
    for k, x in (args or {}).items():
        if es_ref(x):
            yield k, x
        elif isinstance(x, dict):
            for k2, y in _refs(x):
                yield f"{k}.{k2}", y


def validar(pasos):
    """Forma, operaciones, argumentos y referencias. Devuelve la lista de pasos normalizada o lanza PlanInvalido."""
    if not isinstance(pasos, list) or not 1 <= len(pasos) <= PASOS_MAX:
        raise PlanInvalido(f"un plan tiene de 1 a {PASOS_MAX} pasos")
    if len(json.dumps(pasos, ensure_ascii=False).encode()) > ARGS_MAX:
        raise PlanInvalido(f"los argumentos pasan de {ARGS_MAX // 1024} KB")
    vistos, aprobacion = [], []
    for i, p in enumerate(pasos):
        if not isinstance(p, dict) or set(p) - {"id", "op", "args"} or not {"id", "op"} <= set(p):
            raise PlanInvalido(f"paso {i + 1}: lleva id, op y args")
        pid, op = p["id"], p["op"]
        if not isinstance(pid, str) or not ID.fullmatch(pid) or pid in vistos:
            raise PlanInvalido(f"paso {i + 1}: id no válido o repetido (p1, p2...)")
        if not isinstance(op, str) or op not in ops.POR_NOMBRE:
            raise PlanInvalido(f"paso {pid}: operación desconocida")  # ni rutas de la API, ni inventadas, ni ejecutar/buscar
        args = p.get("args", {})
        if not isinstance(args, dict):
            raise PlanInvalido(f"paso {pid}: args es un objeto")
        for clave, r in _refs(args):
            if not isinstance(r["de"], str) or r["de"] not in vistos:
                raise PlanInvalido(f"paso {pid}: la referencia de {clave} apunta a un paso que no es anterior")
            campo = r["campo"]
            if not isinstance(campo, str) or not campo or not all(CAMPO.fullmatch(s) for s in campo.split(".")):
                raise PlanInvalido(f"paso {pid}: la referencia de {clave} es una ruta de claves e índices (por ejemplo items.0.ruta)")
        conocidos = {k: x for k, x in args.items() if not es_ref(x)}
        o = ops.POR_NOMBRE[op]
        if set(args) - set(o.esquema):
            raise PlanInvalido(f"paso {pid}: argumento no permitido")
        try:  # se validan los argumentos ya conocidos; los que vienen por referencia se validan al correr
            ops.v.validar({k: o.esquema[k] for k in conocidos}, conocidos, (), donde=pid)
        except ops.v.Invalido as ex:
            raise PlanInvalido(str(ex))
        faltan = [k for k in o.obligatorios if k not in args]
        if faltan:
            raise PlanInvalido(f"paso {pid}: faltan {', '.join(faltan)}")
        if o.pide_aprobacion:
            aprobacion.append(i)
        vistos.append(pid)
    if len(aprobacion) > 1:
        raise PlanInvalido("un plan lleva a lo sumo un paso que pide aprobación (E15)")
    if aprobacion and aprobacion[0] != len(pasos) - 1:
        raise PlanInvalido("el paso que pide aprobación va último")
    return pasos


def _tomar(resultados, ref):
    x = resultados[ref["de"]]
    for s in ref["campo"].split(".") if ref["campo"] else []:
        if isinstance(x, list) and s.isdigit() and int(s) < len(x):
            x = x[int(s)]
        elif isinstance(x, dict) and s in x:
            x = x[s]
        else:
            raise ErrorUso(f"la referencia {ref['de']}.{ref['campo']} no existe en el resultado")
    return x


def _resolver(args, resultados):
    from ..mac import decir
    res = {}
    for k, x in args.items():
        if es_ref(x):
            val = _tomar(resultados, x)
            res[k] = decir.neutralizar(val) if isinstance(val, str) else val  # regla 9: un dato, nunca una marca de sistema
        elif isinstance(x, dict):
            res[k] = _resolver(x, resultados)
        else:
            res[k] = x
    return res


def filtrar(obj):
    """Regla 10: nada con forma de credencial vuelve al modelo ni queda en el registro."""
    from ..comun.credenciales_escaneo import PATRONES
    txt = json.dumps(obj, ensure_ascii=False)
    for nombre, rx in PATRONES:
        txt = rx.sub(f"[quitado: {nombre}]", txt)
    return json.loads(txt)


def registrar(cfg, yo, op, decision, plan_id=None, detalle=""):
    from ..comun.salida import anotar
    anotar(cfg.r("registro", "mcp.log"), json.dumps(filtrar({"agente": yo, "op": op, "decision": decision, "plan": plan_id,
                                                              "detalle": str(detalle)[:200]}), ensure_ascii=False))


def llamar(cfg, yo, op, args, plan_id=None):
    """Una operación (suelta o como paso): validar, decidir, correr, filtrar, registrar. Devuelve (ok, resultado|motivo)."""
    from ..comun.politica import PERMITIR, PROHIBIR
    o = ops.POR_NOMBRE[op]
    try:
        a = o.validar(args)
    except ops.v.Invalido as ex:
        registrar(cfg, yo, op, "invalido", plan_id, ex)
        return False, f"argumentos inválidos: {ex}"
    d, clase, motivo = ops.decidir(cfg, yo, o, a)
    if d == PROHIBIR:
        registrar(cfg, yo, op, "prohibido", plan_id, motivo)
        return False, f"prohibido por la política ({motivo})"
    if d != PERMITIR:
        # regla 6: pedir es negar y dejar el pedido (lo registra mac/permisos.py como cualquier pedido)
        from ..mac import permisos
        tool, entrada = o.politica(cfg, yo, a)
        _, detalle = permisos.evaluar(cfg, yo, tool, entrada)
        registrar(cfg, yo, op, "pedido", plan_id, detalle)
        return False, f"necesita permiso: {detalle}"
    try:
        r = o.funcion(cfg, yo, a)
    except (ErrorUso, Negado) as ex:
        registrar(cfg, yo, op, "negado", plan_id, ex)
        return False, str(ex)
    registrar(cfg, yo, op, "hecho", plan_id)
    return True, filtrar(r)


def revisar(cfg, yo, pasos):
    """Regla 4: la política de cada paso cuyos argumentos ya se conocen, antes de correr nada. Devuelve el primer negado o None."""
    from ..comun.politica import PERMITIR
    for p in pasos:
        args = p.get("args", {})
        if any(True for _ in _refs(args)):
            continue
        o = ops.POR_NOMBRE[p["op"]]
        d, _, motivo = ops.decidir(cfg, yo, o, o.validar(args))
        if d != PERMITIR and not o.pide_aprobacion:
            return p["id"], d, motivo
    return None


def ejecutar(cfg, yo, pasos, devolver=None):
    """Valida, revisa y corre el plan. Devuelve {"plan", "hechos": [ids], "detenido": {id, motivo}|None, "resultados", "recortado"}."""
    plan_id = "pl-" + secrets.token_hex(4)
    try:
        validar(pasos)
    except PlanInvalido as ex:
        registrar(cfg, yo, "ejecutar", "plan inválido", plan_id, ex)
        return {"plan": plan_id, "hechos": [], "detenido": {"id": None, "motivo": f"plan inválido: {ex}"}, "resultados": {}}
    negado = revisar(cfg, yo, pasos)
    if negado:
        registrar(cfg, yo, "ejecutar", "revisado: no corre", plan_id, f"{negado[0]} {negado[1]}")
        return {"plan": plan_id, "hechos": [], "detenido": {"id": negado[0], "motivo": f"{negado[1]}: {negado[2]}; no corrió ningún paso"},
                "resultados": {}}
    t0, hechos, resultados, detenido = time.time(), [], {}, None
    for p in pasos:
        if time.time() - t0 > SEGUNDOS_MAX:
            detenido = {"id": p["id"], "motivo": f"el plan pasó de {SEGUNDOS_MAX} s"}
            break
        try:
            args = _resolver(p.get("args", {}), resultados)
        except ErrorUso as ex:
            detenido = {"id": p["id"], "motivo": str(ex)}
            break
        ok, r = llamar(cfg, yo, p["op"], args, plan_id)
        if not ok:
            detenido = {"id": p["id"], "motivo": r}
            break
        hechos.append(p["id"])
        resultados[p["id"]] = r
    salida = {"plan": plan_id, "hechos": hechos, "detenido": detenido,
              "resultados": {k: x for k, x in resultados.items() if not devolver or k in devolver}}
    txt = json.dumps(salida, ensure_ascii=False)
    if len(txt.encode()) > RESPUESTA_MAX:
        salida["recortado"] = f"la respuesta pasaba de {RESPUESTA_MAX // 1024} KB: se recortó"
        corte = RESPUESTA_MAX - 600
        while True:  # el texto recortado va dentro del JSON (con sus escapes): se recorta hasta que el total quepa
            salida["resultados"] = {"recortado": txt.encode()[:corte].decode("utf-8", "ignore")}
            if len(json.dumps(salida, ensure_ascii=False).encode()) <= RESPUESTA_MAX or corte < 1000:
                break
            corte -= 1024
    return salida
