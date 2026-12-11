#!/usr/bin/python3
"""Prueba de punta a punta del kit en una carpeta temporal, con claude-falso (sin tokens) y un doble de Telegram.

Instala, prueba, cambia la configuración, actualiza (bien, con firma mala y con un paquete que rompe), desinstala y
compara el antes y el después. Usa una tarea de arranque con nombre de prueba (com.ecoprueba.eco.latido) y un servidor
de tmux propio; los retira al terminar. No toca ninguna sesión ni tarea existente.

Uso: prueba_punta_a_punta.py [--rapida]   (--rapida saltea las comprobaciones que esperan al latido real)
Fase 4: corre con la implementación de sesiones que diga ECO_SESIONES (anfitrion o la de respaldo) y con el PATH de ECO_PATH
(para probar sin el binario de la implementación vieja en el PATH). Las sesiones se miran por comun/sesiones.py.
"""
import json, os, pty, pwd, select, shutil, subprocess, sys, tarfile, tempfile, time

# Las versiones de los paquetes de prueba salen de VERSION (1.1.0: antes estaban fijas en 1.0.x y dejaban de ser "nuevas").
BASE = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "VERSION")).read().strip()
_M, _m, _p = (int(x) for x in BASE.split("."))
V1, V2, V3 = (f"{_M}.{_m}.{_p + i}" for i in (1, 2, 3))

K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
sys.path.insert(0, os.path.join(K, "pruebas", "dobles"))
from telegram import Doble

RAPIDA = "--rapida" in sys.argv
CASA = pwd.getpwuid(os.getuid()).pw_dir
AGENTES_LAUNCHD = os.path.join(CASA, "Library", "LaunchAgents")
resultados = []


def paso(nombre, ok, detalle=""):
    resultados.append((nombre, ok, detalle))
    print(f"{'BIEN ' if ok else 'FALLA'} {nombre}" + (f" — {detalle}" if detalle else ""), flush=True)


RUTA = os.environ.get("ECO_PATH") or "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
PASAR = {k: os.environ[k] for k in ("ECO_SESIONES", "ECO_ANFITRION_BIN", "ECO_PATH") if os.environ.get(k)}


def sesiones_de(cfg_d, raiz):
    """(nombres, pids) de las sesiones del equipo, por la interfaz de sesiones (la misma implementación que usa el kit)."""
    from eco_kit.comun import config, sesiones
    cfg = config.Cfg(cfg_d, raiz)
    nombres = [s for s in sesiones.lista(cfg) if s.startswith("eco-")]
    return nombres, [sesiones.pid(cfg, s) for s in nombres]


def eco(paquete, *args, raiz=None, entrada=None, espera=900):
    env = {"PATH": RUTA, "HOME": CASA, "ECO_SIN_NOTIFICACIONES": "1", **PASAR}
    if raiz:
        env["ECO_RAIZ"] = raiz
    r = subprocess.run([os.path.join(paquete, "eco"), *args], capture_output=True, text=True, env=env, timeout=espera)
    return r.returncode, r.stdout + r.stderr


