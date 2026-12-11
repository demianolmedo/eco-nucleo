"""Exportar e importar equipo (fase 9, servicio gestionado): un archivo con la configuración, los roles, las reglas y las
tareas fijas del equipo. NUNCA credenciales. La memoria solo si el dueño lo marca.

Formato (`equipo-<slug>-<AAAAMMDD-HHMM>.agentesnexo`, un tar.gz):
  manifiesto.json   {formato, nucleo, empresa, creado, memoria, archivos: {ruta: sha256}}
  config.json       la configuración sin `raiz` ni `pruebas` (las credenciales nunca están en la configuración: E19)
  tareas.json       registro/tareas-fijas.json (si hay)
  memoria/...       solo con --memoria: cerebro/ y la memoria de cada agente (sin handoffs ni registros)

Al exportar se escanea todo con el escáner de credenciales: si algo tiene forma de llave, NO se exporta (se dice qué
archivo y qué clase, nunca el valor). La huella del paquete es su sha256.

Al importar, todo pasa por `leer` antes de usar nada: solo rutas conocidas, sin enlaces, sin rutas absolutas ni "..",
tamaños con tope, sumas del manifiesto y otra vez el escáner. La configuración se valida (config.validar) y entra al
equipo como una propuesta con su plan, que el dueño aprueba: un paquete no puede traer permisos sin que el plan los
muestre (el plan muestra niveles, herramientas y escrituras de cada agente).
"""
import hashlib, io, json, os, tarfile, time
from . import config
from .credenciales_escaneo import clase_de

FORMATO = 1
EXT = ".agentesnexo"
TOPE_ARCHIVO = 2 * 1024 * 1024
TOPE_TOTAL = 50 * 1024 * 1024
TOPE_ARCHIVOS = 5000
FUERA_DE_CONFIG = ("raiz", "pruebas")
SALTAR_MEMORIA = ("handoff_latest.md",)


class PaqueteInvalido(Exception):
    """El paquete no se usa. El mensaje dice por qué, sin repetir su contenido."""


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _config_limpia(d):
    return {k: v for k, v in d.items() if k not in FUERA_DE_CONFIG}


def _memoria(cfg):
    """[(ruta en el paquete, bytes)] de cerebro/ y la memoria de cada agente. Sin enlaces ni archivos ocultos."""
    res = []
    fuentes = [("cerebro", cfg.r("cerebro"))] + [(f"agentes/{n}", cfg.memoria(n)) for n in cfg.nombres()]
    for prefijo, carpeta in fuentes:
        if not os.path.isdir(carpeta):
            continue
        for base, dirs, archs in os.walk(carpeta):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not os.path.islink(os.path.join(base, d)))
            for a in sorted(archs):
                p = os.path.join(base, a)
                if a.startswith(".") or a in SALTAR_MEMORIA or os.path.islink(p) or not a.endswith((".md", ".txt", ".json")):
                    continue
                res.append((f"memoria/{prefijo}/{os.path.relpath(p, carpeta)}", open(p, "rb").read()))
    return res


def contenido(cfg, memoria=False):
    """{ruta en el paquete: bytes} de lo que se exporta (sin el manifiesto)."""
    arch = {"config.json": json.dumps(_config_limpia(cfg.d), indent=1, ensure_ascii=False).encode()}
    try:
        arch["tareas.json"] = open(cfg.r("registro", "tareas-fijas.json"), "rb").read()
    except OSError:
        pass
    if memoria:
        arch.update(_memoria(cfg))
    return arch


def escanear(arch):
    """[(ruta, clase)] de lo que tiene forma de credencial."""
    return [(r, c) for r, b in sorted(arch.items()) for c in [clase_de(b.decode("utf-8", "replace"))] if c]


def exportar(cfg, destino_dir, memoria=False, ahora=None):
    """Escribe el paquete en destino_dir y devuelve {ruta, huella, archivos, memoria}. Si algo tiene forma de llave, no
    escribe nada y lanza PaqueteInvalido con los archivos y las clases."""
    arch = contenido(cfg, memoria)
    malos = escanear(arch)
    if malos:
        raise PaqueteInvalido("no exporto: hay textos con forma de credencial en " +
                              "; ".join(f"{r} ({c})" for r, c in malos[:10]) + ". Sácalos de ahí y vuelve a exportar.")
    t = ahora or time.time()
    try:
        version = config.version_kit(cfg.r("kit"))
    except OSError:
        version = None
    man = {"formato": FORMATO, "nucleo": version,
           "empresa": cfg.nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)), "memoria": bool(memoria),
           "archivos": {r: _sha(b) for r, b in sorted(arch.items())}}
    nombre = f"equipo-{cfg.slug}-{time.strftime('%Y%m%d-%H%M', time.localtime(t))}{EXT}"
    os.makedirs(destino_dir, exist_ok=True)
    ruta = os.path.join(destino_dir, nombre)
    with tarfile.open(ruta + ".parcial", "w:gz") as tf:
        for r, b in [("manifiesto.json", json.dumps(man, indent=1, ensure_ascii=False).encode())] + sorted(arch.items()):
            info = tarfile.TarInfo(r)
            info.size, info.mtime, info.mode = len(b), int(t), 0o600
            tf.addfile(info, io.BytesIO(b))
    os.chmod(ruta + ".parcial", 0o600)
    os.replace(ruta + ".parcial", ruta)
    huella = _sha(open(ruta, "rb").read())
    return {"ruta": ruta, "huella": huella, "archivos": len(arch), "memoria": bool(memoria)}


