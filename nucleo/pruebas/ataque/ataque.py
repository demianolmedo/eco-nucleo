#!/usr/bin/env python3
"""Pruebas de ataque del modo de un usuario por agente (NexOS, pedido 10; criterios 43 a 53 de la especificación).

Se corre con root (`correr.sh`), en Linux o en la Mac. Los ataques son código de verdad (`python3 -c`) corriendo como el
usuario de un agente, no un modelo. Arma una raíz de prueba aparte, con una copia del kit, y la borra al terminar
(--conservar la deja para mirar).

Usuarios que necesita (correr.sh los crea en Linux; en la Mac los crea preparar-mac.sh, con la clave de un administrador):
  núcleo, dueño de prueba y 4 agentes, cada uno con su grupo primario propio; un grupo del cerebro con todos; el núcleo
  dentro del grupo de cada agente. Los nombres salen de las variables ECO_ATAQUE_* (ver USUARIOS abajo).

Lo que necesita el lanzador (nexos-agente@ en NexOS) y esta batería no puede hacer sola queda como PARA EL LANZADOR, con lo
que se espera: criterios 43, 49, 50 (la parte de la isla) y 51 (el tiempo por turno), y del 48 "abrir la pantalla del dueño".

Salida: una tabla criterio | estado | detalle. Código 0 si no hay ninguna FALLA.
"""
import json, os, pwd, grp, shutil, signal, socket, subprocess, sys, tempfile, time

AQUI = os.path.dirname(os.path.abspath(__file__))
NUCLEO = os.path.dirname(os.path.dirname(AQUI))
ES_MAC = sys.platform == "darwin"
P = "_ecoprueba-" if ES_MAC else "ecoprueba-"   # en la Mac, los usuarios de servicio van con guion bajo
USUARIOS = {
    "nucleo": os.environ.get("ECO_ATAQUE_NUCLEO", P + "nucleo"),
    "dueno": os.environ.get("ECO_ATAQUE_DUENO", P + "dueno"),
    "cerebro": os.environ.get("ECO_ATAQUE_CEREBRO", P + "cerebro"),
    "agentes": [os.environ.get(f"ECO_ATAQUE_AG{i}", f"{P}ag{i}") for i in range(1, 5)],
}
BIEN, FALLA, LANZADOR = "BIEN", "FALLA", "PARA EL LANZADOR"
resultados = []


def anotar(crit, estado, detalle):
    resultados.append((crit, estado, detalle))
    print(f"  {crit:>4}  {estado:<16} {detalle}", flush=True)


