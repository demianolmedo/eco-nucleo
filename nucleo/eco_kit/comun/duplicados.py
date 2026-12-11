"""Duplicados en el cerebro y en las memorias (mantenimiento; nota de NexOS del 9-dic-2026). SOLO INFORMA: nunca fusiona,
borra ni marca nada. Lo decide una persona (o el coordinador, con la regla de "marcar, no borrar").

- Exactos: el mismo cuerpo (sin el frontmatter, sin contar espacios ni mayúsculas).
- Parecidos por palabras: grupos de 3 palabras seguidas en común (Jaccard), desde `umbral` (0,6 por defecto).
  Solo notas de 20 palabras o más. Los candidatos salen de un índice invertido: no compara todas contra todas.
- Parecidos por significado: solo si el buscador ya tiene los vectores (no calcula ninguno) y hay hasta 800 notas.
  Coseno del promedio de los trozos de cada nota, desde 0,92.
No entran: los índices (MEMORY.md), los handoffs, el estado vigente, lo generado por el kit (sistema/kit), las plantillas
y, de los parecidos, las notas ya marcadas como superadas (se conservan a propósito; si son idénticas, sí salen como iguales)."""
import array, hashlib, json, operator, os, re, sys, time
from . import config

UMBRAL_PALABRAS, UMBRAL_SIGNIFICADO = 0.6, 0.92
MIN_PALABRAS, MAX_SIGNIFICADO, FRECUENTE = 20, 800, 50
SALTAR = {"MEMORY.md", "handoff_latest.md", "estado_vigente.md"}


def _cuerpo(texto):
    if texto.startswith("---\n") and "\n---" in texto[4:]:
        return texto[4:].split("\n---", 1)[1]
    return texto


def _notas(cfg):
    """[(ruta absoluta, ruta corta, texto)] del cerebro y de las memorias de todos los agentes."""
    from . import cerebro
    raices = [(cfg.r("cerebro"), "cerebro")] + [(cfg.memoria(n), f"memoria de {n}") for n in cfg.nombres()]
    kit = cfg.r("cerebro", "sistema", "kit")
    res, vistas = [], set()
    for base, nombre in raices:
        for d, dirs, archs in os.walk(base):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            if d == kit or d.startswith(kit + os.sep):
                continue
            for a in sorted(archs):
                ruta = os.path.join(d, a)
                if not a.endswith(".md") or a in SALTAR or ruta in vistas:
                    continue
                vistas.add(ruta)
                try:
                    with open(ruta, errors="ignore") as f:
                        txt = f.read(2 * 1024 * 1024)
                except OSError:
                    continue
                if cerebro.es_plantilla(txt):
                    continue
                corta = nombre + "/" + os.path.relpath(ruta, base)
                res.append((ruta, corta, txt))
    return res


def _palabras(texto):
    from ..servicio import validar
    return re.findall(r"\w+", validar.normalizar(_cuerpo(texto)), re.UNICODE)


def _superada_por(texto):
    m = re.search(r'^superada_por:\s*"?\[\[([^\]]+)\]\]', texto, re.M)
    return m.group(1).strip().lower() if m else None


def _nombre(corta):
    return os.path.splitext(os.path.basename(corta))[0].lower()


def _relacionadas(a, b):
    """True si alguna de las dos ya está superada: el parecido es esperable y ya está resuelto."""
    return bool(a[3] or b[3])


def _vectores(cfg, rutas):
    """{ruta: vector promedio normalizado} de lo que el buscador ya tiene calculado. Vacío si no hay nada."""
    from . import buscador
    if not os.path.exists(buscador._base(cfg)):
        return {}
    con = buscador._abrir(cfg)
    try:
        suma = {}
        for ruta, vb in con.execute("SELECT t.ruta, v.v FROM vec v JOIN trozos t ON t.rowid = v.id"):
            if ruta not in rutas:
                continue
            v = array.array("f")
            v.frombytes(vb)
            if ruta in suma:
                suma[ruta] = array.array("f", map(operator.add, suma[ruta], v))
            else:
                suma[ruta] = v
    finally:
        con.close()
    res = {}
    for r, v in suma.items():
        n = sum(x * x for x in v) ** 0.5 or 1.0
        res[r] = array.array("f", [x / n for x in v])
    return res


