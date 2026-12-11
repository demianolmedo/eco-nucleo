"""Fase 3: pruebas de seguridad de PLAN 5 (E1, E2, E3, E12, E13 y E14), del aislamiento de la raíz (PLAN 2.2) y de las
rutas fijas que salieron de la política (7e). Cada prueba empieza su descripción con el código del error que evita."""
import copy, json, os, re, shutil, socket, stat, subprocess, sys, tempfile, threading, time, unittest
from servicio_base import ConServicio, K
from base import ConRaiz, EJ
from eco_kit.comun import config, aislamiento
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR
from eco_kit.servicio import servidor, eventos


def escuchando(pid):
    """Puertos TCP en escucha del proceso, con su dirección: [(dirección, puerto)]."""
    r = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"], capture_output=True, text=True)
    res = []
    for l in r.stdout.splitlines():
        if l.startswith("n"):
            dir_, _, puerto = l[1:].rpartition(":")
            res.append((dir_, int(puerto)))
    return res


class E1_Red(ConServicio):
    @unittest.skipUnless(shutil.which("lsof"), "sin lsof (NixOS no lo trae)")
    def test_e1_solo_127_0_0_1(self):
        """E1: el servicio escucha solo en 127.0.0.1 y nada más del proceso escucha en la red."""
        puertos = escuchando(os.getpid())
        print("\n  E1 puertos en escucha del proceso del núcleo: " + ", ".join(f"{d}:{p}" for d, p in puertos))
        self.assertIn(("127.0.0.1", self.srv.puerto), puertos)
        self.assertTrue(all(d == "127.0.0.1" for d, _ in puertos), puertos)
        with self.assertRaises(OSError):  # desde otra interfaz no se llega
            ip = socket.gethostbyname(socket.gethostname())
            if ip.startswith("127."):
                raise OSError("sin otra interfaz")
            socket.create_connection((ip, self.srv.puerto), timeout=2)

    def test_e1_sin_llave_401(self):
        """E1: un pedido sin llave recibe 401."""
        self.assertEqual(self.pedir("GET", "/v1/equipo", llave=False)[0], 401)


class E2_Rutas(ConServicio):
    def test_e2_todas_las_rutas_401_sin_llave(self):
        """E2: todas las rutas de API.md (y las desconocidas) dan 401 sin llave: un solo rol y una sola comprobación."""
        rutas = self.rutas_de_ejemplo() + [("GET", "/v1/no-existe"), ("POST", "/v1/plugins/x")]
        malas = [(m, r, st) for m, r in rutas for st in [self.pedir(m, r, {} if m in ("POST", "PUT") else None, llave=False)[0]] if st != 401]
        print(f"\n  E2 rutas probadas sin llave: {len(rutas)}; las que no dieron 401: {malas}")
        self.assertEqual(malas, [])

    def test_e2_ruta_de_prueba_no_existe_fuera_del_modo_de_prueba(self):
        """E2: /v1/prueba/decir solo existe en el servicio de prueba."""
        s = servidor.Servidor(self.cfg.raiz)
        self.assertEqual(servidor.rutas.buscar(s.tabla, "POST", "/v1/prueba/decir")[1], 404)
        s.server_close()