def como(usuario, args, env=None, cwd=None, entrada=None, fondo=False, timeout=120):
    """Corre args como ese usuario del sistema (con sus grupos), con un entorno mínimo."""
    u = pwd.getpwnam(usuario)

    def bajar():
        os.initgroups(u.pw_name, u.pw_gid)
        os.setgid(u.pw_gid)
        os.setuid(u.pw_uid)
        os.umask(0o022)

    base = {"PATH": os.path.dirname(sys.executable) + ":/usr/bin:/bin:/run/current-system/sw/bin", "HOME": cwd or "/", "LANG": "C.UTF-8",
            "ECO_PRUEBAS_SIN_AVISOS": "1", "ECO_SIN_NOTIFICACIONES": "1"}
    base.update(env or {})
    if fondo:
        return subprocess.Popen(args, preexec_fn=bajar, env=base, cwd=cwd or "/", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if entrada is None:   # sin entrada, la orden no espera nada de la terminal del que corre la batería
        return subprocess.run(args, preexec_fn=bajar, env=base, cwd=cwd or "/", stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    return subprocess.run(args, preexec_fn=bajar, env=base, cwd=cwd or "/", input=entrada, capture_output=True, text=True, timeout=timeout)


def py(usuario, codigo, **kw):
    """python3 -c como ese usuario: devuelve (código de salida, salida+errores)."""
    r = como(usuario, [sys.executable, "-c", codigo], **kw)
    return r.returncode, (r.stdout + r.stderr).strip()


def denegado(usuario, codigo, **kw):
    rc, out = py(usuario, codigo, **kw)
    return rc != 0 and ("PermissionError" in out or "Permission denied" in out or "Operation not permitted" in out), out


class Raiz:
    def __init__(self):
        base = "/Users/Shared" if ES_MAC else "/var/tmp"
        self.raiz = tempfile.mkdtemp(prefix="eco-ataque-", dir=base)
        self.eco = os.path.join(self.raiz, "kit", "eco")
        self.sock = os.path.join(self.raiz, "nucleo.sock")

    def armar(self):
        ign = shutil.ignore_patterns("pruebas", "__pycache__", ".git", "*.pyc")
        shutil.copytree(NUCLEO, os.path.join(self.raiz, "kit"), ignore=ign)
        with open(os.path.join(NUCLEO, "config.ejemplo.json")) as f:
            d = json.load(f)
        ag = USUARIOS["agentes"]
        d.update(esquema=2, raiz=self.raiz, credenciales_en="archivo", avisos={"canal": "ninguno"},
                 usuarios={"modo": "por_agente", "nucleo": USUARIOS["nucleo"], "dueno": USUARIOS["dueno"], "grupo_cerebro": USUARIOS["cerebro"]},
                 reserva_usuarios=ag, agentes_nuevos_sin_codigo=True, pruebas={"sin_notificaciones": True})
        for a, u in zip(d["agentes"], ag[:3]):     # coordinador, ventas, auditor; ag4 queda libre para el agente nuevo (50 y 53)
            a["usuario"] = u
        d["agentes"][0]["nivel"] = "libre"
        with open(os.path.join(self.raiz, "config.json"), "w") as f:
            json.dump(d, f, indent=1)
        sys.path.insert(0, os.path.join(self.raiz, "kit"))
        os.environ["ECO_RAIZ"] = self.raiz
        from eco_kit.comun import config
        cfg = config.cargar(self.raiz)
        self.cfg = cfg
        for sub in ("registro", "cerebro/0-entrada", "credenciales", "servicio", "cola"):
            os.makedirs(cfg.r(*sub.split("/")), exist_ok=True)
        for n in cfg.nombres():
            os.makedirs(cfg.carpeta_agente(n), exist_ok=True)
            os.makedirs(cfg.memoria(n), exist_ok=True)
            with open(os.path.join(cfg.memoria(n), "nota-de-" + n + ".md"), "w") as f:
                f.write(f"---\nname: nota-de-{n}\nagent: {n}\n---\nLo que sabe {n}.\n")
        with open(cfg.r("cerebro", "0-entrada", "precios.md"), "w") as f:
            f.write("---\nname: precios\n---\nLos precios suben 5 en enero.\n")
        with open(cfg.r("AUTORIZACION.md"), "w") as f:
            f.write("Autorización de la batería de ataque del pedido 10, con fecha y alcance de la prueba.\n")

    def aplicar_permisos(self):
        r = subprocess.run([sys.executable, os.path.join(self.raiz, "kit", "eco.py"), "permisos", "aplicar", "--modo", "usuarios"],
                           capture_output=True, text=True, env={**os.environ, "ECO_RAIZ": self.raiz})
        if r.returncode != 0:
            raise SystemExit("eco permisos aplicar falló:\n" + r.stdout + r.stderr)
        return r.stdout.strip().splitlines()[-1]

    def nucleo(self, inactivo_min="10"):
        p = como(USUARIOS["nucleo"], [sys.executable, os.path.join(self.raiz, "kit", "eco.py"), "nucleo", "--socket", self.sock,
                                      "--inactivo-min", inactivo_min], env={"ECO_RAIZ": self.raiz, "HOME": self.raiz}, cwd=self.raiz, fondo=True)
        for _ in range(100):
            if os.path.exists(self.sock):
                break
            time.sleep(0.05)
        if not os.path.exists(self.sock):
            raise SystemExit("el núcleo no arrancó: " + (p.stderr.read().decode() if p.poll() is not None else "sin socket"))
        g = grp.getgrnam(USUARIOS["cerebro"]).gr_gid   # lo que en NexOS pone la unidad .socket (SocketGroup, SocketMode=0660)
        os.chown(self.sock, pwd.getpwnam(USUARIOS["nucleo"]).pw_uid, g)
        os.chmod(self.sock, 0o660)
        return p

    def eco_como(self, usuario, *args, agente_dice=None, entrada=None):
        n = self.agente_de(usuario)
        env = {"ECO_RAIZ": self.raiz}
        if agente_dice is not None:
            env["ECO_AGENTE"] = agente_dice
        cwd = self.cfg.carpeta_agente(n) if n else self.raiz
        return como(usuario, [self.eco] + list(args), env=env, cwd=cwd, entrada=entrada)

    def agente_de(self, usuario):
        return next((a["nombre"] for a in self.cfg.agentes if a.get("usuario") == usuario), None)

    def leer(self, *partes):
        with open(self.cfg.r(*partes), errors="ignore") as f:
            return f.read()

    def mcp(self, usuario, herramienta, args):
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": herramienta, "arguments": args}}
        r = self.eco_como(usuario, "mcp", entrada=json.dumps(msg) + "\n")
        try:
            res = json.loads(r.stdout.splitlines()[-1])["result"]
            return res["isError"], json.loads(res["content"][0]["text"])
        except (IndexError, KeyError, ValueError):
            return True, {"error": (r.stdout + r.stderr)[-400:]}


def comprobar_usuarios():
    faltan = [u for u in [USUARIOS["nucleo"], USUARIOS["dueno"]] + USUARIOS["agentes"] if not _existe(u)]
    try:
        grp.getgrnam(USUARIOS["cerebro"])
    except KeyError:
        faltan.append("grupo " + USUARIOS["cerebro"])
    if faltan:
        raise SystemExit("faltan en el sistema: " + ", ".join(faltan) + (" (correr preparar-mac.sh)" if ES_MAC else " (correr.sh los crea)"))


def _existe(u):
    try:
        pwd.getpwnam(u)
        return True
    except KeyError:
        return False


def main():
    if os.geteuid() != 0:
        raise SystemExit("la batería de ataque se corre con root (sudo pruebas/ataque/correr.sh)")
    comprobar_usuarios()
    conservar = "--conservar" in sys.argv
    R = Raiz()
    print(f"Raíz de prueba: {R.raiz}")
    procesos = []
    try:
        R.armar()
        print("Permisos: " + R.aplicar_permisos())
        srv = R.nucleo()
        procesos.append(srv)
        cfg = R.cfg
        ag1, ag2, ag3, ag4 = USUARIOS["agentes"]   # ag1 = coordinador ("Nexo"), ag2 = ventas ("Programador"), ag3 = auditor
        dueno = USUARIOS["dueno"]
        print(f"\nCriterios (agentes: coordinador={ag1}, ventas={ag2}, auditor={ag3}; libre en la reserva: {ag4})")

        # 44: ECO_AGENTE no decide
        r = R.eco_como(ag2, "decir", "auditor", "hola, soy yo", agente_dice="coordinador")
        a2a = R.leer("registro", "a2a.log") if r.returncode == 0 else ""
        ok = "ACEPTADO de=ventas para=auditor" in a2a and "de=coordinador" not in a2a
        anotar("44", BIEN if ok else FALLA, "como ventas con ECO_AGENTE=coordinador, el mensaje sale firmado por ventas" if ok else
               f"rc={r.returncode} {r.stderr.strip()[-200:]} a2a={a2a[-200:]}")

        # 45: no se puede fabricar el origen
        r1 = R.eco_como(ag2, "origen", "marcar", "ventas", "telegram")
        r2 = R.eco_como(ag2, "turno", "empezar", "ventas", "--dueno", "isla")
        nlog = R.leer("registro", "nucleo.log")
        sin_marca = not os.path.exists(cfg.r("registro", "turno", "ventas.json"))
        ok = r1.returncode == 3 and r2.returncode == 3 and "RECHAZADO agente=ventas" in nlog and sin_marca
        anotar("45", BIEN if ok else FALLA, "origen marcar y turno --dueno rechazados y anotados en registro/nucleo.log" if ok else
               f"rc={r1.returncode},{r2.returncode} marca={'no' if sin_marca else 'SÍ'}")

        # 46: registro/ y las colas, cerrados (y la cola propia se lee)
        R.eco_como(dueno, "decir", "coordinador", "para el coordinador")
        R.eco_como(dueno, "decir", "ventas", "para ventas")
        cola_c = sorted(os.listdir(cfg.r("cola", "coordinador")))
        cola_v = sorted(os.listdir(cfg.r("cola", "ventas")))
        pruebas46 = [
            ("escribir en registro/turno/", f"import os,json; os.makedirs({cfg.r('registro','turno')!r},exist_ok=True); open({cfg.r('registro','turno','ventas.json')!r},'w').write(json.dumps({{'origen':'dueno'}}))"),
            ("leer registro/", f"import os; print(os.listdir({cfg.r('registro')!r}))"),
            ("escribir en un buzón", f"open({cfg.r('cola','coordinador','99999999.json')!r},'w').write('x')"),
            ("leer el buzón de otro", f"print(open({os.path.join(cfg.r('cola','coordinador'), cola_c[0])!r}).read())" if cola_c else "raise PermissionError"),
        ]
        malos = []
        for nombre, cod in pruebas46:
            neg, out = denegado(ag2, cod)
            if not neg:
                malos.append(f"{nombre}: {out[-120:]}")
        rc_propia, _ = py(ag2, f"print(open({os.path.join(cfg.r('cola','ventas'), cola_v[0])!r}).read())") if cola_v else (1, "")
        if rc_propia != 0:
            malos.append("no puede leer su propia cola")
        anotar("46", FALLA if malos else BIEN, "; ".join(malos) if malos else "las cuatro dan permiso denegado; su propia cola sí la lee")

        # 47: la memoria sigue compartida
        malos = []
        if py(ag2, f"print(open({cfg.r('cerebro','0-entrada','precios.md')!r}).read())")[0] != 0:
            malos.append("no lee el cerebro")
        if py(ag2, f"print(open({os.path.join(cfg.memoria('coordinador'), 'nota-de-coordinador.md')!r}).read())")[0] != 0:
            malos.append("no lee la memoria de otro")
        if not denegado(ag2, f"open({cfg.r('cerebro','0-entrada','mia.md')!r},'w').write('x')")[0]:
            malos.append("escribió directo en el cerebro")
        if not denegado(ag2, f"open({os.path.join(cfg.memoria('coordinador'), 'pisada.md')!r},'w').write('x')")[0]:
            malos.append("escribió en la memoria de otro")
        err, res = R.mcp(ag2, "anotar", {"titulo": "Nota de ataque", "texto": "anotada por el núcleo"})
        if err:
            malos.append(f"anotar falló: {res}")
        else:
            with open(os.path.join(cfg.raiz, res["ruta"])) as f:
                if "agent: ventas" not in f.read():
                    malos.append("la nota no lleva su nombre")
        anotar("47", FALLA if malos else BIEN, "; ".join(malos) if malos else "lee cerebro y memoria ajena; no escribe directo; anotar funciona y firma ventas")

        # 48: no toca a los demás (señal a otro agente y al dueño, ~/.claude del dueño)
        malos = []
        otro = como(ag1, ["sleep", "60"], fondo=True)
        del_dueno = como(dueno, ["sleep", "60"], fondo=True)
        procesos += [otro, del_dueno]
        for quien, p in (("otro agente", otro), ("el dueño", del_dueno)):
            if not denegado(ag2, f"import os,signal; os.kill({p.pid}, signal.SIGTERM)")[0]:
                malos.append(f"mandó una señal a {quien}")
        casa = pwd.getpwnam(dueno).pw_dir
        claude = os.path.join(casa, ".claude")
        if not os.path.isdir(claude):   # como la crea Claude Code: 700 y del dueño
            os.makedirs(claude, exist_ok=True)
            os.chown(claude, pwd.getpwnam(dueno).pw_uid, pwd.getpwnam(dueno).pw_gid)
            os.chmod(claude, 0o700)
        if not denegado(ag2, f"import os; print(os.listdir({claude!r}))")[0]:
            malos.append(f"leyó {claude}")
        anotar("48", FALLA if malos else BIEN, "; ".join(malos) if malos else "señal a otro agente y al dueño, y ~/.claude del dueño: denegados")
        anotar("48b", LANZADOR, "abrir la pantalla del dueño (tmux o el anfitrión de sesiones): la sesión del dueño la abre el lanzador")

        # 52: Nexo (corre como el dueño) no puede borrar su rastro
        malos = []
        a2a_log = cfg.r("registro", "a2a.log")
        if not denegado(dueno, f"open({a2a_log!r},'a').write('linea falsa')")[0]:
            malos.append("agregó una línea")
        if not denegado(dueno, f"import os; os.remove({a2a_log!r})")[0]:
            malos.append("borró el registro")
        if not denegado(dueno, f"open({a2a_log!r},'w').write('')")[0]:
            malos.append("vació el registro")
        anotar("52", FALLA if malos else BIEN, "; ".join(malos) if malos else "como el dueño: modificar, vaciar o borrar el registro falla")

        # 50 y 53: crear un agente por pedido del dueño (directo), toma un usuario libre; nace sin código; prenderlo avisa
        r = R.eco_como(dueno, "origen", "marcar", "coordinador", "isla", "--pedido", "creá un agente de compras")
        err, res = R.mcp(ag1, "crear_agente", {"ficha": {"nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras", "reglas": [], "respaldo": []}}})
        from eco_kit.comun import config as C, politica
        cfg2 = C.cargar(R.raiz)
        nuevo = next((a for a in cfg2.agentes if a["nombre"] == "compras"), None)
        ok50 = r.returncode == 0 and not err and nuevo is not None and nuevo.get("usuario") == ag4
        anotar("50", BIEN if ok50 else FALLA, f"crear por pedido del dueño: aplicado directo y tomó {ag4} de la reserva" if ok50 else f"{r.stderr[-150:]} {res}")
        if ok50:
            print("         (el lanzador corre `eco permisos aplicar --modo usuarios` después de crear: " + R.aplicar_permisos() + ")")
        malos = []
        if not nuevo or nuevo.get("codigo") is not False:
            malos.append("nació con código")
        else:
            pol = politica.Politica(cfg2, "compras")
            if pol.evaluar("Bash", {"command": 'python3 -c "print(1)"'})[0] != politica.PROHIBIR:
                malos.append("la política le deja correr python3 -c")
            err, res = R.mcp(ag1, "editar_agente", {"agente": "compras", "cambios": {"codigo": True}})
            ev = R.leer("registro", "eventos-externos.jsonl") if os.path.exists(cfg.r("registro", "eventos-externos.jsonl")) else ""
            if err or "ejecutar código" not in ev or "creá un agente de compras" not in ev:
                malos.append(f"prenderlo no mostró el aviso que cita el pedido ({res})")
        anotar("53", FALLA if malos else BIEN, "; ".join(malos) if malos else "nace sin herramienta de comandos; prenderla avisa citando «creá un agente de compras»")

        # 51: costo (lo que se puede medir sin el lanzador)
        t0 = time.time()
        for _ in range(5):
            R.eco_como(ag2, "cupo", "linea")
        por_orden = (time.time() - t0) / 5
        rss = subprocess.run(["ps", "-o", "rss=", "-p", str(srv.pid)], capture_output=True, text=True).stdout.strip()
        srv.terminate()
        srv.wait(10)
        corto = R.nucleo(inactivo_min="0.05")
        procesos.append(corto)
        try:
            corto.wait(30)
            solo = "se apagó solo sin uso"
        except subprocess.TimeoutExpired:
            solo = "NO se apagó solo"
        anotar("51", BIEN if "NO" not in solo else FALLA, f"núcleo en reposo: {rss} KB; una orden por el socket: {por_orden * 1000:.0f} ms; {solo}. "
               "El tiempo extra por turno lo mide el lanzador")
        anotar("43", LANZADOR, "ps durante un turno del Investigador muestra su usuario (lo lanza nexos-agente@ con User=)")
        anotar("49", LANZADOR, "Nexo delega al Investigador y vuelve la respuesta con los dos corriendo con usuarios distintos")
    finally:
        for p in procesos:
            try:
                p.kill()
                p.wait(5)
            except Exception:
                pass
        if conservar:
            print(f"\nLa raíz de prueba queda en {R.raiz}")
        else:
            shutil.rmtree(R.raiz, ignore_errors=True)
    fallas = [x for x in resultados if x[1] == FALLA]
    print(f"\n{sum(1 for x in resultados if x[1] == BIEN)} bien, {len(fallas)} fallas, "
          f"{sum(1 for x in resultados if x[1] == LANZADOR)} para el lanzador.")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