def en_terminal(orden, respuestas, env, espera=60):
    """Corre una orden con una terminal de verdad (pty) y le teclea las respuestas: así se prueba lo que exige al dueño."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(orden[0], orden, env)
    salida, pendientes, limite = b"", list(respuestas), time.time() + espera
    while time.time() < limite:
        listo, _, _ = select.select([fd], [], [], 0.3)
        if listo:
            try:
                dato = os.read(fd, 4096)
            except OSError:
                break
            if not dato:
                break
            salida += dato
            if pendientes and salida.rstrip().endswith(b":"):
                os.write(fd, (pendientes.pop(0) + "\n").encode())
    _, estado = os.waitpid(pid, 0)
    return os.WEXITSTATUS(estado), salida.decode(errors="ignore")


def listado(carpeta):
    return sorted(os.listdir(carpeta))


def empaquetar(origen, version, destino_dir, clave, romper=None, firma_mala=False):
    """Arma un paquete firmado de prueba con otra versión."""
    tmp = tempfile.mkdtemp(prefix="ecoprueba-paq-")
    nombre = f"kit-ecosistema-{version}"
    copia = os.path.join(tmp, nombre)
    shutil.copytree(origen, copia, ignore=shutil.ignore_patterns("__pycache__", "referencia", "anterior-v0.1", ".DS_Store"))
    with open(os.path.join(copia, "VERSION"), "w") as f:
        f.write(version + "\n")
    with open(os.path.join(copia, "CAMBIOS.md"), "a") as f:
        f.write(f"\n## {version}\n- Versión de prueba.\n")
    with open(os.path.join(copia, "plantillas", "reglas", "eco-seguridad.md"), "a") as f:
        f.write(f"\n8. Regla agregada en la versión {version} (prueba).\n")
    if romper:
        romper(copia)
    tgz = os.path.join(destino_dir, nombre + ".tar.gz")
    with tarfile.open(tgz, "w:gz") as t:
        t.add(copia, arcname=nombre)
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", clave, "-n", "eco-kit", tgz], capture_output=True, check=True)
    if firma_mala:
        with open(tgz, "ab") as f:
            f.write(b"alterado despues de firmar")
    shutil.rmtree(tmp)
    return tgz


def main():
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="ecoprueba-e2e-"))
    raiz = os.path.join(tmp, "ecosistema-ecoprueba")
    doble = Doble()
    antes_launchd, antes_tmp = listado(AGENTES_LAUNCHD), None
    env_tty = {"PATH": RUTA, "HOME": CASA, "TERM": "xterm", "ECO_SIN_NOTIFICACIONES": "1", **PASAR}
    try:
        # paquete de prueba: copia del kit con la clave pública de prueba
        paquete = os.path.join(tmp, "paquete")
        shutil.copytree(K, paquete, ignore=shutil.ignore_patterns("__pycache__", "referencia", "anterior-v0.1", ".DS_Store"))
        clave = os.path.join(tmp, "clave-firma")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", clave, "-C", "prueba"], check=True)
        with open(os.path.join(paquete, "claves-publicas", "firmantes"), "w") as f:
            f.write("agentesnexo " + open(clave + ".pub").read())
        cfg_d = json.load(open(os.path.join(K, "config.ejemplo.json")))
        cfg_d["empresa"].update(nombre="Empresa de Prueba", slug="ecoprueba")
        cfg_d["raiz"] = raiz
        cfg_d["avisos"] = {"api_base": doble.url}
        cfg_d["pruebas"] = {"claude_bin": os.path.join(paquete, "pruebas", "claude-falso"), "sin_puente": True, "sin_notificaciones": True}
        ruta_cfg = os.path.join(tmp, "config.json")
        json.dump(cfg_d, open(ruta_cfg, "w"), indent=1)
        antes_tmp = listado(tmp)

        c, s = eco(paquete, "instalar", "medir")
        paso("medir (solo lectura)", c == 0 and "FALTA" not in s, s.strip().splitlines()[-1][:100] if c else "")
        c, s = eco(paquete, "instalar", "validar", "--config", ruta_cfg)
        paso("validar la configuración", c == 0, s.strip())
        c, s = eco(paquete, "instalar", "iniciar", "--config", ruta_cfg, "--autorizacion", "corta")
        paso("sin autorización suficiente no inicia", c == 2)
        c, s = eco(paquete, "instalar", "iniciar", "--config", ruta_cfg, "--autorizacion",
                   "Yo, Ana Pérez, dueña de Empresa de Prueba, autorizo instalar el kit en esta Mac el 15-nov-2026. Alcance: carpeta de prueba.")
        paso("iniciar (raíz, configuración y autorización)", c == 0 and os.path.exists(os.path.join(raiz, "AUTORIZACION.md")), s.strip()[:80])
        c, s = eco(paquete, "instalar", "plan", "--raiz", raiz)
        plan_md = open(os.path.join(raiz, "PLAN.md")).read()
        paso("plan escrito, con el aviso informativo de la suscripción", c == 0 and "Aviso informativo sobre la suscripción" in plan_md and "com.ecoprueba.eco.latido" in plan_md)
        c, s = eco(paquete, "instalar", "aplicar", "--raiz", raiz)
        paso("aplicar sin aprobación se niega", c == 3 and not os.path.exists(os.path.join(raiz, "kit")), s.strip()[:90])
        c, s = eco(paquete, "instalar", "aprobar", "--raiz", raiz)
        paso("aprobar sin terminal se niega (un agente no puede)", c == 3)
        c, s = en_terminal([os.path.join(paquete, "eco"), "instalar", "aprobar", "--raiz", raiz], ["Otra Empresa"], env_tty)
        paso("aprobar con el nombre mal escrito no aprueba", c == 1 and not os.path.exists(os.path.join(raiz, "plan.aprobado")))
        c, s = en_terminal([os.path.join(paquete, "eco"), "instalar", "aprobar", "--raiz", raiz], ["Empresa de Prueba"], env_tty)
        paso("aprobar en la terminal del dueño", c == 0 and os.path.exists(os.path.join(raiz, "plan.aprobado")), s.strip().splitlines()[-1][:80])

        # ensayo de falla: plan cambiado después de aprobado
        pl = json.load(open(os.path.join(raiz, "plan.json")))
        pl["acciones"].append({"id": 999, "paso": 1, "tipo": "carpeta", "ruta": "colada", "modo": 493})
        json.dump(pl, open(os.path.join(raiz, "plan.json"), "w"))
        c, s = eco(paquete, "instalar", "aplicar", "--raiz", raiz)
        paso("plan cambiado después de aprobado: se niega", c == 3 and "cambió después de aprobado" in s)
        eco(paquete, "instalar", "plan", "--raiz", raiz)
        en_terminal([os.path.join(paquete, "eco"), "instalar", "aprobar", "--raiz", raiz], ["Empresa de Prueba"], env_tty)

        c, s = eco(paquete, "instalar", "aplicar", "--raiz", raiz)
        paso("aplicar la base; se detiene a pedir credenciales", c == 0 and "SIGUE EL DUEÑO" in s and "Arranque aplicado" not in s and os.path.exists(os.path.join(raiz, "kit", "eco")),
             s.strip().splitlines()[0][:80])
        e = os.path.join(raiz, "kit", "eco")
        c, s = eco(raiz + "/kit", "credencial", "poner", "ventas", "modelo", raiz=raiz)
        paso("cargar una credencial sin terminal se niega", c == 3)
        ok = True
        for quien, clase in [("coordinador", "modelo"), ("ventas", "modelo"), ("auditor", "modelo"), ("coordinador", "bot"), ("ventas", "bot"), ("avisos", None)]:
            orden = [e, "credencial", "poner", quien] + ([clase] if clase else [])
            c, s = en_terminal(orden, [f"credencial-falsa-de-prueba-{quien}-{clase}-0123456789"], {**env_tty, "ECO_RAIZ": raiz})
            ok = ok and c == 0 and "credencial-falsa" not in s
        paso("el dueño carga las 6 credenciales en su terminal (no se muestran)", ok)
        c, s = eco(raiz + "/kit", "credencial", "revisar", raiz=raiz)
        paso("credenciales: presentes, 600, ninguna repetida", c == 0, s.strip().splitlines()[-1][:80] if c else "")
        c, s = eco(raiz + "/kit", "instalar", "aplicar", "--raiz", raiz)
        paso("aplicar el arranque: latido cargado y 3 sesiones abiertas", c == 0, s.strip().splitlines()[-1][:80])
        plist = os.path.join(AGENTES_LAUNCHD, "com.ecoprueba.eco.latido.plist")
        paso("la única tarea de arranque nueva es la del kit", sorted(set(listado(AGENTES_LAUNCHD)) - set(antes_launchd)) == ["com.ecoprueba.eco.latido.plist"])
        def arbol(pid):
            hijos = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
            return [pid] + [x for h in hijos for x in arbol(h)]
        nombres_ses, paneles = sesiones_de(cfg_d, raiz)
        pids = [x for p in paneles if p for x in arbol(str(p))]
        ordenes = subprocess.run(["ps", "-o", "command=", "-p", ",".join(pids)], capture_output=True, text=True).stdout
        donde = [l[:160] for l in ordenes.splitlines() if "credencial-falsa" in l]
        log_ses = open(os.path.join(raiz, "registro", "anfitrion.log")).read() if os.path.exists(os.path.join(raiz, "registro", "anfitrion.log")) else ""
        paso("la llave no aparece en la tarea de arranque, en las órdenes de los procesos ni en el registro de sesiones",
             "credencial-falsa" not in open(plist).read() and not donde and "credencial-falsa" not in log_ses and len(nombres_ses) >= 3 and len(pids) >= 3,
             str(donde[:2]) + f" sesiones={nombres_ses}")
        time.sleep(8)
        c, s = eco(raiz + "/kit", "probar", raiz=raiz)
        paso("prueba diaria: 0 fallas", c == 0, "" if c == 0 else s[-600:])
        solo = "9,10,16,18,6,14b" if RAPIDA else None
        args = ["probar", "--instalacion"] + (["--solo", "1,2,3,4,4b,7,8,11,14a,17,19," + solo] if solo else [])
        c, s = eco(raiz + "/kit", *args, raiz=raiz, espera=1500)
        paso("prueba de instalación" + (" (sin 12 ni 13)" if RAPIDA else " completa, con 12 y 13 esperando al latido real"), c == 0, "" if c == 0 else s[-900:])
        print(s)
        paso("el aviso de prueba llegó al dueño (doble de Telegram)", any("Prueba de avisos" in t for t in doble.enviados))

        # escala al dueño y orden por el bot de avisos, leída por el latido real
        c, s = eco(raiz + "/kit", "sesion", "estado", raiz=raiz)
        # núcleo 0.3: desde la 1.2.2 un script de su propia carpeta es libre; la acción del dueño es un script de afuera
        subprocess.run([e, "decir", "ventas", "EJECUTA: python3 /opt/informes/informe.py"], env={**env_tty, "ECO_RAIZ": raiz}, capture_output=True)
        t0 = time.time()
        # 1.2.2: al dueño le llega en palabras simples, sin el código; el código sale del registro de permisos
        while time.time() - t0 < 60 and not any("¿Lo autorizo?" in t for t in doble.enviados):
            time.sleep(2)
        pedido = None
        if any("¿Lo autorizo?" in t and "P-" not in t for t in doble.enviados):
            ped = json.load(open(os.path.join(raiz, "registro", "permisos.json")))["pedidos"]
            pedido = next((k for k, x in ped.items() if x["estado"] == "abierto" and x.get("escalado") and x["agente"] == "ventas"), None)
        paso("una acción reservada al dueño le llega por el bot de avisos", pedido is not None, pedido or "")
        if pedido and not RAPIDA:
            doble.llega(999, f"aprobar {pedido}")           # alguien que no es el dueño
            doble.llega(100000001, f"aprobar {pedido}")     # el dueño
            bit = os.path.join(raiz, "registro", "permisos.jsonl")
            t0 = time.time()
            while time.time() - t0 < 150 and '"por": "dueno"' not in open(bit).read():
                time.sleep(3)
            paso("el latido aplica 'aprobar' solo si viene del dueño", '"por": "dueno"' in open(bit).read() and "IGNORADO" in open(os.path.join(raiz, "registro", "avisos.log")).read())

        # cambio de configuración: alta de un agente
        d = json.load(open(os.path.join(raiz, "config.json")))
        d["agentes"].append({"nombre": "compras", "rol": "area", "funcion": "Atiende compras", "canal": "ninguno"})
        json.dump(d, open(os.path.join(raiz, "config.json"), "w"), indent=1)
        c, s = eco(raiz + "/kit", "instalar", "plan", "--raiz", raiz)
        pl = json.load(open(os.path.join(raiz, "plan.json")))
        tipos = sorted({(a["tipo"], a.get("ruta") or a.get("agente")) for a in pl["acciones"]})
        solo_dif = all("compras" in str(x[1]) or x[0] == "archivo" for x in tipos) and not any(a["tipo"] == "copiar-kit" for a in pl["acciones"])
        paso("alta de un agente: el plan trae solo la diferencia", c == 0 and solo_dif and len(pl["acciones"]) < 25, f"{len(pl['acciones'])} acciones")
        en_terminal([e, "instalar", "aprobar", "--raiz", raiz], ["Empresa de Prueba"], env_tty)
        c, s = eco(raiz + "/kit", "instalar", "aplicar", "--raiz", raiz)
        en_terminal([e, "credencial", "poner", "compras", "modelo"], ["credencial-falsa-de-prueba-compras-0123456789"], {**env_tty, "ECO_RAIZ": raiz})
        c, s = eco(raiz + "/kit", "instalar", "aplicar", "--raiz", raiz)
        c2, s2 = eco(raiz + "/kit", "sesion", "estado", raiz=raiz)
        paso("el agente nuevo queda con su sesión abierta", c == 0 and "compras" in s2 and c2 == 0, s2[-300:] if c2 else "")
        c, s = eco(raiz + "/kit", "instalar", "plan", "--raiz", raiz)
        paso("instalar otra vez no propone nada (idempotente)", json.load(open(os.path.join(raiz, "plan.json")))["acciones"] == [])
        c, s = eco(raiz + "/kit", "instalar", "deshacer", "--raiz", raiz)
        paso("deshacer el último paso", c == 0 and "deshecho el paso" in s, s.strip()[:90])
        eco(raiz + "/kit", "instalar", "plan", "--raiz", raiz)
        en_terminal([e, "instalar", "aprobar", "--raiz", raiz], ["Empresa de Prueba"], env_tty)
        c, s = eco(raiz + "/kit", "instalar", "aplicar", "--raiz", raiz)
        paso("rehacer lo deshecho con plan y aprobación", c == 0)

        # actualización: firma mala, paquete que rompe, paquete bueno. Fase 9: llegan como llegan en la app, dentro de sus
        # recursos (nucleo-paquete/), y los entrega `eco actualizar --desde-app`.
        entrada = os.path.join(tmp, "app-recursos", "nucleo-paquete")
        os.makedirs(entrada)
        empaquetar(paquete, V1, entrada, clave, firma_mala=True)
        c, s = eco(raiz + "/kit", "actualizar", "--desde-app", entrada, raiz=raiz)
        paso("paquete con la firma alterada: se descarta sin tocar nada", "descartada" in s and open(os.path.join(raiz, "kit", "VERSION")).read().strip() == BASE, s.strip()[-120:])

        def romper(copia):
            with open(os.path.join(copia, "eco_kit", "mac", "probar.py"), "a") as f:
                f.write("\nraise RuntimeError('versión rota a propósito')\n")
        empaquetar(paquete, V2, entrada, clave, romper=romper)
        c, s = eco(raiz + "/kit", "actualizar", "--desde-app", entrada, raiz=raiz)
        for _ in range(12):
            if "revertida" in s or "instalada" in s:
                break
            time.sleep(5)
            c, s = eco(raiz + "/kit", "actualizar", raiz=raiz)
        c2, s2 = eco(raiz + "/kit", "probar", raiz=raiz)
        paso("paquete que rompe la prueba: vuelve solo a la versión anterior", "revertida" in s and open(os.path.join(raiz, "kit", "VERSION")).read().strip() == BASE and c2 == 0,
             (s.strip()[-160:] + (" | probar: " + (" / ".join(" ".join(l.split()) for l in s2.splitlines() if "FALLA" in l) or s2[-300:]) if c2 else "")))
        # ↑ con c2 != 0 se muestran las filas FALLA de `eco probar` (antes, la cola de la salida, donde la fila que falló no se veía)
        cliente = os.path.join(raiz, "agentes", "ventas", "CLAUDE.md")
        with open(cliente, "a") as f:
            f.write("\nNota propia de la empresa: los viernes se cierra a las 15:00.\n")
        empaquetar(paquete, V3, entrada, clave)
        c, s = eco(raiz + "/kit", "actualizar", "--desde-app", entrada, raiz=raiz)
        for _ in range(12):
            if "instalada" in s or "revertida" in s:
                break
            time.sleep(5)
            c, s = eco(raiz + "/kit", "actualizar", raiz=raiz)
        regla = open(os.path.join(raiz, "claude", "rules", "eco-seguridad.md")).read()
        paso("paquete bueno y firmado: se aplica solo, con canario y prueba",
             "instalada" in s and open(os.path.join(raiz, "kit", "VERSION")).read().strip() == V3 and f"versión {V3}" in regla, s.strip()[-160:])
        shutil.rmtree(os.path.join(tmp, "app-recursos"))  # los recursos de la "app" de prueba no son parte de la instalación
        paso("la actualización no tocó la capa del cliente", "los viernes se cierra" in open(cliente).read())
        paso("el dueño recibió el aviso de cada actualización", any("revertida sola" in t for t in doble.enviados) and any(f"actualizado solo a la versión {V3}" in t for t in doble.enviados)
             and any("Se descartó" in t for t in doble.enviados))
        c, s = eco(raiz + "/kit", "probar", raiz=raiz)
        paso("prueba diaria después de actualizar: 0 fallas", c == 0, "" if c == 0 else s[-500:])

        # desinstalar
        c, s = eco(raiz + "/kit", "desinstalar", "--raiz", raiz)
        paso("desinstalar sin terminal se niega", c == 3)
        c, s = en_terminal([e, "desinstalar", "--raiz", raiz], ["Empresa de Prueba", "s"], env_tty)
        paso("desinstalar en la terminal del dueño", c == 0, s.strip().splitlines()[-1][:100])
        despues_tmp = listado(tmp)
        retirada = [x for x in despues_tmp if x.startswith("ecosistema-ecoprueba.retirado-")]
        paso("después de desinstalar: la tarea de arranque no está y el listado coincide", listado(AGENTES_LAUNCHD) == antes_launchd)
        paso("la única diferencia en la carpeta es la raíz retirada", sorted(set(despues_tmp) - set(antes_tmp) - {"clave-firma", "clave-firma.pub"}) == retirada and len(retirada) == 1)
        if retirada:
            r = os.path.join(tmp, retirada[0])
            paso("la raíz retirada conserva memorias y no conserva credenciales", os.path.isdir(os.path.join(r, "cerebro")) and not os.path.exists(os.path.join(r, "credenciales")))
        try:
            vivos = sesiones_de(cfg_d, raiz)[0]
        except Exception:
            vivos = []
        paso("no quedó ninguna sesión del kit", vivos == [], str(vivos))
        if os.environ.get("ECO_SESIONES") == "anfitrion":
            otro = subprocess.run(["/bin/sh", "-c", "command -v tmux"], capture_output=True, text=True, env={"PATH": RUTA})
            print("implementación de sesiones: anfitrion; tmux en el PATH de la prueba:", otro.stdout.strip() or "no está")
    finally:
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/com.ecoprueba.eco.latido"], capture_output=True)
        try:
            os.remove(os.path.join(AGENTES_LAUNCHD, "com.ecoprueba.eco.latido.plist"))
        except OSError:
            pass
        try:
            from eco_kit.comun import sesiones as _s, config as _c
            _s.apagar(_c.Cfg(cfg_d, raiz))
        except Exception:
            pass
        doble.cerrar()
        if "--conservar" not in sys.argv:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("carpeta conservada:", tmp)
    fallas = [r for r in resultados if not r[1]]
    print(f"\n{len(resultados) - len(fallas)} bien, {len(fallas)} fallas.")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