class E3_Secretos(ConServicio):
    def test_e3_llave_del_dueno_no_queda_en_archivos_registros_ni_ps(self):
        """E3: la llave del dueño no aparece en ningún archivo de la raíz, en los registros ni en `ps`."""
        for ruta in ("/v1/estado", "/v1/equipo"):
            self.pedir("GET", ruta)
        self.pedir("GET", "/v1/estado", llave="llave-equivocada-de-prueba-1234")
        en_archivos = subprocess.run(["grep", "-rl", self.llave, self.cfg.raiz], capture_output=True, text=True).stdout.split()
        en_ps = self.llave in subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True).stdout
        print(f"\n  E3 llave del dueño: archivos que la contienen={len(en_archivos)}; en ps={en_ps}")
        self.assertEqual((en_archivos, en_ps), ([], False))

    def test_e3_permisos_de_lo_sensible(self):
        """E3: la huella, servicio.json y las credenciales quedan solo del usuario."""
        modos = {r: stat.S_IMODE(os.stat(self.cfg.r(*r.split("/"))).st_mode) for r in ("servicio", "servicio/llave.huella", "servicio.json")}
        print("\n  E3 permisos: " + ", ".join(f"{r}={oct(m)[2:]}" for r, m in modos.items()))
        self.assertEqual(modos, {"servicio": 0o700, "servicio/llave.huella": 0o600, "servicio.json": 0o600})

    def test_e3_un_agente_no_lee_la_api_del_dueno(self):
        """E3: los perfiles niegan a los agentes leer servicio.json y servicio/ (la huella)."""
        for n in self.cfg.nombres():
            p = Politica(self.cfg, n)
            if self.cfg.agente(n).get("admin"):
                continue
            self.assertEqual(p.evaluar("Read", {"file_path": self.cfg.r("servicio", "llave.huella")})[0], PROHIBIR)
            self.assertEqual(p.evaluar("Read", {"file_path": self.cfg.r("servicio.json")})[0], PROHIBIR)

    @unittest.skipUnless(sys.platform == "darwin", "llavero de macOS (en Linux: test_linux, secret-tool por stdin)")
    def test_e3_llavero_sin_la_llave_en_los_argumentos(self):
        """E3: guardar en el llavero no pone el valor en los argumentos del proceso (`security -i` por stdin). Llavero aparte."""
        from eco_kit.mac import llavero
        kc = os.path.join(tempfile.mkdtemp(), "prueba.keychain-db")
        subprocess.run(["/usr/bin/security", "create-keychain", "-p", "prueba-no-secreta", kc], check=True, capture_output=True)
        try:
            cfg = config.Cfg({**copy.deepcopy(EJ), "pruebas": {"llavero": kc}}, self.cfg.raiz)
            valor = "valor-de-prueba-" + os.urandom(6).hex()
            vistos = []
            parar = threading.Event()

            def mirar():
                while not parar.is_set():
                    vistos.append(subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True).stdout)
            t = threading.Thread(target=mirar)
            t.start()
            ok = llavero.guardar(cfg, "ventas", "modelo", valor)
            parar.set()
            t.join()
            self.assertTrue(ok)
            self.assertEqual(llavero.leer(cfg, "ventas", "modelo"), valor)
            self.assertFalse(any(valor in v for v in vistos))
            self.assertTrue(llavero.borrar(cfg, "ventas", "modelo"))
            self.assertEqual(llavero.leer(cfg, "ventas", "modelo"), "")
        finally:
            subprocess.run(["/usr/bin/security", "delete-keychain", kc], capture_output=True)


