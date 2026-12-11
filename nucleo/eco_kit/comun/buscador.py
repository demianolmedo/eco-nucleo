"""Buscador sobre memorias, cerebro, handoffs y (1.2.0) las fuentes de solo lectura del cerebro ("biblioteca").

Por palabras (SQLite FTS5, sin tildes ni mayúsculas) y, si la instalación lo configura (cerebro.semantico), también por
significado con embeddings locales (Ollama en este equipo). Las dos listas se combinan por rango (RRF), como brain-search.
No indexa los índices de memoria (son punteros). Si la base está dañada dice "no se pudo buscar", nunca "no hay nada".
Lo superado va al final; lo archivado y la bandeja de entrada, después de lo vigente.

`eco buscar --pista` es el modo del hook UserPromptSubmit: lee el mensaje por stdin y deja hasta N punteros
`[cerebro] …` (cerebro.pista_max). Nunca falla ni demora la respuesta: ante cualquier problema no imprime nada.
"""
import array, json, operator, os, re, sqlite3, sys, time, urllib.request
from .. import plataforma
from . import config
from .salida import anotar

aprobacion_chat = None  # 1.2.1: lo fija la capa de plataforma (mac/permisos.desde_chat)

NO_INDEXAR = {"MEMORY.md"}
EXT_BIBLIOTECA = (".md", ".txt", ".markdown")
MAX_ARCHIVO = 2 * 1024 * 1024
EMBEBER_POR_CORRIDA = 400   # el resto queda para la próxima indexación (el latido indexa cada 15 min)
LOTE = 32


def _base(cfg):
    return cfg.r("registro", "busqueda.sqlite")


def _fuentes(cfg):
    """[(carpeta, dueño, extensiones)]: dueño es el agente de esa memoria, 'cerebro', 'biblioteca' o 'conversacion'."""
    from . import conversaciones
    res = [(cfg.memoria(n), n, (".md",)) for n in cfg.nombres()] + [(cfg.r("cerebro"), "cerebro", (".md",))]
    res += [(f, "biblioteca", EXT_BIBLIOTECA) for f in cfg.cerebro.get("fuentes") or [] if os.path.isdir(f)]
    if conversaciones.activas(cfg) and os.path.isdir(conversaciones.carpeta(cfg)):  # fase 7: con el interruptor apagado, no se indexan
        res.append((conversaciones.carpeta(cfg), conversaciones.FUENTE, (".md",)))
    if os.path.isdir(_diarios(cfg)):   # conciencia de la máquina: el diario del equipo, su propia fuente (no "cerebro")
        res.append((_diarios(cfg), FUENTE_MAQUINA, (".md",)))
    return res


FUENTE_MAQUINA = "maquina"
DESPUES_DE_LAS_NOTAS = ("conversacion", FUENTE_MAQUINA)   # cuentan lo que pasó o se habló, no lo que quedó decidido


def _diarios(cfg):
    return cfg.r("cerebro", "sistema", "maquina")


