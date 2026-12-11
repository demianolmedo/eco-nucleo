"""Plantillas de equipo por rubro (fase 11b): listar, cargar, validar y personalizar.

Las plantillas viajan dentro de la app firmada (plantillas/equipos/rubros/<id>.json). No se bajan de internet ni se cargan
desde una carpeta del usuario. Toda plantilla pasa por `validar` también al cargarla, aunque sea nuestra:
- de 2 a 4 agentes y un solo coordinador;
- nivel "pide" o "lee", nunca "libre" (E4);
- herramientas del catálogo y disponibles; las de los grupos trabajo y datos solo como sugeridas (nacen apagadas);
- sin canal (Telegram se elige en el paso 7);
- de 3 a 5 tareas, cada una con un cron de 5 campos que corre como mucho una vez por día y un agente de la plantilla que
  tiene la herramienta "tareas";
- de 3 a 5 preguntas, de texto (hasta 80) o de opciones (de 2 a 5); solo "negocio" puede ser obligatoria;
- ningún campo desconocido, ningún texto con saltos de línea y todos los largos dentro de su tope.

`personalizar` trata las respuestas como datos: las limpia y las usa solo en la marca {negocio} (función, reglas y texto
de las tareas), en un bloque rotulado "Datos del negocio" de la presentación y en la nota "Datos del negocio" del cerebro.
No llama a ningún modelo y no toca la red.
"""
import json, os, re

ORDEN = ("inmobiliaria", "clinica", "comercio", "servicios", "educacion", "logistica", "hospedaje")
NIVELES_PLANTILLA = ("pide", "lee")          # E4: nunca "libre"
GRUPOS_SOLO_SUGERIDAS = ("trabajo", "datos")
RE_ID = re.compile(r"[a-z][a-z0-9-]{1,30}")
RE_CLAVE = re.compile(r"[a-z0-9][a-z0-9-]{0,24}")
SIN_NEGOCIO = "tu negocio"
CAMPOS = {"version", "id", "nombre", "resumen", "agentes", "tareas", "preguntas"}
CAMPOS_AGENTE = {"clave", "rol", "nombre_visible", "funcion", "nivel", "herramientas", "sugeridas", "reglas"}
CAMPOS_TAREA = {"clave", "agente", "cron", "titulo", "texto", "encendida"}
CAMPOS_PREGUNTA = {"clave", "texto", "tipo", "max", "obligatoria", "opciones"}
LIMITES_CRON = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]


class PlantillaInvalida(ValueError):
    pass


def carpeta():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "plantillas", "equipos", "rubros")


# ---------------- validación ----------------
def _texto(v, tope, donde, vacio=False):
    if not isinstance(v, str):
        raise PlantillaInvalida(f"{donde}: tiene que ser un texto")
    if not vacio and not v.strip():
        raise PlantillaInvalida(f"{donde}: no puede estar vacío")
    if len(v) > tope:
        raise PlantillaInvalida(f"{donde}: hasta {tope} caracteres")
    if any(c in v for c in "\n\r") or any(ord(c) < 32 for c in v):
        raise PlantillaInvalida(f"{donde}: sin saltos de línea ni caracteres de control")


def _campos(d, permitidos, donde):
    if not isinstance(d, dict):
        raise PlantillaInvalida(f"{donde}: tiene que ser un objeto")
    raros = set(d) - permitidos
    if raros:
        raise PlantillaInvalida(f"{donde}: campo desconocido: {', '.join(sorted(raros))}")


def _cron_campo(expr, lo, hi):
    valores = set()
    for parte in expr.split(","):
        paso = 1
        if "/" in parte:
            parte, p = parte.split("/", 1)
            if not p.isdigit():
                raise ValueError(expr)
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


def cron(expr):
    """Los conjuntos de valores de un cron de 5 campos (mismo formato que las tareas fijas del núcleo)."""
    campos = str(expr).split()
    if len(campos) != 5:
        raise PlantillaInvalida(f"cron {expr!r}: lleva 5 campos")
    try:
        return [_cron_campo(x, lo, hi) for x, (lo, hi) in zip(campos, LIMITES_CRON)]
    except ValueError:
        raise PlantillaInvalida(f"cron {expr!r}: campo no válido")