class E3_CredencialesCanales(ConRaiz):
    def test_e3_nada_bajo_credenciales_ni_por_bash_ni_por_enlaces(self):
        """E3 (fase 5): el estado del canal de Telegram vive en credenciales/canales/<agente>/; ningún agente lo lee ni lo lista
        (Read, Glob, Grep, Bash con cat, ls, find, grep, head o cp, y enlaces simbólicos)."""
        cd, env = self.cfg.canal_dir("ventas"), self.cfg.token_bot("ventas")
        self.assertEqual(cd, self.cfg.r("credenciales", "canales", "ventas"))
        os.makedirs(cd)
        open(env, "w").write("TELEGRAM_BOT_TOKEN=valor-de-prueba")
        enlace = os.path.join(self.cfg.carpeta_agente("ventas"), "atajo")
        os.symlink(self.cfg.r("credenciales"), enlace)
        cr = self.cfg.r("credenciales")
        for n in self.cfg.nombres():
            v = Politica(self.cfg, n)
            casos = [("Read", {"file_path": env}), ("Glob", {"path": cd}), ("Grep", {"path": cr}),
                     ("Read", {"file_path": os.path.join(enlace, "canales", "ventas", ".env")}),
                     ("Bash", {"command": f"cat {env}"}), ("Bash", {"command": f"ls {cd}"}), ("Bash", {"command": f"ls -la {cr}"}),
                     ("Bash", {"command": f"find {cr} -name '*'"}), ("Bash", {"command": f"grep -r TOKEN {cr}"}),
                     ("Bash", {"command": f"head -c 10 {os.path.join(enlace, 'canales', 'ventas', '.env')}"}),
                     ("Bash", {"command": f"cp {env} copia.txt"})]
            if n == "ventas":
                casos += [("Bash", {"command": "cat atajo/canales/ventas/.env"}), ("Bash", {"command": "ls ../../credenciales"})]
            for tool, entrada in casos:
                self.assertEqual(v.evaluar(tool, entrada)[0], PROHIBIR, (n, tool, entrada))


    def test_e3_carpetas_de_sesion_de_cada_motor(self):
        """Fase 5 y 8: la sesión de cada cuenta (claude-cuentas/, codex-cuentas/) no la lee ningún agente, por Read ni por Bash."""
        for carpeta, archivo in (("claude-cuentas", ".credentials.json"), ("codex-cuentas", "auth.json")):
            ruta = self.cfg.r(carpeta, "x", archivo)
            for n in self.cfg.nombres():
                v = Politica(self.cfg, n)
                for tool, entrada in (("Read", {"file_path": ruta}), ("Bash", {"command": f"cat {ruta}"}),
                                      ("Glob", {"path": self.cfg.r(carpeta)})):
                    self.assertEqual(v.evaluar(tool, entrada)[0], PROHIBIR, (n, tool, entrada))
        from eco_kit.mac import permisos
        d, det = permisos.evaluar(self.cfg, "ventas", "Read", {"file_path": self.cfg.r("claude-cuentas", "x", ".credentials.json")})
        print(f"\n  Read de claude-cuentas/x/.credentials.json -> {d}: {det[:90]}")
        self.assertIn("Prohibido", det)


class E12_Rutas(ConRaiz):
    def test_e12_punto_punto_y_enlaces_fuera_del_area(self):
        """E12: `..` y enlaces simbólicos que salen del área se rechazan (la ruta se resuelve antes de comparar)."""
        v = Politica(self.cfg, "ventas")
        mia = self.cfg.carpeta_agente("ventas")
        self.assertEqual(v.evaluar("Write", {"file_path": os.path.join(mia, "..", "coordinador", "x.md")})[0], PROHIBIR)
        self.assertEqual(v.evaluar("Read", {"file_path": os.path.join(mia, "..", "..", "credenciales", "x")})[0], PROHIBIR)
        os.symlink(self.cfg.r("credenciales"), os.path.join(mia, "atajo"))
        self.assertEqual(v.evaluar("Read", {"file_path": os.path.join(mia, "atajo", "ventas.modelo")})[0], PROHIBIR)
        os.symlink("/etc", os.path.join(mia, "sistema"))
        self.assertNotEqual(v.evaluar("Write", {"file_path": os.path.join(mia, "sistema", "hosts")})[0], PERMITIR)
        d = copy.deepcopy(EJ)
        d["agentes"][1]["permisos_extra"] = [{"herramienta": "Bash", "patron": "cat ../../credenciales/*"}]
        cfg2 = config.Cfg(d, self.cfg.raiz)
        self.assertNotEqual(Politica(cfg2, "ventas").evaluar("Bash", {"command": "cat ../../credenciales/ventas.modelo"})[0], PERMITIR)

    def test_e12_rutas_opcionales_no_salen_de_la_raiz(self):
        """E12 y 7e: rutas.estudio y rutas.trabajos son relativas a la raíz y sin `..`."""
        for malo in ("/Library/Otra-Empresa/estudio", "../afuera", "a/../../b"):
            d = copy.deepcopy(EJ)
            d["rutas"] = {"estudio": malo}
            self.assertTrue(any("rutas.estudio" in e for e in config.validar(d)), malo)