def _abrir(cfg):
    con = sqlite3.connect(_base(cfg), timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE IF NOT EXISTS archivos(ruta TEXT PRIMARY KEY, fuente TEXT, mtime REAL, superada INTEGER)")
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS trozos USING fts5(ruta UNINDEXED, fuente UNINDEXED, titulo, cuerpo, "
                "tokenize='unicode61 remove_diacritics 2')")
    con.execute("CREATE TABLE IF NOT EXISTS vec(id INTEGER PRIMARY KEY, v BLOB)")
    con.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
    return con


def _trozos(texto):
    """Parte una nota por secciones '## '. Devuelve [(título, cuerpo)]."""
    partes, titulo, actual = [], "", []
    for linea in texto.splitlines():
        if linea.startswith("## "):
            if "".join(actual).strip():
                partes.append((titulo, "\n".join(actual)))
            titulo, actual = linea[3:].strip(), []
        else:
            actual.append(linea)
    if "".join(actual).strip():
        partes.append((titulo, "\n".join(actual)))
    return partes


# --- embeddings (opcionales) ------------------------------------------------------------------------------------------
def _sem(cfg):
    s = cfg.cerebro.get("semantico") or {}
    return s if s.get("url") and s.get("modelo") else None


def _embeber(sem, textos, para_consulta=False, timeout=30, keep_alive=None):
    """Lista de vectores normalizados. Lanza OSError/ValueError si Ollama no responde.
    keep_alive=0 descarga el modelo de la memoria después de este pedido (lo usa la indexación en tandas)."""
    pref = ("search_query: " if para_consulta else "search_document: ") if "nomic" in sem["modelo"] else ""
    d = {"model": sem["modelo"], "input": [pref + t[:6000] for t in textos], "truncate": True}
    if keep_alive is not None:
        d["keep_alive"] = keep_alive
    cuerpo = json.dumps(d).encode()
    req = urllib.request.Request(sem["url"].rstrip("/") + "/api/embed", data=cuerpo, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        vecs = json.load(r)["embeddings"]
    res = []
    for v in vecs:
        n = sum(x * x for x in v) ** 0.5 or 1.0
        res.append(array.array("f", [x / n for x in v]))
    return res


def _embeber_pendientes(cfg, con, maximo, descargar=False, parar=None):
    """Calcula hasta `maximo` vectores. descargar: el último pedido de la tanda lleva keep_alive 0. parar(): si devuelve
    True entre lote y lote, se corta (un pedido del usuario empezó). Devuelve cuántos calculó."""
    sem = _sem(cfg)
    if not sem or maximo <= 0:
        return 0
    if (con.execute("SELECT v FROM meta WHERE k='modelo'").fetchone() or [None])[0] != sem["modelo"]:
        con.execute("DELETE FROM vec")
        con.execute("INSERT OR REPLACE INTO meta VALUES('modelo', ?)", (sem["modelo"],))
    filas = con.execute("SELECT rowid, ruta, titulo, cuerpo FROM trozos WHERE rowid NOT IN (SELECT id FROM vec) LIMIT ?",
                        (maximo,)).fetchall()
    hechos = 0
    for i in range(0, len(filas), LOTE):
        lote = filas[i:i + LOTE]
        if parar and hechos and parar():
            break
        ultimo = descargar and i + LOTE >= len(filas)
        try:
            vecs = _embeber(sem, [f"{os.path.basename(r)} | {t}\n{c}" for _, r, t, c in lote], keep_alive=0 if ultimo else None)
        except (OSError, ValueError, KeyError):
            break  # sin Ollama: queda pendiente para la próxima; la búsqueda por palabras sigue
        for (rid, *_), v in zip(lote, vecs):
            con.execute("INSERT OR REPLACE INTO vec VALUES(?, ?)", (rid, v.tobytes()))
        hechos += len(lote)
        con.commit()
    return hechos


# --- índice -----------------------------------------------------------------------------------------------------------
def _recorrer(carpeta, exts, biblioteca):
    for base, dirs, archs in os.walk(carpeta):
        if biblioteca:
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", ".git")]
        for a in archs:
            if not a.lower().endswith(exts) or a in NO_INDEXAR:
                continue
            ruta = os.path.join(base, a)
            if biblioteca and os.path.islink(ruta):
                continue
            yield ruta


def pendientes(cfg):
    """(trozos indexados, trozos con vector). Sin búsqueda por significado, el segundo es 0."""
    con = _abrir(cfg)
    try:
        return con.execute("SELECT count(*) FROM trozos").fetchone()[0], con.execute("SELECT count(*) FROM vec").fetchone()[0]
    finally:
        con.close()


OCUPADO_S = 600


def ocupado(cfg):
    """True si hay un pedido en curso: quien atiende pedidos (el panel de NexOS, el servicio de la app) toca
    <raíz>/registro/ocupado al empezar y lo borra al terminar. Si quedó de un corte, vale 10 minutos."""
    try:
        return time.time() - os.path.getmtime(cfg.r("registro", "ocupado")) < OCUPADO_S
    except OSError:
        return False


def _prioridad_baja():
    """Nice 19 donde existe (Mac y Linux). La entrada y salida en clase idle la pone la unidad de systemd en NexOS."""
    try:
        os.nice(19 - os.nice(0))
    except (AttributeError, OSError):
        pass


def indexar_tanda(cfg, tanda=EMBEBER_POR_CORRIDA):
    """Mantenimiento: índice por palabras al día (siempre, es barato) y hasta `tanda` vectores con prioridad baja, solo si
    no hay un pedido en curso; corta entre lotes si empieza uno y descarga el modelo al terminar.
    Devuelve {"reindexados", "quitados", "vectores", "pendientes", "saltado"?}."""
    _prioridad_baja()
    cambiados, quitados = indexar(cfg, embeber=0)
    res = {"reindexados": cambiados, "quitados": quitados, "vectores": 0}
    if not _sem(cfg):
        res["saltado"] = "la búsqueda por significado está apagada"
    elif ocupado(cfg):
        res["saltado"] = "hay un pedido en curso"
    else:
        with open(_base(cfg) + ".candado", "w") as cand:
            plataforma.bloquear(cand)
            con = _abrir(cfg)
            res["vectores"] = _embeber_pendientes(cfg, con, tanda, descargar=True, parar=lambda: ocupado(cfg))
            con.close()
    total, con_vec = pendientes(cfg)
    res["pendientes"] = (total - con_vec) if _sem(cfg) else 0
    return res


def indexar(cfg, embeber=EMBEBER_POR_CORRIDA):
    """Actualiza el índice con lo que cambió. Devuelve (archivos reindexados, archivos quitados)."""
    os.makedirs(cfg.r("registro"), exist_ok=True)
    with open(_base(cfg) + ".candado", "w") as cand:
        plataforma.bloquear(cand)
        con = _abrir(cfg)
        vistos, cambiados = set(), 0
        conocidos = {r: (m, f) for r, m, f in con.execute("SELECT ruta, mtime, fuente FROM archivos")}
        diarios = _diarios(cfg) + os.sep
        for carpeta, fuente, exts in _fuentes(cfg):
            for ruta in _recorrer(carpeta, exts, fuente == "biblioteca"):
                if ruta in vistos or (fuente == "cerebro" and ruta.startswith(diarios)):   # el diario es de la fuente "maquina"
                    continue
                vistos.add(ruta)
                try:
                    st = os.stat(ruta)
                except OSError:
                    continue
                if conocidos.get(ruta) == (st.st_mtime, fuente) or st.st_size > MAX_ARCHIVO:
                    continue
                try:
                    texto = open(ruta, errors="ignore").read()
                except OSError:
                    continue
                _quitar(con, ruta)
                for titulo, cuerpo in _trozos(texto):
                    con.execute("INSERT INTO trozos(ruta, fuente, titulo, cuerpo) VALUES(?,?,?,?)", (ruta, fuente, titulo, cuerpo))
                sup = 1 if re.search(r"^superada_por:\s*\S", texto, re.M) else 0
                con.execute("INSERT OR REPLACE INTO archivos VALUES(?,?,?,?)", (ruta, fuente, st.st_mtime, sup))
                cambiados += 1
        quitados = [r for r in conocidos if r not in vistos]
        for r in quitados:
            _quitar(con, r)
            con.execute("DELETE FROM archivos WHERE ruta=?", (r,))
        con.commit()
        _embeber_pendientes(cfg, con, embeber)
        con.close()
    return cambiados, len(quitados)


def _quitar(con, ruta):
    con.execute("DELETE FROM vec WHERE id IN (SELECT rowid FROM trozos WHERE ruta=?)", (ruta,))
    con.execute("DELETE FROM trozos WHERE ruta=?", (ruta,))


# --- búsqueda ---------------------------------------------------------------------------------------------------------
def marca(cfg, ruta):
    """ARCHIVO (cerebro/4-archivo o memory-archive), ENTRADA (cerebro/0-entrada) o ''."""
    if ruta.startswith(cfg.r("cerebro", "4-archivo") + os.sep) or f"{os.sep}memory-archive{os.sep}" in ruta:
        return "ARCHIVO"
    if ruta.startswith(cfg.r("cerebro", "0-entrada") + os.sep):
        return "ENTRADA"
    return ""


def _por_palabras(con, palabras):
    sql = ("SELECT t.rowid, t.ruta, t.fuente, t.titulo, snippet(trozos, 3, '', '', ' … ', 24), a.superada "
           "FROM trozos t JOIN archivos a ON a.ruta = t.ruta WHERE trozos MATCH ? ORDER BY a.superada, bm25(trozos) LIMIT 60")
    filas = con.execute(sql, (" ".join(f'"{p}"' for p in palabras),)).fetchall()
    if not filas and len(palabras) > 1:
        filas = con.execute(sql, (" OR ".join(f'"{p}"' for p in palabras),)).fetchall()
    return filas


def _por_significado(cfg, con, consulta, timeout):
    sem = _sem(cfg)
    if not sem or not con.execute("SELECT 1 FROM vec LIMIT 1").fetchone():
        return []
    try:
        q = _embeber(sem, [consulta], para_consulta=True, timeout=timeout)[0]
    except (OSError, ValueError, KeyError):
        return []
    mejores = []
    for rid, vb in con.execute("SELECT id, v FROM vec"):
        v = array.array("f")
        v.frombytes(vb)
        mejores.append((sum(map(operator.mul, q, v)), rid))
    mejores.sort(reverse=True)
    ids = [rid for _, rid in mejores[:60]]
    if not ids:
        return []
    marcas = ",".join("?" * len(ids))
    datos = {r[0]: r for r in con.execute(
        f"SELECT t.rowid, t.ruta, t.fuente, t.titulo, substr(t.cuerpo, 1, 220), a.superada FROM trozos t "
        f"JOIN archivos a ON a.ruta = t.ruta WHERE t.rowid IN ({marcas})", ids)}
    return [datos[i] for i in ids if i in datos]


def buscar(cfg, consulta, fuentes=None, n=8, actualizar=True, timeout_sem=5, modo="ambos"):
    """Devuelve [(ruta, fuente, título, pedazo, superada)]. Lanza sqlite3.Error si la base no sirve.
    modo: "ambos" (por defecto), "palabras" o "significado" (este último lo usa la medición)."""
    palabras = re.findall(r"\w+", consulta, re.UNICODE)
    if not palabras:
        return []
    if actualizar:
        indexar(cfg, embeber=0)
    con = _abrir(cfg)
    lex = _por_palabras(con, palabras) if modo != "significado" else []
    sig = _por_significado(cfg, con, consulta, timeout_sem) if modo != "palabras" else []
    con.close()
    puntaje, fila = {}, {}
    for lista in (lex, sig):
        for pos, f in enumerate(lista):
            puntaje[f[0]] = puntaje.get(f[0], 0) + 1 / (60 + pos)
            fila.setdefault(f[0], f)
    # fase 7: las conversaciones siempre después de las notas (dicen lo que se habló, no lo que quedó decidido)
    orden = sorted(puntaje, key=lambda i: (fila[i][2] in DESPUES_DE_LAS_NOTAS, fila[i][5], marca(cfg, fila[i][1]) != "", -puntaje[i]))
    vistos, res = set(), []
    for i in orden:
        _, ruta, fuente, titulo, pedazo, sup = fila[i]
        if (fuentes and fuente not in fuentes) or ruta in vistos:
            continue
        vistos.add(ruta)
        res.append((ruta, fuente, titulo, " ".join((pedazo or "").split()), bool(sup)))
        if len(res) >= n:
            break
    return res


def buscar_con_modo(cfg, consulta, fuentes=None, n=8, actualizar=True, timeout_sem=5):
    """Fase 7: como buscar(), y además dice con qué buscó. Si la búsqueda por significado está encendida pero Ollama no
    responde, busca por palabras y lo dice (nunca "no hay nada" por un buscador caído).
    Devuelve (resultados, {"modo_usado": "palabras"|"significado", "motivo"?})."""
    sem = _sem(cfg)
    modo = {"modo_usado": "palabras"}
    if sem:
        try:
            _embeber(sem, [consulta or "prueba"], para_consulta=True, timeout=timeout_sem)
            modo = {"modo_usado": "significado"}
        except (OSError, ValueError, KeyError):
            modo = {"modo_usado": "palabras", "motivo": "El buscador por significado no responde: busqué solo por palabras"}
    return buscar(cfg, consulta, fuentes, n, actualizar, timeout_sem if modo["modo_usado"] == "significado" else 0.01), modo


def medir(cfg, banco, n=5):
    """Acierto del buscador con un banco de preguntas: [{"pregunta": str, "esperada": str o [str]}], donde "esperada" es
    un pedazo de la ruta de la nota correcta (por ejemplo "precios-2026.md"). Por cada modo disponible da acierto en el
    primer lugar, en los primeros `n` y el MRR. Sin modelo; el modo "significado" solo si está encendido y responde.
    Anota el resultado en registro/medicion-buscador.jsonl para ver la tendencia."""
    preguntas = []
    for i, p in enumerate(banco if isinstance(banco, list) else []):
        if not isinstance(p, dict) or not isinstance(p.get("pregunta"), str) or not p["pregunta"].strip():
            raise ValueError(f"pregunta {i + 1}: lleva pregunta (texto) y esperada (texto o lista)")
        esp = p.get("esperada")
        esp = [esp] if isinstance(esp, str) else esp
        if not esp or not all(isinstance(e, str) and e for e in esp):
            raise ValueError(f"pregunta {i + 1}: lleva pregunta (texto) y esperada (texto o lista)")
        preguntas.append((p["pregunta"], esp))
    if not preguntas:
        raise ValueError("el banco está vacío")
    indexar(cfg, embeber=0)
    modos = ["palabras"]
    sem = _sem(cfg)
    if sem:
        try:
            _embeber(sem, ["prueba"], para_consulta=True, timeout=5)
            modos += ["significado", "ambos"]
        except (OSError, ValueError, KeyError):
            pass
    res = {"preguntas": len(preguntas), "n": n, "modos": {}, "fallas": {}}
    for m in modos:
        primero = top = rr = 0
        fallas = []
        for pregunta, esp in preguntas:
            rutas = [r[0] for r in buscar(cfg, pregunta, n=n, actualizar=False, modo=m)]
            pos = next((i for i, r in enumerate(rutas) if any(e in r for e in esp)), None)
            if pos is None:
                fallas.append(pregunta)
                continue
            primero += pos == 0
            top += 1
            rr += 1 / (pos + 1)
        k = len(preguntas)
        res["modos"][m] = {"primero": round(primero / k, 3), f"en_{n}": round(top / k, 3), "mrr": round(rr / k, 3)}
        res["fallas"][m] = fallas[:20]
    if not sem:
        res["aviso"] = "la búsqueda por significado está apagada: solo se midió por palabras"
    elif "significado" not in modos:
        res["aviso"] = "el buscador por significado no responde: solo se midió por palabras"
    try:
        fd = os.open(cfg.r("registro", "medicion-buscador.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(json.dumps({"t": int(time.time()), **{k: v for k, v in res.items() if k != "fallas"}}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return res


def fuentes_de(cfg, agente):
    """Qué puede buscar cada quien: un agente de área, su memoria, el cerebro y la biblioteca; coordinador y auditor, todo."""
    if agente is None or cfg.agente(agente)["rol"] in ("coordinador", "auditor"):
        return None
    return {agente, "cerebro", "biblioteca"}


def _corta(cfg, ruta):
    return os.path.relpath(ruta, cfg.raiz) if ruta.startswith(cfg.raiz + os.sep) else ruta


def pista(cfg, mensaje, yo):
    """Líneas `[cerebro] …` para el hook UserPromptSubmit (lista vacía si no corresponde). Al coordinador, con la isla,
    primero el renglón `[equipo]`: lo que terminaron o esperan los otros agentes desde su último turno."""
    mensaje = (mensaje or "").strip()
    equipo = []
    if yo and yo == cfg.coordinador and not mensaje.startswith("/"):
        try:
            from . import capacidades, maquina
            if capacidades.hay_isla(cfg):
                equipo = maquina.renglon_equipo(cfg, yo)
        except Exception:      # noqa: BLE001 — el renglón nunca frena el pedido
            equipo = []
    return equipo + _pista_cerebro(cfg, mensaje, yo)


def _pista_cerebro(cfg, mensaje, yo):
    tope = cfg.cerebro.get("pista_max", 4)
    if tope <= 0 or len(mensaje) < 15 or mensaje.startswith("/"):
        return []
    res = buscar(cfg, mensaje[:500], fuentes_de(cfg, yo), n=tope, actualizar=False, timeout_sem=2)
    lineas = []
    for ruta, fuente, titulo, pedazo, sup in res:
        try:
            fecha = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(ruta)))
        except OSError:
            continue
        m = "SUPERADA" if sup else marca(cfg, ruta)
        lineas.append(f"[cerebro] {fecha} · {_corta(cfg, ruta)}{' [' + m + ']' if m else ''} · {pedazo[:160]}")
    if lineas and yo:
        registrar_pista(cfg, yo, mensaje, [_corta(cfg, r[0]) for r in res])
    return lineas


def registrar_pista(cfg, agente, mensaje, rutas):
    """Fase 3 (DISENO 4.3, "Lo que consultó"): qué punteros le dio el buscador a cada agente, con la hora y el mensaje
    que los disparó. Va al registro (no a la memoria del agente). Nunca falla."""
    try:
        ruta = cfg.r("registro", "pistas.jsonl")
        linea = json.dumps({"t": time.time(), "agente": agente, "mensaje": " ".join(mensaje.split())[:200], "punteros": rutas[:8]},
                           ensure_ascii=False)
        fd = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def main(argv):
    cfg = config.cargar()
    yo = os.environ.get("ECO_AGENTE")
    yo = yo if yo in cfg.nombres() else None
    if argv[:1] == ["--pista"]:
        try:
            datos = json.loads(sys.stdin.read() or "{}")
            if yo:   # pedido 7, en la Mac: ¿este turno es un pedido del dueño? (marca o borra registro/turno/<agente>.json)
                from . import origen
                origen.desde_prompt(cfg, yo, datos.get("prompt", ""))
            try:  # 1.2.1: "aprobar P-n" / "rechazar P-n" del dueño en el chat del agente (lo engancha la capa de plataforma)
                orden = aprobacion_chat(cfg, yo, datos.get("prompt", "")) if aprobacion_chat else []
                if orden:
                    print("\n".join(orden))
                    return 0
            except Exception as ex:
                anotar(cfg.r("registro", "permisos-errores.log"), f"{yo}: aprobación por chat: {type(ex).__name__}: {ex}")
            lineas = pista(cfg, datos.get("prompt", ""), yo)
            if lineas:
                print("Punteros del cerebro para este mensaje (abre la nota antes de afirmar):\n" + "\n".join(lineas))
        except Exception:
            pass
        return 0
    if argv[:1] == ["--indexar"]:
        tanda = EMBEBER_POR_CORRIDA
        if argv[1:2] == ["--tanda"] and len(argv) == 3 and argv[2].isdigit() and 0 < int(argv[2]) <= 100000:
            tanda = int(argv[2])
        elif len(argv) != 1:
            print("uso: eco buscar --indexar [--tanda N]", file=sys.stderr)
            return 2
        r = indexar_tanda(cfg, tanda)
        print(f"índice al día: {r['reindexados']} reindexados, {r['quitados']} quitados. Vectores: {r['vectores']} calculados, "
              f"{r['pendientes']} pendientes." + (f" Vectores salteados: {r['saltado']}." if r.get("saltado") else ""))
        return 0
    if argv[:1] == ["--medir"]:
        if len(argv) not in (2, 3) or (len(argv) == 3 and argv[2] != "--json"):
            print("uso: eco buscar --medir <banco.json> [--json]", file=sys.stderr)
            return 2
        try:
            with open(argv[1]) as f:
                r = medir(cfg, json.load(f))
        except (OSError, ValueError) as ex:
            print(f"eco buscar --medir: {ex}", file=sys.stderr)
            return 2
        if argv[2:] == ["--json"]:
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 0
        print(f"Banco de {r['preguntas']} preguntas (acierto en el primer lugar, en los primeros {r['n']} y MRR):")
        en_n = f"en_{r['n']}"
        for m, v in r["modos"].items():
            faltan = len(r["fallas"][m])
            print(f"  {m:12} {v['primero']:.0%}  {v[en_n]:.0%}  {v['mrr']:.2f}" + (f"   sin encontrar: {faltan}" if faltan else ""))
        if r.get("aviso"):
            print("Aviso: " + r["aviso"])
        return 0
    fuentes = fuentes_de(cfg, yo)
    if "--agente" in argv:
        i = argv.index("--agente")
        pedido = argv[i + 1]
        cfg.agente(pedido)
        if fuentes is not None and pedido != yo:
            print("solo puedes buscar en tu memoria, en el cerebro y en la biblioteca", file=sys.stderr)
            return 3
        fuentes = {pedido, "cerebro", "biblioteca"}
        del argv[i:i + 2]
    if not argv:
        print('uso: eco buscar "texto" [--agente <agente>] | eco buscar --pista (hook, lee el mensaje por stdin)\n'
              '     eco buscar --indexar [--tanda N] | eco buscar --medir <banco.json> [--json]', file=sys.stderr)
        return 2
    try:
        res = buscar(cfg, " ".join(argv), fuentes)
    except sqlite3.Error as ex:
        print(f"No se pudo buscar: el índice de búsqueda no responde ({type(ex).__name__}). No significa que no haya nada. "
              f"Para rehacerlo: borra {_base(cfg)} y vuelve a buscar.")
        return 1
    if not res:
        print("Sin resultados para esas palabras.")
        return 0
    for ruta, fuente, titulo, pedazo, sup in res:
        m = "SUPERADA" if sup else marca(cfg, ruta)
        print(f"{ruta}{' [' + m + ']' if m else ''}\n  ({fuente}{' · ' + titulo if titulo else ''}) › {pedazo}\n")
    return 0
