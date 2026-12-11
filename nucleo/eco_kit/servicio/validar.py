"""Validación propia de toda entrada de la API (R3: "nada de confiar en lo que llega por la API local") y la única función
de listados (paginación, búsqueda sin tildes ni mayúsculas, filtros y orden) que usan todas las rutas de lista.

Esquemas como diccionarios: {campo: regla}. Una regla es una tupla (tipo, opciones). Un campo que no está en el
esquema hace fallar la validación (lista cerrada). Los errores nunca repiten el valor recibido.
"""
import re, unicodedata

POR_PAGINA = (10, 25, 50, 100)
NOMBRE = r"[a-z0-9][a-z0-9-]{0,24}"           # el mismo patrón que config.validar (E13: `a; rm -rf x` no pasa)
ID_LIBRE = r"[a-z0-9][a-z0-9-]{0,39}"


class Invalido(Exception):
    """422: el cuerpo o la consulta no cumple el esquema."""


def texto(max_=200, min_=0, patron=None):
    return ("texto", {"max": max_, "min": min_, "patron": patron})


def entero(min_=None, max_=None):
    return ("entero", {"min": min_, "max": max_})


def booleano():
    return ("bool", {})


def uno_de(*valores):
    return ("uno_de", {"valores": valores})


def lista(regla, max_=50):
    return ("lista", {"regla": regla, "max": max_})


def objeto(esquema, obligatorios=()):
    return ("objeto", {"esquema": esquema, "obligatorios": tuple(obligatorios)})


def alguna(*reglas):
    """La primera regla que el valor cumpla (por ejemplo, "todos" o una lista de agentes)."""
    return ("alguna", {"reglas": reglas})


def opcional(regla):
    return ("opcional", {"regla": regla})


def _validar(regla, v, donde):
    tipo, o = regla
    if tipo == "opcional":
        return None if v is None else _validar(o["regla"], v, donde)
    if tipo == "texto":
        if not isinstance(v, str):
            raise Invalido(f"{donde}: se esperaba texto")
        if len(v) > o["max"] or len(v) < o["min"]:
            raise Invalido(f"{donde}: largo fuera de rango ({o['min']} a {o['max']})")
        if "\0" in v:
            raise Invalido(f"{donde}: caracter no permitido")
        if o["patron"] and not re.fullmatch(o["patron"], v):
            raise Invalido(f"{donde}: formato no válido")
        return v
    if tipo == "entero":
        if isinstance(v, bool) or not isinstance(v, int):
            raise Invalido(f"{donde}: se esperaba un entero")
        if (o["min"] is not None and v < o["min"]) or (o["max"] is not None and v > o["max"]):
            raise Invalido(f"{donde}: fuera de rango")
        return v
    if tipo == "bool":
        if not isinstance(v, bool):
            raise Invalido(f"{donde}: se esperaba true o false")
        return v
    if tipo == "uno_de":
        if v not in o["valores"]:
            raise Invalido(f"{donde}: valor no permitido")
        return v
    if tipo == "lista":
        if not isinstance(v, list) or len(v) > o["max"]:
            raise Invalido(f"{donde}: se esperaba una lista de hasta {o['max']}")
        return [_validar(o["regla"], x, f"{donde}[{i}]") for i, x in enumerate(v)]
    if tipo == "objeto":
        return validar(o["esquema"], v, o["obligatorios"], donde)
    if tipo == "alguna":
        for r in o["reglas"]:
            try:
                return _validar(r, v, donde)
            except Invalido:
                continue
        raise Invalido(f"{donde}: valor no permitido")
    raise Invalido(f"{donde}: regla desconocida")


def validar(esquema, datos, obligatorios=(), donde="cuerpo"):
    if not isinstance(datos, dict):
        raise Invalido(f"{donde}: se esperaba un objeto JSON")
    sobran = set(datos) - set(esquema)
    if sobran:
        raise Invalido(f"{donde}: campos no permitidos: {', '.join(sorted(str(x)[:30] for x in sobran))}")
    for k in obligatorios:
        if k not in datos:
            raise Invalido(f"{donde}.{k}: falta")
    return {k: _validar(esquema[k], v, f"{donde}.{k}") for k, v in datos.items()}