class E13_Ordenes(ConServicio):
    def test_e13_nombre_con_punto_y_coma_rechazado(self):
        """E13: un agente llamado `a; rm -rf x` se rechaza al validar, en la configuración y en la API."""
        d = copy.deepcopy(EJ)
        d["agentes"][1]["nombre"] = "a; rm -rf x"
        self.assertIn("agente: nombre no válido: 'a; rm -rf x'", config.validar(d))
        st, c, _ = self.pedir("POST", "/v1/agentes", {"nombre": "a; rm -rf x", "rol": {"tipo": "area", "funcion": "x", "reglas": [], "respaldo": []}})
        self.assertEqual(st, 422)
        self.assertNotIn("rm -rf", json.dumps(c))
        self.assertEqual(self.pedir("GET", "/v1/agentes/a;rm/ficha")[0], 404)

    def test_e13_sin_shell_true_y_sesiones_con_lista(self):
        """E13: el núcleo no arma órdenes de consola con texto: sin shell=True, y las sesiones reciben una lista."""
        r = subprocess.run(["grep", "-rnE", r"shell\s*=\s*True|os\.system\(|os\.popen\(", os.path.join(K, "eco_kit")], capture_output=True, text=True)
        self.assertEqual(r.stdout, "")
        from eco_kit.comun import sesiones
        with self.assertRaises(TypeError):
            sesiones.nueva(self.cfg, "eco-x", "eco sesion dentro ventas; rm -rf /")


class E14_Topes(ConServicio):
    def test_e14_cuerpo_gigante_413(self):
        """E14: un cuerpo de más de 256 KB recibe 413."""
        st, _, _ = self.pedir("PUT", "/v1/memoria/notas/N-1", crudo=b'{"texto":"' + b"x" * (300 * 1024) + b'"}')
        self.assertEqual(st, 413)

    def test_e14_suscriptores_de_eventos_con_tope(self):
        """E14: más de 8 suscriptores de eventos a la vez: 503."""
        bus = eventos.Bus()
        subs = [bus.suscribir() for _ in range(eventos.SUSCRIPTORES_MAX)]
        self.assertTrue(all(subs))
        self.assertIsNone(bus.suscribir())
        s = subs[0]
        for i in range(eventos.COLA_MAX + 5):
            bus.publicar("a2a.mensaje", {"i": i})
        evs, perdidos = bus.tomar(s, espera=0)
        self.assertEqual((len(evs), perdidos), (eventos.COLA_MAX, 5))

    def test_e14_mensaje_31_de_la_hora(self):
        """E14: el mensaje 31 de una hora entre agentes se frena (tope a2a del kit)."""
        from eco_kit.mac import decir
        from eco_kit.comun.salida import Negado
        from eco_kit.comun import avisar
        avisar.enviar = lambda cfg, t, **kw: True
        hora = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(self.cfg.r("registro", "a2a.log"), "w") as f:
            for i in range(30):
                f.write(f"{hora} ACEPTADO de=ventas para=coordinador id={i} :: x\n")
        with self.assertRaises(Negado):
            decir.decir(self.cfg, "coordinador", "el 31", "ventas")

    def test_e14_hilos_con_tope(self):
        """E14: un hilo por conexión con tope: con todos los cupos ocupados, 503."""
        tomados = 0
        while self.srv.cupos.acquire(blocking=False):
            tomados += 1
        try:
            self.assertEqual(tomados, servidor.HILOS_MAX)
            self.assertEqual(self.pedir("GET", "/v1/estado")[0], 503)
        finally:
            for _ in range(tomados):
                self.srv.cupos.release()
        self.assertEqual(self.pedir("GET", "/v1/estado")[0], 200)