def validar(p):
    """Devuelve la plantilla si cumple todo; si no, PlantillaInvalida con el motivo."""
    from . import herramientas as catalogo
    _campos(p, CAMPOS, "plantilla")
    if set(p) != CAMPOS:
        raise PlantillaInvalida(f"plantilla: faltan {', '.join(sorted(CAMPOS - set(p)))}")
    if p["version"] != 1:
        raise PlantillaInvalida("version: 1")
    if not isinstance(p["id"], str) or not RE_ID.fullmatch(p["id"]):
        raise PlantillaInvalida("id no válido")
    _texto(p["nombre"], 40, "nombre")
    _texto(p["resumen"], 60, "resumen")

    ags = p["agentes"]
    if not isinstance(ags, list) or not 2 <= len(ags) <= 4:
        raise PlantillaInvalida("agentes: de 2 a 4")
    por_id = catalogo.por_id()
    claves, con_tareas = set(), set()
    for i, a in enumerate(ags):
        donde = f"agente {i + 1}"
        if isinstance(a, dict) and "canal" in a:
            raise PlantillaInvalida(f"{donde}: una plantilla no trae canal (Telegram se elige en el paso 7)")
        _campos(a, CAMPOS_AGENTE, donde)
        if set(a) != CAMPOS_AGENTE:
            raise PlantillaInvalida(f"{donde}: faltan {', '.join(sorted(CAMPOS_AGENTE - set(a)))}")
        if not isinstance(a["clave"], str) or not RE_CLAVE.fullmatch(a["clave"]) or a["clave"] in claves or a["clave"] == "dueno":
            raise PlantillaInvalida(f"{donde}: clave no válida o repetida")
        claves.add(a["clave"])
        if a["rol"] not in ("coordinador", "area", "auditor"):
            raise PlantillaInvalida(f"{donde}: rol desconocido")
        _texto(a["nombre_visible"], 40, f"{donde}.nombre_visible")
        _texto(a["funcion"], 80, f"{donde}.funcion")
        if a["nivel"] not in NIVELES_PLANTILLA:
            raise PlantillaInvalida(f"{donde}: nivel {a['nivel']!r} no permitido; una plantilla da como mucho 'pide' (E4)")
        for campo in ("herramientas", "sugeridas"):
            lista = a[campo]
            if not isinstance(lista, list) or len(set(map(str, lista))) != len(lista):
                raise PlantillaInvalida(f"{donde}.{campo}: lista sin repetidos")
            for h in lista:
                info = por_id.get(h) if isinstance(h, str) else None
                if not info:
                    raise PlantillaInvalida(f"{donde}.{campo}: la herramienta {h!r} no existe en el catálogo")
                if not info.get("disponible", True):
                    raise PlantillaInvalida(f"{donde}.{campo}: la herramienta {h} no está disponible todavía")
                solo_sug = info.get("grupo") in GRUPOS_SOLO_SUGERIDAS
                if campo == "herramientas" and solo_sug:
                    raise PlantillaInvalida(f"{donde}: {h} va en sugeridas (nace apagada y se enciende desde la ficha)")
                if campo == "sugeridas" and not solo_sug:
                    raise PlantillaInvalida(f"{donde}: en sugeridas solo van herramientas de trabajo o de datos")
        if not isinstance(a["reglas"], list) or len(a["reglas"]) > 6:
            raise PlantillaInvalida(f"{donde}.reglas: hasta 6")
        for j, r in enumerate(a["reglas"]):
            _texto(r, 160, f"{donde}.reglas[{j + 1}]")
        if "tareas" in a["herramientas"]:
            con_tareas.add(a["clave"])
    if sum(1 for a in ags if a["rol"] == "coordinador") != 1:
        raise PlantillaInvalida("agentes: tiene que haber un solo coordinador")

    ts = p["tareas"]
    if not isinstance(ts, list) or not 3 <= len(ts) <= 5:
        raise PlantillaInvalida("tareas: de 3 a 5")
    vistas = set()
    for i, t in enumerate(ts):
        donde = f"tarea {i + 1}"
        _campos(t, CAMPOS_TAREA, donde)
        if set(t) != CAMPOS_TAREA:
            raise PlantillaInvalida(f"{donde}: faltan {', '.join(sorted(CAMPOS_TAREA - set(t)))}")
        if not isinstance(t["clave"], str) or not RE_CLAVE.fullmatch(t["clave"]) or t["clave"] in vistas:
            raise PlantillaInvalida(f"{donde}: clave no válida o repetida")
        vistas.add(t["clave"])
        if t["agente"] not in claves:
            raise PlantillaInvalida(f"{donde}: el agente {t['agente']!r} no está en la plantilla")
        if t["agente"] not in con_tareas:
            raise PlantillaInvalida(f"{donde}: el agente {t['agente']} no tiene la herramienta tareas")
        c = cron(t["cron"])
        if len(c[0]) != 1 or len(c[1]) != 1:
            raise PlantillaInvalida(f"{donde}: una tarea corre como mucho una vez por día (cron {t['cron']!r})")
        _texto(t["titulo"], 60, f"{donde}.titulo")
        _texto(t["texto"], 600, f"{donde}.texto")
        if not isinstance(t["encendida"], bool):
            raise PlantillaInvalida(f"{donde}.encendida: true o false")

    ps = p["preguntas"]
    if not isinstance(ps, list) or not 3 <= len(ps) <= 5:
        raise PlantillaInvalida("preguntas: de 3 a 5")
    vistas = set()
    for i, q in enumerate(ps):
        donde = f"pregunta {i + 1}"
        _campos(q, CAMPOS_PREGUNTA, donde)
        if not isinstance(q.get("clave"), str) or not RE_CLAVE.fullmatch(q["clave"]) or q["clave"] in vistas:
            raise PlantillaInvalida(f"{donde}: clave no válida o repetida")
        vistas.add(q["clave"])
        _texto(q.get("texto"), 80, f"{donde}.texto")
        if q.get("tipo") == "texto":
            if "opciones" in q or not isinstance(q.get("max"), int) or not 1 <= q["max"] <= 80:
                raise PlantillaInvalida(f"{donde}: una pregunta de texto lleva max de 1 a 80 y no lleva opciones")
        elif q.get("tipo") == "opciones":
            ops = q.get("opciones")
            if "max" in q or not isinstance(ops, list) or not 2 <= len(ops) <= 5 or len(set(ops)) != len(ops):
                raise PlantillaInvalida(f"{donde}: de 2 a 5 opciones distintas")
            for o in ops:
                _texto(o, 40, f"{donde}.opciones")
        else:
            raise PlantillaInvalida(f"{donde}: tipo texto u opciones")
        if q.get("obligatoria", False) not in (True, False) or (q.get("obligatoria") and q["clave"] != "negocio"):
            raise PlantillaInvalida(f"{donde}: solo el nombre del negocio puede ser obligatorio")
    return p