# ---------------- listados ----------------
def normalizar(t):
    """Sin tildes ni mayúsculas (lo mismo que hace la ventana)."""
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


def params_listado(q, filtros_permitidos, orden_permitido):
    """Lee y valida la consulta de un listado. q: {clave: valor} de la URL. Devuelve (pagina, por_pagina, buscar, orden, filtros)."""
    sobran = set(q) - {"pagina", "por_pagina", "buscar", "orden"} - set(filtros_permitidos)
    if sobran:
        raise Invalido("consulta: parámetros no permitidos: " + ", ".join(sorted(x[:30] for x in sobran)))
    try:
        pagina = int(q.get("pagina", "1"))
        por_pagina = int(q.get("por_pagina", "25"))
    except ValueError:
        raise Invalido("consulta: pagina y por_pagina son enteros")
    if not 1 <= pagina <= 100000 or por_pagina not in POR_PAGINA:
        raise Invalido("consulta: pagina de 1 a 100000 y por_pagina 10, 25, 50 o 100")
    buscar = q.get("buscar", "")
    if len(buscar) > 200:
        raise Invalido("consulta: buscar hasta 200 caracteres")
    orden = q.get("orden")
    if orden is not None:
        m = re.fullmatch(r"([a-z_]{1,32}):(asc|desc)", orden)
        if not m or m.group(1) not in orden_permitido:
            raise Invalido("consulta: orden es <campo>:asc|desc con un campo permitido")
        orden = (m.group(1), m.group(2) == "desc")
    filtros = {}
    for k in filtros_permitidos:
        if k in q:
            if len(q[k]) > 64:
                raise Invalido(f"consulta: {k} hasta 64 caracteres")
            filtros[k] = q[k]
    return pagina, por_pagina, buscar, orden, filtros


def listar(items, q, buscar_en, filtros_permitidos=(), orden_permitido=(), orden_defecto=None, contar=()):
    """La única función de listados. items: lista de dicts. Devuelve {items, total, pagina, por_pagina, conteos}."""
    pagina, por_pagina, buscar, orden, filtros = params_listado(q, filtros_permitidos, orden_permitido)
    sel = items
    if buscar:
        palabras = normalizar(buscar).split()
        sel = [x for x in sel if all(p in normalizar(" ".join(str(x.get(c, "")) for c in buscar_en)) for p in palabras)]
    base_conteo = sel
    def coincide(x, k, v):   # un campo lista (por ejemplo los tipos de un programa) coincide si tiene ese valor
        y = x.get(k, "")
        return v in [str(e) for e in y] if isinstance(y, list) else str(y) == v
    for k, v in filtros.items():
        sel = [x for x in sel if coincide(x, k, v)]
    conteos = {}
    for c in contar:  # cantidad por valor de filtro, con la búsqueda y los otros filtros aplicados
        otros = base_conteo
        for k, v in filtros.items():
            if k != c:
                otros = [x for x in otros if coincide(x, k, v)]
        cnt = {}
        for x in otros:
            y = x.get(c, "")
            for e in (y if isinstance(y, list) else [y]):
                cnt[str(e)] = cnt.get(str(e), 0) + 1
        conteos[c] = cnt
    campo, desc = orden or orden_defecto or (None, False)
    if campo:
        sel = sorted(sel, key=lambda x: (x.get(campo) is None, x.get(campo) if not isinstance(x.get(campo), str) else normalizar(x.get(campo))),
                     reverse=desc)
    total = len(sel)
    ini = (pagina - 1) * por_pagina
    res = {"items": sel[ini:ini + por_pagina], "total": total, "pagina": pagina, "por_pagina": por_pagina}
    if contar:
        res["conteos"] = conteos
    return res