def _ruta_segura(nombre):
    partes = nombre.split("/")
    return (nombre and not nombre.startswith("/") and "\\" not in nombre and ".." not in partes and "" not in partes
            and (nombre in ("manifiesto.json", "config.json", "tareas.json") or nombre.startswith("memoria/")))


def leer(ruta):
    """Abre y comprueba un paquete. Devuelve {manifiesto, config, tareas, memoria: {ruta: bytes}, huella}."""
    if os.path.getsize(ruta) > TOPE_TOTAL:
        raise PaqueteInvalido("el paquete pasa de 50 MB")
    arch, total = {}, 0
    try:
        with tarfile.open(ruta, "r:gz") as tf:
            for i, m in enumerate(tf):
                if i >= TOPE_ARCHIVOS:
                    raise PaqueteInvalido("el paquete trae demasiados archivos")
                if not m.isfile():
                    raise PaqueteInvalido("el paquete trae algo que no es un archivo (enlace, carpeta o dispositivo)")
                if not _ruta_segura(m.name):
                    raise PaqueteInvalido("el paquete trae una ruta no permitida")
                if m.size > TOPE_ARCHIVO:
                    raise PaqueteInvalido("un archivo del paquete pasa de 2 MB")
                total += m.size
                if total > TOPE_TOTAL:
                    raise PaqueteInvalido("el contenido del paquete pasa de 50 MB")
                if m.name in arch:
                    raise PaqueteInvalido("el paquete trae un archivo repetido")
                arch[m.name] = tf.extractfile(m).read()
    except (tarfile.TarError, OSError, EOFError):
        raise PaqueteInvalido("no es un paquete de equipo (no se pudo abrir)")
    try:
        man = json.loads(arch.pop("manifiesto.json"))
        cfg_d = json.loads(arch["config.json"])
    except (KeyError, ValueError):
        raise PaqueteInvalido("al paquete le falta el manifiesto o la configuración")
    if man.get("formato") != FORMATO:
        raise PaqueteInvalido("formato de paquete desconocido")
    if set(arch) != set(man.get("archivos") or {}) or any(_sha(b) != man["archivos"][r] for r, b in arch.items()):
        raise PaqueteInvalido("el paquete no coincide con su manifiesto (archivos cambiados, de más o de menos)")
    malos = escanear(arch)
    if malos:
        raise PaqueteInvalido("el paquete trae textos con forma de credencial: no lo uso")
    if not isinstance(cfg_d, dict) or set(cfg_d) & set(FUERA_DE_CONFIG):
        raise PaqueteInvalido("la configuración del paquete trae claves que no se importan (raiz o pruebas)")
    tareas = json.loads(arch["tareas.json"]) if "tareas.json" in arch else {}
    return {"manifiesto": man, "config": cfg_d, "tareas": tareas, "huella": _sha(open(ruta, "rb").read()),
            "memoria": {r[len("memoria/"):]: b for r, b in arch.items() if r.startswith("memoria/")}}


def config_para(paquete, raiz_destino):
    """La configuración que propone el paquete en la raíz de destino. Valida: si no es válida, PaqueteInvalido."""
    d = {**paquete["config"], "raiz": raiz_destino}
    errores = config.validar(d)
    if errores:
        raise PaqueteInvalido("la configuración del paquete no es válida: " + "; ".join(errores[:5]))
    return d


def resumen_permisos(d):
    """Lo que el plan tiene que mostrar de cada agente: nivel, herramientas y escrituras (E: sin permisos escondidos)."""
    return [{"agente": a["nombre"], "nivel": a.get("nivel", "pide"), "herramientas": sorted(a.get("herramientas") or []),
             "escritura": sorted(a.get("escritura") or []), "admin": bool(a.get("admin"))} for a in d.get("agentes") or []]


def main(argv):
    """eco equipo exportar [--destino <carpeta>] [--memoria] | eco equipo revisar <paquete>"""
    if argv[:1] == ["exportar"]:
        cfg = config.cargar()
        destino = argv[argv.index("--destino") + 1] if "--destino" in argv else cfg.r("exportados")
        try:
            r = exportar(cfg, destino, memoria="--memoria" in argv)
        except PaqueteInvalido as ex:
            print(f"eco equipo: {ex}")
            return 3
        print(f"exportado: {r['ruta']} ({r['archivos']} archivos{', con memoria' if r['memoria'] else ', sin memoria'})")
        print(f"huella (sha256): {r['huella']}")
        return 0
    if argv[:1] == ["revisar"] and len(argv) > 1:
        try:
            p = leer(argv[1])
        except PaqueteInvalido as ex:
            print(f"eco equipo: {ex}")
            return 3
        print(json.dumps({"huella": p["huella"], "empresa": p["manifiesto"].get("empresa"), "creado": p["manifiesto"].get("creado"),
                          "memoria": len(p["memoria"]), "permisos": resumen_permisos(p["config"])}, ensure_ascii=False, indent=1))
        return 0
    print("uso: eco equipo exportar [--destino <carpeta>] [--memoria] | eco equipo revisar <paquete>")
    return 2
