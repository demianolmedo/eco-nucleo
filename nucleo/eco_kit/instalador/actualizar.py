"""Actualización automática (diseño, sección 8): el sistema baja o encuentra una versión firmada, la verifica, la prueba,
la aplica con un canario y vuelve sola a la versión anterior si algo falla. No depende de nadie conectado.

Es una máquina de estados guardada en registro/actualizacion.json: cada latido avanza un paso sin cortar el turno de nadie.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tarfile, time, urllib.request
from ..comun import config, avisar, handoff, memoria
from ..comun.salida import ErrorUso, anotar
from . import plan as planes

NOMBRE = re.compile(r"kit-ecosistema-(\d+\.\d+\.\d+)\.tar\.gz$")
TOPE_S = 6 * 3600


def _log(cfg, texto):
    anotar(cfg.r("registro", "actualizaciones.log"), texto)


def _leer(cfg):
    try:
        with open(cfg.r("registro", "actualizacion.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _guardar(cfg, e):
    with open(cfg.r("registro", "actualizacion.json") + ".tmp", "w") as f:
        json.dump(e, f, indent=1, ensure_ascii=False)
    os.replace(cfg.r("registro", "actualizacion.json") + ".tmp", cfg.r("registro", "actualizacion.json"))


def _v(texto):
    return tuple(int(x) for x in texto.split("."))


def instalada(cfg):
    return planes._leer_manifiesto(cfg).get("version") or config.version_kit(cfg.r("kit"))


def rechazadas(cfg):
    return set(_leer(cfg).get("rechazadas", []))


# ---------- encontrar y verificar ----------
def descargar(cfg):
    """Si hay canal de versiones configurado, baja la última a entrada/. Sin red no pasa nada."""
    fuente = cfg.act.get("fuente")
    if not fuente:
        return
    try:
        with urllib.request.urlopen(fuente.rstrip("/") + "/ultima.json", timeout=20) as r:
            u = json.loads(r.read().decode())
        if _v(u["version"]) <= _v(instalada(cfg)) or u["version"] in rechazadas(cfg):
            return
        for sufijo in ("", ".sig"):
            destino = cfg.r("entrada", u["archivo"] + sufijo)
            if not os.path.exists(destino):
                with urllib.request.urlopen(fuente.rstrip("/") + "/" + u["archivo"] + sufijo, timeout=120) as r, open(destino + ".parcial", "wb") as f:
                    shutil.copyfileobj(r, f)
                os.replace(destino + ".parcial", destino)
        with open(cfg.r("entrada", u["archivo"] + ".sha256"), "w") as f:
            f.write(u["sha256"])
    except Exception as ex:  # sin red o canal caído: el ecosistema sigue en su versión
        _log(cfg, f"canal de versiones sin respuesta ({type(ex).__name__}); se reintenta mañana")


# ---------- E5: catálogo de herramientas y skills de fábrica con su suma, dentro de la versión firmada ----------
SUMAS_CATALOGO = "SUMAS-CATALOGO.json"


def archivos_catalogo(kit):
    res = ["herramientas/catalogo.json"] if os.path.exists(os.path.join(kit, "herramientas", "catalogo.json")) else []
    base = os.path.join(kit, "plantillas", "skills")
    for d, dirs, archs in os.walk(base):
        dirs.sort()
        res += sorted(os.path.relpath(os.path.join(d, a), kit) for a in archs if not a.startswith(".") and not a.endswith(".pyc"))
    return res


def sumar_catalogo(kit):
    """Lo corre el armado de la versión (empaquetado/mac/armar.sh) antes de firmar el paquete del núcleo."""
    sumas = {r: hashlib.sha256(open(os.path.join(kit, r), "rb").read()).hexdigest() for r in archivos_catalogo(kit)}
    with open(os.path.join(kit, SUMAS_CATALOGO), "w") as f:
        json.dump({"archivos": sumas}, f, indent=1, sort_keys=True)
    return sumas


def verificar_catalogo(kit):
    """'' si está bien (o si esta copia no trae sumas: el repositorio, una copia de desarrollo); el motivo si no. Una suma que no
    coincide, un archivo de fábrica que falta o uno de más en skills/ es rechazo: el núcleo no arranca con ese catálogo."""
    ruta = os.path.join(kit, SUMAS_CATALOGO)
    if not os.path.exists(ruta):
        return ""
    try:
        esperadas = json.load(open(ruta))["archivos"]
    except (OSError, ValueError, KeyError):
        return "las sumas del catálogo no se pueden leer"
    reales = set(archivos_catalogo(kit))
    if reales != set(esperadas):
        return "el catálogo tiene archivos de más o de menos respecto de la versión firmada"
    for r, sha in esperadas.items():
        if hashlib.sha256(open(os.path.join(kit, r), "rb").read()).hexdigest() != sha:
            return f"{r} no coincide con la suma de la versión firmada"
    return ""


def desde_app(cfg, carpeta):
    """Fase 9: la app trae adentro el paquete firmado del núcleo (Contents/Resources/nucleo-paquete/ en Mac). Al arrancar lo
    deja en entrada/ si es más nuevo que el instalado y no fue rechazado; de ahí sigue el camino de siempre (verificar,
    probar, canario y vuelta atrás sola), a las horas quietas. No verifica aquí: la firma la mira `verificar` antes de nada.
    Devuelve la versión entregada o None."""
    mejor = None
    for ruta in glob.glob(os.path.join(carpeta, "kit-ecosistema-*.tar.gz")):
        m = NOMBRE.search(ruta)
        if m and _v(m.group(1)) > _v(instalada(cfg)) and m.group(1) not in rechazadas(cfg) and (not mejor or _v(m.group(1)) > _v(mejor[1])):
            mejor = (ruta, m.group(1))
    if not mejor:
        return None
    os.makedirs(cfg.r("entrada"), exist_ok=True)
    for sufijo in ("", ".sig", ".sha256"):
        origen, destino = mejor[0] + sufijo, cfg.r("entrada", os.path.basename(mejor[0]) + sufijo)
        if os.path.exists(origen) and not (os.path.exists(destino) and os.path.getsize(destino) == os.path.getsize(origen)):
            shutil.copy2(origen, destino + ".parcial")
            os.replace(destino + ".parcial", destino)
    _log(cfg, f"la app trajo la versión {mejor[1]} del núcleo: queda en entrada/ para verificarla y probarla")
    return mejor[1]


def localizar(cfg):
    """El paquete más nuevo de entrada/ con versión mayor que la instalada y no rechazada. (ruta, versión) o None."""
    candidatos = []
    for ruta in glob.glob(cfg.r("entrada", "kit-ecosistema-*.tar.gz")):
        m = NOMBRE.search(ruta)
        if m and _v(m.group(1)) > _v(instalada(cfg)) and m.group(1) not in rechazadas(cfg):
            candidatos.append((_v(m.group(1)), ruta, m.group(1)))
    return max(candidatos)[1:] if candidatos else None


def verificar(cfg, ruta):
    """sha256 (si vino) y firma de AgentesNexo. Devuelve '' si está bien, o el motivo del rechazo."""
    with open(ruta, "rb") as f:
        real = hashlib.sha256(f.read()).hexdigest()
    try:
        esperado = open(ruta + ".sha256").read().split()[0]
        if esperado != real:
            return "el sha256 no coincide"
    except (OSError, IndexError):
        pass
    firmantes = cfg.r("kit", "claves-publicas", "firmantes")
    if not os.path.exists(firmantes) or not open(firmantes).read().strip():
        return "el kit instalado no tiene clave pública de firma"
    if not os.path.exists(ruta + ".sig"):
        return "el paquete no trae firma"
    with open(ruta, "rb") as f:
        r = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", firmantes, "-I", "agentesnexo", "-n", "eco-kit", "-s", ruta + ".sig"],
                           stdin=f, capture_output=True, text=True)
    return "" if r.returncode == 0 else "la firma no es válida"


def extraer(cfg, ruta, version):
    destino = cfg.r("entrada", f"kit-{version}")
    shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino)
    with tarfile.open(ruta) as t:
        for m in t.getmembers():
            partes = m.name.split("/")
            if m.name.startswith("/") or ".." in partes or m.issym() or m.islnk():
                raise ErrorUso(f"el paquete trae una ruta no permitida: {m.name}")
        t.extractall(destino)
    dentro = [d for d in os.listdir(destino) if os.path.isdir(os.path.join(destino, d))]
    raiz = os.path.join(destino, dentro[0]) if len(dentro) == 1 and not os.path.exists(os.path.join(destino, "VERSION")) else destino
    if config.version_kit(raiz) != version:
        raise ErrorUso("la versión de adentro del paquete no es la de su nombre")
    return raiz


def probar_paquete(carpeta):
    """Corre las pruebas rápidas del propio paquete antes de tocar nada."""
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin", "HOME": os.path.expanduser("~"), "ECO_SIN_NOTIFICACIONES": "1"}
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", "pruebas/unitarias", "-p", "test_[cmp]*.py"],
                       cwd=carpeta, capture_output=True, text=True, timeout=600, env=env)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-300:]


def pide_aprobacion(cfg, plan, carpeta, version):
    """Motivo por el que esta versión no se aplica sola, o ''."""
    if cfg.act["modo"] != "automatico":
        return "la configuración pide aprobación para toda versión"
    if _v(version)[0] != _v(instalada(cfg))[0]:
        return "es una versión mayor"
    if os.path.exists(os.path.join(carpeta, "APROBACION-REQUERIDA")):
        return "esta versión amplía permisos o cambia algo que el dueño tiene que aprobar"
    fuera = [a for a in plan["acciones"] if not (a["tipo"] in ("copiar-kit", "carpeta") or (a["tipo"] == "archivo" and a["capa"] == "kit"))]
    if fuera:
        return "toca algo fuera de la capa del kit (" + ", ".join(sorted({a["tipo"] for a in fuera})) + ")"
    return ""


# ---------- aplicar y revertir ----------
def aplicar(cfg, plan, e):
    from .principal import Aplicador
    previa = instalada(cfg)
    memoria.commit(cfg, f"antes de actualizar a {e['version']}")
    resguardo = cfg.r("entrada", f"capa-kit-{previa}")
    shutil.rmtree(resguardo, ignore_errors=True)
    os.makedirs(resguardo)
    shutil.copy2(cfg.r("instalado.json"), os.path.join(resguardo, "instalado.json"))
    for a in plan["acciones"]:
        if a["tipo"] == "archivo" and os.path.exists(cfg.r(a["ruta"])):
            os.makedirs(os.path.dirname(os.path.join(resguardo, a["ruta"])), exist_ok=True)
            shutil.copy2(cfg.r(a["ruta"]), os.path.join(resguardo, a["ruta"]))
    e.update(previa=previa, resguardo=resguardo, archivos=[a["ruta"] for a in plan["acciones"] if a["tipo"] == "archivo"])
    planes.guardar(cfg, plan)
    with open(cfg.r("plan.aprobado"), "w") as f:
        json.dump({"huella": planes.huella(plan), "fecha": time.strftime("%Y-%m-%d %H:%M"),
                   "via": e.get("aprobada_por") or "actualización automática, autorizada al aprobar el plan de instalación"}, f, indent=1)
    Aplicador(cfg, plan).correr(hasta_paso=8, eco=lambda t: _log(cfg, t.strip()))
    _log(cfg, f"capa del kit reemplazada: {previa} -> {e['version']}")


def revertir(cfg, e, motivo):
    from ..mac import sesion
    previa, resguardo = e["previa"], e["resguardo"]
    anterior = cfg.r(f"kit.anterior-{previa}")
    if os.path.isdir(anterior):
        fallida = cfg.r("entrada", f"kit-fallida-{e['version']}")
        shutil.rmtree(fallida, ignore_errors=True)
        os.rename(cfg.r("kit"), fallida)
        os.rename(anterior, cfg.r("kit"))
    for rel in e.get("archivos", []):
        origen = os.path.join(resguardo, rel)
        if os.path.exists(origen):
            shutil.copy2(origen, cfg.r(rel))
        elif os.path.exists(cfg.r(rel)):
            os.remove(cfg.r(rel))
    shutil.copy2(os.path.join(resguardo, "instalado.json"), cfg.r("instalado.json"))
    for n in e.get("reiniciados", []):
        sesion.cerrar(cfg, n)
        sesion.abrir(cfg, n)
    ok, fallas = probar_instalado(cfg)
    e2 = {"rechazadas": sorted(set(e.get("rechazadas", [])) | {e["version"]}), "fase": None,
          "ultima": {"version": e["version"], "resultado": "revertida", "motivo": motivo, "fecha": time.strftime("%Y-%m-%d %H:%M")}}
    _guardar(cfg, e2)
    _log(cfg, f"REVERTIDA {e['version']} -> {previa}: {motivo}. Prueba después de revertir: {'bien' if ok else fallas}")
    avisar.enviar(cfg, f"Actualización {e['version']} revertida sola: {motivo}. El ecosistema sigue en la versión {previa}."
                       + ("" if ok else f" Atención: después de volver atrás la prueba todavía marca fallas: {fallas[:300]}"))


def probar_instalado(cfg):
    """Corre la prueba diaria con el código que quedó instalado. Devuelve (bien, texto de las fallas)."""
    r = subprocess.run([cfg.r("kit", "eco"), "probar", "--json"], capture_output=True, text=True, timeout=600,
                       env={**os.environ, "ECO_RAIZ": cfg.raiz, "ECO_AGENTE": "", "ECO_SIN_NOTIFICACIONES": "1"})
    try:
        d = json.loads(r.stdout)
        fallas = [f"{f[0]} {f[1]}: {f[3]}" for f in d["filas"] if f[2] == "FALLA"]
        return not fallas, "; ".join(fallas)
    except (ValueError, KeyError):
        return False, "la prueba no pudo correr: " + (r.stderr or r.stdout).strip()[-200:]


def _reiniciar(cfg, n):
    """Reinicia la sesión de un agente si está libre y con su handoff válido. Devuelve True si lo hizo."""
    from ..mac import sesion, candado
    if sesion.estado(cfg, n) not in ("libre", "caida"):
        return False
    if handoff.revisar_uno(cfg, n):
        return False
    try:
        with candado.de(cfg, n, espera_s=5):
            sesion.cerrar(cfg, n)
            ok, det = sesion.abrir(cfg, n)
    except TimeoutError:
        return False
    if not ok:
        raise ErrorUso(f"el agente {n} no volvió a abrir después del reinicio ({det})")
    return True


def canario(cfg):
    return next((a["nombre"] for a in cfg.agentes if a["rol"] == "auditor"), None) or cfg.act.get("canario") or cfg.nombres()[-1]


# ---------- la máquina de estados ----------
def automatica(cfg):
    """La llama el latido una vez por día: busca una versión nueva y empieza."""
    e = _leer(cfg)
    if e.get("fase"):
        return avanzar(cfg)
    descargar(cfg)
    encontrado = localizar(cfg)
    if not encontrado:
        return "sin versiones nuevas"
    ruta, version = encontrado
    motivo = verificar(cfg, ruta)
    if motivo:
        return _descartar(cfg, e, ruta, version, f"no pasó la verificación: {motivo}")
    try:
        carpeta = extraer(cfg, ruta, version)
    except (ErrorUso, tarfile.TarError, OSError) as ex:
        return _descartar(cfg, e, ruta, version, f"no se pudo abrir: {ex}")
    ok, det = probar_paquete(carpeta)
    if not ok:
        return _descartar(cfg, e, ruta, version, f"sus propias pruebas fallan: {det[-150:]}")
    plan = planes.calcular(cfg, carpeta)
    e.update(fase="lista", version=version, carpeta=carpeta, desde=time.time(), reiniciados=[], rechazadas=sorted(rechazadas(cfg)))
    por_que = pide_aprobacion(cfg, plan, carpeta, version)
    if por_que:
        e["fase"] = "espera-aprobacion"
        _guardar(cfg, e)
        cambios = ""
        try:
            cambios = open(os.path.join(carpeta, "CAMBIOS.md")).read()[:500]
        except OSError:
            pass
        avisar.enviar(cfg, f"Hay una versión nueva del kit: {version} (instalada: {instalada(cfg)}). No se aplica sola porque {por_que}.\n"
                           f"{cambios}\nResponde aquí: aprobar V-{version}   o   rechazar V-{version}\nMientras tanto todo sigue funcionando en la versión actual.")
        _log(cfg, f"{version}: espera la aprobación del dueño ({por_que})")
        return "espera aprobación"
    _guardar(cfg, e)
    return avanzar(cfg)


def _descartar(cfg, e, ruta, version, motivo):
    e = {**e, "fase": None, "rechazadas": sorted(rechazadas(cfg) | {version}),
         "ultima": {"version": version, "resultado": "descartada", "motivo": motivo, "fecha": time.strftime("%Y-%m-%d %H:%M")}}
    _guardar(cfg, e)
    _log(cfg, f"DESCARTADA {version}: {motivo}")
    avisar.enviar(cfg, f"Se descartó el paquete de la versión {version} del kit: {motivo}. No se tocó nada.")
    return "descartada"


def ordenes_del_dueno(cfg, ordenes):
    """Órdenes `aprobar V-x` y `rechazar V-x` que llegaron por el bot de avisos."""
    e = _leer(cfg)
    for orden, ident in ordenes:
        if e.get("fase") != "espera-aprobacion" or ident != f"V-{e.get('version')}":
            avisar.enviar(cfg, f"No hay una versión {ident} esperando aprobación.")
            continue
        if orden == "aprobar":
            e.update(fase="lista", aprobada_por="el dueño, por el bot de avisos")
            _guardar(cfg, e)
            _log(cfg, f"{e['version']}: aprobada por el dueño")
            avanzar(cfg)
        else:
            _descartar(cfg, e, None, e["version"], "rechazada por el dueño")


def avanzar(cfg):
    """Un paso de la actualización en curso. La llama el latido en cada vuelta."""
    e = _leer(cfg)
    fase = e.get("fase")
    if not fase or fase == "espera-aprobacion":
        return fase or "nada en curso"
    try:
        if fase == "lista":
            aplicar(cfg, planes.calcular(cfg, e["carpeta"]), e)
            e["fase"] = "canario"
            _guardar(cfg, e)
        if e["fase"] == "canario":
            c = canario(cfg)
            if not _reiniciar(cfg, c):
                return _espera(cfg, e, f"el canario {c} está ocupado o sin handoff válido")
            e["reiniciados"].append(c)
            _guardar(cfg, e)
            ok, fallas = probar_instalado(cfg)
            if not ok:
                revertir(cfg, e, f"la prueba falló con el canario {c}: {fallas[:300]}")
                return "revertida"
            e["fase"] = "resto"
            _guardar(cfg, e)
        if e["fase"] == "resto":
            pendientes = [n for n in cfg.nombres() if n not in e["reiniciados"]]
            for n in pendientes:
                if _reiniciar(cfg, n):
                    e["reiniciados"].append(n)
                    _guardar(cfg, e)
            if [n for n in cfg.nombres() if n not in e["reiniciados"]]:
                return _espera(cfg, e, "quedan agentes ocupados")
            ok, fallas = probar_instalado(cfg)
            if not ok:
                revertir(cfg, e, f"la prueba final falló: {fallas[:300]}")
                return "revertida"
            _guardar(cfg, {"rechazadas": e.get("rechazadas", []), "fase": None,
                           "ultima": {"version": e["version"], "resultado": "instalada", "fecha": time.strftime("%Y-%m-%d %H:%M")}})
            _log(cfg, f"INSTALADA {e['version']} (antes {e['previa']})")
            cambios = ""
            try:
                cambios = open(cfg.r("kit", "CAMBIOS.md")).read().split("\n## ")[1][:300]
            except (OSError, IndexError):
                pass
            avisar.enviar(cfg, f"Kit actualizado solo a la versión {e['version']} (antes {e['previa']}).\n{cambios}\nPrueba: 0 fallas.")
            return "instalada"
    except Exception as ex:
        if e.get("previa"):
            revertir(cfg, e, f"{type(ex).__name__}: {ex}")
            return "revertida"
        return _descartar(cfg, e, None, e.get("version", "?"), f"{type(ex).__name__}: {ex}")
    return e["fase"]


def _espera(cfg, e, por_que):
    if time.time() - e["desde"] > TOPE_S and not e.get("avisada_parcial"):
        e["avisada_parcial"] = True
        _guardar(cfg, e)
        avisar.enviar(cfg, f"La actualización a {e['version']} quedó parcial: {por_que}. Se completa cuando los agentes queden libres.")
    return f"en espera: {por_que}"


def main(argv):
    if argv[:1] == ["--sumar-catalogo"]:  # fase 9 (E5): lo usa el armado, antes de firmar; no necesita una raíz
        print(f"sumas del catálogo: {len(sumar_catalogo(argv[1]))} archivos")
        return 0
    cfg = config.cargar()
    if "--desde-app" in argv:  # fase 9: lo llama la app al arrancar, con la carpeta de recursos que trae su versión
        v = desde_app(cfg, argv[argv.index("--desde-app") + 1])
        print("la app trajo:", v or "nada nuevo")
    if "--paquete" in argv:
        origen = argv[argv.index("--paquete") + 1]
        for sufijo in ("", ".sig", ".sha256"):
            if os.path.exists(origen + sufijo):
                shutil.copy2(origen + sufijo, cfg.r("entrada", os.path.basename(origen) + sufijo))
    r = automatica(cfg) if not _leer(cfg).get("fase") else avanzar(cfg)
    print("actualización:", r)
    ult = _leer(cfg).get("ultima")
    if ult:
        print("última:", json.dumps(ult, ensure_ascii=False))
    return 0