# ---------------- listar y cargar ----------------
def cargar(pid):
    if pid not in ORDEN:
        raise LookupError("no existe esa plantilla")
    with open(os.path.join(carpeta(), f"{pid}.json")) as f:
        return validar(json.load(f))


def listar():
    """[{id, nombre, resumen}] en el orden fijo de DISENO 4.1. Una plantilla que no valida no se lista."""
    res = []
    for pid in ORDEN:
        try:
            p = cargar(pid)
        except (OSError, ValueError, LookupError):
            continue
        res.append({"id": p["id"], "nombre": p["nombre"], "resumen": p["resumen"]})
    return res


# ---------------- personalizar ----------------
def limpiar(valor, tope):
    """Una respuesta es un dato: sin saltos de línea ni controles, espacios juntos y recortada a su tope."""
    s = "".join(" " if (ord(c) < 32 or ord(c) == 127 or c in "  ") else c for c in str(valor or ""))
    return re.sub(r"\s+", " ", s).strip()[:tope].strip()


def respuestas_limpias(p, respuestas):
    res = {}
    for q in p["preguntas"]:
        v = (respuestas or {}).get(q["clave"])
        if v is None:
            continue
        if q["tipo"] == "opciones":
            if v in q["opciones"]:
                res[q["clave"]] = v
        else:
            v = limpiar(v, q["max"])
            if v:
                res[q["clave"]] = v
    return res


def bloque_datos(p, limpias):
    """Renglones rotulados del bloque "Datos del negocio": [(rótulo, valor)], en el orden de las preguntas."""
    return [(q["texto"].strip("¿?").strip(), limpias[q["clave"]]) for q in p["preguntas"] if q["clave"] in limpias]


def personalizar(p, respuestas, tareas_elegidas):
    """Agentes y tareas listos para asistente.config_desde, y los datos del negocio para la nota del cerebro."""
    p = validar(json.loads(json.dumps(p)))
    limpias = respuestas_limpias(p, respuestas)
    negocio = limpias.get("negocio") or SIN_NEGOCIO
    marca = lambda t: t.replace("{negocio}", negocio)  # noqa: E731: la única marca que se reemplaza
    datos = bloque_datos(p, limpias)
    presentacion = ("Datos del negocio:\n" + "\n".join(f"- {r}: {v}" for r, v in datos))[:600] if datos else ""
    agentes = [{"clave": a["clave"], "rol": a["rol"], "nombre_visible": a["nombre_visible"], "funcion": marca(a["funcion"])[:80],
                "nivel": a["nivel"], "herramientas": list(a["herramientas"]), "sugeridas": list(a["sugeridas"]),
                "reglas": [marca(r)[:160] for r in a["reglas"]], "presentacion": presentacion} for a in p["agentes"]]
    elegidas = set(tareas_elegidas if tareas_elegidas is not None else [t["clave"] for t in p["tareas"] if t["encendida"]])
    tareas = [{"clave": t["clave"], "agente": t["agente"], "cron": t["cron"], "titulo": t["titulo"], "texto": marca(t["texto"])[:600]}
              for t in p["tareas"] if t["clave"] in elegidas]
    return {"agentes": agentes, "tareas": tareas, "datos_negocio": [{"rotulo": r, "valor": v} for r, v in datos], "negocio": negocio}