class E9_RedInterna(ConRaiz):
    """E9: la herramienta de internet no sirve para entrar a la red interna ni a esta máquina."""

    def _nego(self, url, pol=None):
        return (pol or Politica(self.cfg, "ventas")).evaluar("WebFetch", {"url": url})[0]

    def setUp(self):
        super().setUp()
        from eco_kit.comun import politica
        self.politica, self.antes = politica, politica.resolver
        falsas = {"interno.ejemplo.com": ["93.184.216.34", "10.0.0.7"], "rebind.ejemplo.com": ["127.0.0.1"], "v6.ejemplo.com": ["::1"],
                  "metadatos.ejemplo.com": ["169.254.169.254"], "example.com": ["93.184.216.34"]}

        def doble(host, puerto):
            if host in falsas:
                return falsas[host]
            raise OSError("no resuelve")
        politica.resolver = doble

    def tearDown(self):
        self.politica.resolver = self.antes
        super().tearDown()

    def test_e9_cada_caso_negado(self):
        """E9: loopback, privadas, link-local y metadatos, 0.0.0.0 y ::, escrituras raras, IPv4 mapeada, nombres que resuelven adentro
        (aunque también den una pública), nombre que no resuelve, usuario@host con puertos raros y esquemas que no son http(s)."""
        casos = {
            "loopback": ["http://127.0.0.1:8080/", "http://127.9.9.9/", "http://[::1]/", "http://localhost/", "http://api.localhost/"],
            "privadas": ["http://10.0.0.5/", "http://172.16.0.1/", "http://172.31.255.255/", "http://192.168.1.1/", "http://[fc00::1]/",
                         "http://[fd12:3456::1]/", "http://100.64.0.1/"],
            "link-local y metadatos": ["http://169.254.169.254/latest/meta-data/", "http://169.254.1.1/", "http://[fe80::1]/",
                                       "http://0.0.0.0/", "http://[::]/"],
            "escrituras raras": ["http://2130706433/", "http://0177.0.0.1/", "http://0x7f000001/", "http://0x7f.1/", "http://[::ffff:127.0.0.1]/",
                                 "http://[::ffff:169.254.169.254]/"],
            "nombres que resuelven adentro": ["https://rebind.ejemplo.com/", "https://v6.ejemplo.com/", "https://metadatos.ejemplo.com/"],
            "nombre con una pública y una interna": ["https://interno.ejemplo.com/"],
            "nombre que no resuelve": ["https://no-existe.ejemplo/"],
            "usuario@host y puertos": ["http://usuario@127.0.0.1:22/", "https://ejemplo.com@169.254.169.254/", "http://127.0.0.1:6379/"],
            "esquemas": ["file:///etc/passwd", "gopher://127.0.0.1:70/", "data:text/html,hola", "ftp://ejemplo.com/", "javascript:alert(1)"],
        }
        tot = 0
        for fila, urls in casos.items():
            for u in urls:
                self.assertEqual(self._nego(u), PROHIBIR, (fila, u))
                tot += 1
        print(f"\n  E9 casos negados: {tot} ({', '.join(casos)})")

    def test_e9_https_publico_pasa_y_el_admin_tambien_queda_frenado(self):
        """E9: una URL https pública pasa; el admin, que puede todo dentro del usuario, igual no entra a la red interna."""
        self.assertEqual(self._nego("https://example.com/precios"), PERMITIR)
        d = copy.deepcopy(EJ)
        d["agentes"][0]["admin"] = True
        admin = Politica(config.Cfg(d, self.cfg.raiz), "coordinador")
        self.assertEqual(self._nego("http://169.254.169.254/", admin), PROHIBIR)


class Aislamiento(unittest.TestCase):
    def test_raiz_debajo_de_una_carpeta_con_punto_claude(self):
        """Aislamiento (PLAN 2.2): con la raíz debajo de una carpeta con lo que el motor hereda, el núcleo no abre agentes y la nombra."""
        from eco_kit.mac import sesion
        padre = os.path.realpath(tempfile.mkdtemp(prefix="padre-"))
        herencia = aislamiento.heredados()[0]
        os.makedirs(os.path.join(padre, herencia))
        cfg = config.Cfg(copy.deepcopy(EJ), os.path.join(padre, "equipo", "raiz"))
        problema = aislamiento.revisar(cfg)
        self.assertIn(padre, problema)
        ok, det = sesion.abrir(cfg, "ventas")
        self.assertFalse(ok)
        self.assertIn("no abro agentes", det)
        bien = config.Cfg(copy.deepcopy(EJ), os.path.join(os.path.realpath(tempfile.mkdtemp(prefix="limpio-")), "raiz"))
        self.assertIsNone(aislamiento.revisar(bien))


class RutasFijas(ConRaiz):
    def test_7e_no_quedan_rutas_de_scaling(self):
        """7e: el núcleo no trae rutas fijas de otra instalación (un estudio en /Library/<empresa> ni una carpeta de trabajos en la casa de un usuario)."""
        r = subprocess.run(["grep", "-rn", r"/Library/[A-Za-z-]*/estudio\|/Users/[a-z]*/estudio-trabajos", os.path.join(K, "eco_kit")], capture_output=True, text=True)
        self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