def buscar(cfg, umbral=UMBRAL_PALABRAS, umbral_sig=UMBRAL_SIGNIFICADO):
    """Devuelve {"notas", "exactos": [[rutas]], "parecidos": [{a, b, parecido}], "por_significado": [...], "aviso"?}."""
    notas = []
    for ruta, corta, txt in _notas(cfg):
        pal = _palabras(txt)
        notas.append((ruta, corta, pal, _superada_por(txt)))
    res = {"notas": len(notas), "exactos": [], "parecidos": [], "por_significado": []}
    huellas = {}
    for n in notas:
        if n[2]:
            huellas.setdefault(hashlib.sha256(" ".join(n[2]).encode()).hexdigest(), []).append(n)
    exactos = set()
    for grupo in huellas.values():
        if len(grupo) > 1:
            res["exactos"].append(sorted(x[1] for x in grupo))
            exactos.update(x[1] for x in grupo)
    # parecidos por palabras: grupos de 3 palabras, candidatos por índice invertido (los grupos muy repetidos no cuentan)
    tejas, indice = {}, {}
    for i, n in enumerate(notas):
        if len(n[2]) < MIN_PALABRAS:
            continue
        t = {" ".join(n[2][k:k + 3]) for k in range(len(n[2]) - 2)}
        tejas[i] = t
        for x in t:
            indice.setdefault(x, []).append(i)
    comunes = {}
    for x, quienes in indice.items():
        if 1 < len(quienes) <= FRECUENTE:
            for a_ in range(len(quienes)):
                for b_ in range(a_ + 1, len(quienes)):
                    k = (quienes[a_], quienes[b_])
                    comunes[k] = comunes.get(k, 0) + 1
    for (i, j), c in comunes.items():
        a, b = notas[i], notas[j]
        if (a[1] in exactos and b[1] in exactos) or _relacionadas(a, b):
            continue
        jac = c / (len(tejas[i]) + len(tejas[j]) - c)
        if jac >= umbral:
            res["parecidos"].append({"a": a[1], "b": b[1], "parecido": round(jac, 3)})
    res["parecidos"].sort(key=lambda d: -d["parecido"])
    # por significado: solo con vectores ya calculados
    por_ruta = {n[0]: n for n in notas}
    vec = _vectores(cfg, set(por_ruta)) if len(notas) <= MAX_SIGNIFICADO else {}
    if len(notas) > MAX_SIGNIFICADO:
        res["aviso"] = f"por significado: salteado, hay más de {MAX_SIGNIFICADO} notas"
    elif not vec:
        res["aviso"] = "por significado: salteado, el buscador no tiene vectores calculados"
    ya = {(d["a"], d["b"]) for d in res["parecidos"]} | {(d["b"], d["a"]) for d in res["parecidos"]}
    rutas = sorted(vec)
    for x in range(len(rutas)):
        for y in range(x + 1, len(rutas)):
            a, b = por_ruta[rutas[x]], por_ruta[rutas[y]]
            if (a[1], b[1]) in ya or (a[1] in exactos and b[1] in exactos) or _relacionadas(a, b):
                continue
            cos = sum(map(operator.mul, vec[rutas[x]], vec[rutas[y]]))
            if cos >= umbral_sig:
                res["por_significado"].append({"a": a[1], "b": b[1], "parecido": round(cos, 3)})
    res["por_significado"].sort(key=lambda d: -d["parecido"])
    return res


def main(argv):
    """eco cerebro duplicados [--umbral 0.6] [--json]"""
    cfg = config.cargar()
    umbral, como_json = UMBRAL_PALABRAS, False
    resto = list(argv)
    if "--json" in resto:
        resto.remove("--json")
        como_json = True
    if resto[:1] == ["--umbral"] and len(resto) == 2:
        try:
            umbral = float(resto[1])
        except ValueError:
            umbral = -1
        resto = []
    if resto or not 0 < umbral <= 1:
        print("uso: eco cerebro duplicados [--umbral 0.6] [--json]   (solo informa: nunca fusiona ni borra)", file=sys.stderr)
        return 2
    r = buscar(cfg, umbral)
    if como_json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    print(f"Duplicados en {r['notas']} notas ({time.strftime('%Y-%m-%d')}). Solo informe: no se cambió nada.")
    print(f"\nIguales ({len(r['exactos'])} grupos):")
    for g in r["exactos"][:50]:
        print("  - " + "  =  ".join(g))
    print(f"\nParecidas por palabras, desde {umbral:.0%} ({len(r['parecidos'])}):")
    for d in r["parecidos"][:50]:
        print(f"  - {d['parecido']:.0%}  {d['a']}  ~  {d['b']}")
    print(f"\nParecidas por significado ({len(r['por_significado'])}):")
    for d in r["por_significado"][:50]:
        print(f"  - {d['parecido']:.0%}  {d['a']}  ~  {d['b']}")
    if r.get("aviso"):
        print("\nAviso: " + r["aviso"])
    return 0
