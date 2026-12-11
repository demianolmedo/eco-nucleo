"""NexOS, pedido 10: un usuario del sistema por agente. Lo que se prueba con un solo usuario del sistema (el de la Mac o
el de la CI). Las pruebas de ataque con usuarios de verdad (criterios 43 a 53) están en pruebas/ataque/.

Con un solo usuario, el socket se prueba así: el uid de quien corre la prueba se anota como el usuario de un agente (o como
el dueño), y se comprueba que el núcleo decide por ese uid y no por lo que diga ECO_AGENTE."""
import copy, getpass, json, os, re, shutil, socket, subprocess, tempfile, time
from base import ConRaiz, EJ, K
from eco_kit.comun import config, identidad, politica, salida, origen, permisos_raiz
from eco_kit.mcp import equipo
from eco_kit.servicio import rutas, datos, eventos
from eco_kit.mac import probar

YO = getpass.getuser()


def cfg_usuarios(d, agente_usuario=YO, dueno="dueno-x"):
    d.update(esquema=2, credenciales_en="archivo", avisos={"canal": "ninguno"},
             usuarios={"modo": "por_agente", "nucleo": "nucleo-x", "dueno": dueno, "grupo_cerebro": "cerebro-x"},
             reserva_usuarios="eco-ag-01..04")
    for a, u in zip(d["agentes"], ("eco-ag-01", agente_usuario, "eco-ag-03")):
        a["usuario"] = u
    return d


class Configuracion(ConRaiz):
    def test_validar(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        self.assertEqual(identidad.validar(d), [])
        self.assertEqual(config.validar(d), [])
        mal = copy.deepcopy(d)
        mal["usuarios"]["dueno"] = "nucleo-x"
        self.assertTrue(any("distintos" in e for e in identidad.validar(mal)))
        mal = copy.deepcopy(d)
        mal["agentes"][2]["usuario"] = mal["agentes"][0]["usuario"]
        self.assertTrue(any("ya es de" in e for e in identidad.validar(mal)))
        mal = copy.deepcopy(d)
        mal["agentes"][0]["codigo"] = "no"
        self.assertTrue(any("codigo" in e for e in config.validar(mal)))
        mal = copy.deepcopy(d)
        mal["agentes"][0]["usuario"] = "nucleo-x"
        self.assertTrue(any("usuario del núcleo" in e for e in identidad.validar(mal)))
        self.assertEqual(identidad.modo(EJ), "uno")
        self.assertEqual(identidad.modo(d), "por_agente")

    def test_reserva(self):
        d = {"reserva_usuarios": "nexos-ag-01..12", "agentes": [{"nombre": "a", "usuario": "nexos-ag-01"}]}
        self.assertEqual(len(identidad.reserva(d)), 12)
        self.assertEqual(identidad.reserva(d)[-1], "nexos-ag-12")
        self.assertEqual(identidad.tomar_libre(d), "nexos-ag-02")
        d["reserva_usuarios"] = ["nexos-ag-01"]
        with self.assertRaisesRegex(ValueError, "se agotó la reserva"):
            identidad.tomar_libre(d)


class CrearQuitar(ConRaiz):
    def _prop(self, d, tipo, agente, cambios):
        return rutas._transformar(self.cfg, d, {"tipo": tipo, "agente": agente, "cambios": cambios})

    def test_crear_toma_un_usuario_libre_y_quitar_lo_libera(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        n = self._prop(d, "crear", None, {"nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras"}})
        nuevo = next(a for a in n["agentes"] if a["nombre"] == "compras")
        self.assertEqual(nuevo["usuario"], "eco-ag-02")       # el primero libre (eco-ag-01 y 03 están tomados)
        self.assertNotIn("codigo", nuevo)                      # sin el campo vale true, como siempre
        self.assertEqual(config.validar(n), [])
        d2 = self._prop(n, "quitar", "compras", {})
        self.assertNotIn("eco-ag-02", identidad.usados(d2))
        dup = self._prop(d, "duplicar", "ventas", {"nombre": "ventas2"})
        b = next(a for a in dup["agentes"] if a["nombre"] == "ventas2")
        self.assertNotEqual(b["usuario"], d["agentes"][1]["usuario"])   # no hereda el usuario del original
        lleno = copy.deepcopy(d)
        lleno["reserva_usuarios"] = ["eco-ag-01", YO, "eco-ag-03"]
        with self.assertRaisesRegex(Exception, "se agotó la reserva"):
            self._prop(lleno, "crear", None, {"nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras"}})

    def test_un_solo_usuario_no_cambia(self):
        d = copy.deepcopy(EJ)
        n = self._prop(d, "crear", None, {"nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras"}})
        nuevo = next(a for a in n["agentes"] if a["nombre"] == "compras")
        self.assertNotIn("usuario", nuevo)
        self.assertNotIn("codigo", nuevo)

    def test_agentes_nuevos_sin_codigo_y_prenderlo_es_ampliacion(self):
        d = copy.deepcopy(EJ)
        d["agentes_nuevos_sin_codigo"] = True
        n = self._prop(d, "crear", None, {"nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras"}, "codigo": True})
        nuevo = next(a for a in n["agentes"] if a["nombre"] == "compras")
        self.assertIs(nuevo["codigo"], False)                  # el codigo pedido al crear no cuenta (como el nivel, E4)
        cfg = config.Cfg(n, self.cfg.raiz)
        amp = equipo.ampliaciones(cfg, "ficha", "compras", {"codigo": True})
        self.assertTrue(any("ejecutar código" in x for x in amp))
        self.assertEqual(equipo.ampliaciones(cfg, "ficha", "ventas", {"codigo": True}), [])  # ya lo tenía


class Politica(ConRaiz):
    def test_sin_codigo_no_hay_herramienta_de_comandos(self):
        d = copy.deepcopy(EJ)
        d["agentes"][1]["codigo"] = False
        cfg = config.Cfg(d, self.cfg.raiz)
        pol = politica.Politica(cfg, "ventas")
        for orden in ('python3 -c "print(1)"', "ls", "./eco decir coordinador hola", "eco decir coordinador hola > x"):
            self.assertEqual(pol.evaluar("Bash", {"command": orden})[0], politica.PROHIBIR, orden)
        self.assertEqual(pol.evaluar("Monitor", {"command": "tail -f x"})[0], politica.PROHIBIR)
        self.assertNotEqual(pol.evaluar("Bash", {"command": "eco decir coordinador hola"})[0], politica.PROHIBIR)
        self.assertEqual(pol.evaluar("Read", {"file_path": cfg.r("cerebro", "x.md")})[0], politica.PERMITIR)
        con = politica.Politica(self.cfg, "ventas")             # sin el campo: lo de siempre (1.2.2b)
        self.assertEqual(con.evaluar("Bash", {"command": "ls"})[0], politica.PERMITIR)


class RegistroNoVerificado(ConRaiz):
    def test_marca_en_el_registro_solo_con_eco_agente_sin_verificar(self):
        ruta = self.cfg.r("registro", "x.log")
        viejo = {k: os.environ.get(k) for k in ("ECO_AGENTE", "ECO_IDENTIDAD")}
        try:
            os.environ.pop("ECO_AGENTE", None)
            salida.anotar(ruta, "uno")
            os.environ["ECO_AGENTE"] = "ventas"
            salida.anotar(ruta, "dos")
            os.environ["ECO_IDENTIDAD"] = "verificada"
            salida.anotar(ruta, "falsa")                       # sin socket en la raíz, ponerla a mano no alcanza
            open(self.cfg.r("nucleo.sock"), "w").close()
            salida.anotar(ruta, "tres")
        finally:
            for k, v in viejo.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        l = open(ruta).read().splitlines()
        self.assertFalse(l[0].endswith(identidad.NO_VERIFICADA))
        self.assertTrue(l[1].endswith(" dos " + identidad.NO_VERIFICADA))
        self.assertTrue(l[2].endswith(" falsa " + identidad.NO_VERIFICADA))
        self.assertFalse(l[3].endswith(identidad.NO_VERIFICADA))

    def test_los_lectores_del_a2a_ignoran_la_marca(self):
        l = "2026-12-09 10:00:00 ACEPTADO de=ventas para=coordinador id=7 :: hola che " + identidad.NO_VERIFICADA
        for rx in (datos.A2A, eventos.A2A):
            self.assertEqual(rx.match(l).groups()[-1], "hola che")

    def test_eco_decir_con_eco_agente_queda_no_verificado(self):
        env = {**os.environ, "ECO_AGENTE": "ventas", "ECO_RAIZ": self.cfg.raiz}
        env.pop("ECO_IDENTIDAD", None)
        r = subprocess.run([os.path.join(K, "eco"), "decir", "dueno", "hola"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        log = open(self.cfg.r("registro", "a2a.log")).read()
        self.assertIn("ACEPTADO de=ventas para=dueno", log)
        self.assertIn(identidad.NO_VERIFICADA, log)

    def test_probar_avisa_del_riesgo(self):
        est, det = probar.c21_identidad(self.cfg)
        self.assertEqual(est, probar.BIEN)
        self.assertIn("AVISO: un solo usuario del sistema", det)
        d = copy.deepcopy(EJ)
        for a in d["agentes"]:
            a["codigo"] = False
        self.assertNotIn("AVISO", probar.c21_identidad(config.Cfg(d, self.cfg.raiz))[1])

    def test_un_agente_que_marca_el_origen_queda_anotado(self):
        env = {**os.environ, "ECO_AGENTE": "ventas", "ECO_RAIZ": self.cfg.raiz}
        r = subprocess.run([os.path.join(K, "eco"), "origen", "marcar", "ventas", "telegram"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 3)
        r = subprocess.run([os.path.join(K, "eco"), "turno", "empezar", "ventas", "--dueno", "isla"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 3)
        log = open(self.cfg.r("registro", "origen.log")).read()
        self.assertIn("RECHAZADO agente=ventas: eco origen marcar ventas", log)
        self.assertIn("RECHAZADO agente=ventas: eco turno empezar ventas --dueno", log)
        self.assertIsNone(origen.del_dueno(self.cfg, "ventas"))


class SocketBase(ConRaiz):
    """El núcleo detrás del socket, con el uid de esta prueba anotado como un agente, como el dueño o como nadie."""

    def arrancar(self, **kw):
        d = cfg_usuarios(copy.deepcopy(EJ), **kw)
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        self.cfg = config.cargar(self.cfg.raiz)
        self.dir_sock = tempfile.mkdtemp(prefix="eco-sock-", dir="/tmp")   # la ruta de un socket tiene un tope de 104 bytes
        self.sock = os.path.join(self.dir_sock, "n.sock")
        env = {k: v for k, v in os.environ.items() if k not in ("ECO_AGENTE", "ECO_SOCKET")}
        env["ECO_RAIZ"] = self.cfg.raiz
        self.srv = subprocess.Popen([os.path.join(K, "eco"), "nucleo", "--socket", self.sock, "--inactivo-min", "2"], env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for _ in range(100):
            if os.path.exists(self.sock):
                break
            time.sleep(0.05)
        self.assertTrue(os.path.exists(self.sock), self.srv.stderr.read1(2000) if self.srv.poll() is not None else "sin socket")

    def tearDown(self):
        if getattr(self, "srv", None):
            self.srv.kill()
            self.srv.wait()
            self.srv.stdout.close()
            self.srv.stderr.close()
            shutil.rmtree(self.dir_sock, ignore_errors=True)
        super().tearDown()

    def eco(self, *args, agente="nexo-falso", entrada=None):
        env = {**os.environ, "ECO_SOCKET": self.sock, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": agente, "ECO_SIN_NOTIFICACIONES": ""}
        return subprocess.run([os.path.join(K, "eco")] + list(args), capture_output=True, text=True, env=env, timeout=60, input=entrada)

    def log(self):
        return open(self.cfg.r("registro", "nucleo.log")).read()


class Socket(SocketBase):
    def test_eco_agente_no_decide_y_firma_el_kernel(self):   # criterio 44, con un solo usuario
        self.arrancar()
        r = self.eco("decir", "coordinador", "hola desde el socket", agente="coordinador")
        self.assertEqual(r.returncode, 0, r.stderr)
        a2a = open(self.cfg.r("registro", "a2a.log")).read()
        self.assertIn("ACEPTADO de=ventas para=coordinador", a2a)       # ventas es el usuario de esta prueba
        self.assertNotIn("de=coordinador", a2a)
        self.assertNotIn(identidad.NO_VERIFICADA, a2a)
        cola = os.listdir(self.cfg.r("cola", "coordinador"))           # con un usuario por agente, siempre la cola, fuera de registro/
        self.assertEqual(len(cola), 1)
        self.assertEqual(oct(os.stat(self.cfg.r("cola", "coordinador", cola[0])).st_mode & 0o777), "0o640")
        self.assertIn("ORDEN agente=ventas", self.log())

    def test_un_agente_no_marca_el_origen_ni_pide_ordenes_de_otro_rol(self):   # criterio 45
        self.arrancar()
        for orden in (("origen", "marcar", "ventas", "telegram"), ("turno", "empezar", "ventas", "--dueno", "isla"),
                      ("decir", "--cola", "coordinador"), ("permisos", "aplicar", "--modo", "usuarios"), ("credencial", "listar"),
                      ("estado", "publicar", "x", "y")):
            r = self.eco(*orden)
            self.assertEqual(r.returncode, 3, orden)
            self.assertIn("NEGADO", r.stderr)
        self.assertIn("RECHAZADO agente=ventas uid=", self.log())
        self.assertIn("eco origen marcar no está entre sus órdenes", self.log())
        self.assertIsNone(origen.del_dueno(self.cfg, "ventas"))

    def test_el_hook_del_agente_solo_borra_el_origen(self):   # punto 8
        self.arrancar()
        origen.marcar(self.cfg, "ventas", "isla")
        prompt = f'<channel source="plugin:telegram:telegram" chat_id="1" message_id="5" user="d" user_id="{self.cfg.dueno["telegram_id"]}">hola</channel>'
        self.assertIsNone(origen.desde_prompt(self.cfg, "ventas", prompt))
        self.assertIsNone(origen.del_dueno(self.cfg, "ventas"))

    def test_uid_desconocido_rechazado(self):
        self.arrancar(agente_usuario="eco-ag-02")
        r = self.eco("decir", "coordinador", "hola")
        self.assertEqual(r.returncode, 3)
        self.assertIn("no es un agente del equipo", r.stderr)
        self.assertRegex(self.log(), r"RECHAZADO uid=\d+ usuario=" + re.escape(YO))
        self.assertFalse(os.path.exists(self.cfg.r("registro", "a2a.log")))

    def test_el_lanzador_marca_el_origen(self):
        self.arrancar(agente_usuario="eco-ag-02", dueno=YO)
        r = self.eco("origen", "marcar", "ventas", "isla", "--pedido", "creá un agente de compras", agente="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(origen.del_dueno(self.cfg, "ventas")["canal"], "isla")
        self.assertIn("ORDEN lanzador", self.log())
        r = self.eco("decir", "--cola", "coordinador", agente="ventas")   # el lanzador lee las colas aunque diga ser un agente
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mcp_por_el_socket(self):
        self.arrancar()
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                              "clientInfo": {"name": "prueba", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "decirle_a", "arguments": {"agente": "coordinador", "mensaje": "por mcp"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "anotar", "arguments": {"titulo": "Precio nuevo", "texto": "sube 5"}}}]
        r = self.eco("mcp", agente="coordinador", entrada="".join(json.dumps(m) + "\n" for m in msgs))
        self.assertEqual(r.returncode, 0, r.stderr)
        resp = {x["id"]: x for x in map(json.loads, r.stdout.splitlines()) if x.get("id")}
        self.assertIn("ventas", resp[1]["result"]["instructions"])        # el servidor habla como ventas, no como coordinador
        self.assertTrue(resp[2]["result"]["tools"])
        self.assertFalse(resp[3]["result"]["isError"], resp[3])
        self.assertFalse(resp[4]["result"]["isError"], resp[4])
        nota = os.path.join(self.cfg.raiz, json.loads(resp[4]["result"]["content"][0]["text"])["ruta"])
        with open(nota) as f:
            self.assertIn("agent: ventas", f.read())                        # anotar firma con el agente que dio el kernel
        self.assertIn("ACEPTADO de=ventas para=coordinador", open(self.cfg.r("registro", "a2a.log")).read())

    def test_sin_socket_corre_aca_y_el_nucleo_no_lo_lanza_un_agente(self):
        self.arrancar()
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": "ventas"}
        r = subprocess.run([os.path.join(K, "eco"), "nucleo", "--socket", self.sock + "2"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.returncode, 3)


class Unidades(ConRaiz):
    def test_unidades_con_el_usuario_del_nucleo(self):
        from eco_kit.comun import nucleo
        import plistlib
        cfg = config.Cfg(cfg_usuarios(copy.deepcopy(EJ)), self.cfg.raiz)
        u = nucleo.unidades(cfg, "systemd")
        sock = next(v for k, v in u.items() if k.endswith(".socket"))
        self.assertIn(f"ListenStream={self.cfg.raiz}/nucleo.sock", sock)
        self.assertIn("SocketGroup=cerebro-x", sock)
        self.assertIn("SocketMode=0660", sock)
        for k, v in u.items():
            if k.endswith(".service"):
                self.assertIn("User=nucleo-x", v)
        l = nucleo.unidades(cfg, "launchd")
        n = plistlib.loads(next(v for k, v in l.items() if k.endswith("eco.nucleo.plist")).encode())
        self.assertEqual((n["UserName"], n["ProgramArguments"][1:3]), ("nucleo-x", ["nucleo", "--launchd"]))
        self.assertIs(n["inetdCompatibility"]["Wait"], True)        # launchd pasa el socket escuchando por la entrada estándar
        self.assertEqual(n["Sockets"]["Nucleo"]["SockPathMode"], 0o660)


class PermisosRaiz(ConRaiz):
    def test_reglas(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        cfg = config.Cfg(d, self.cfg.raiz)
        i = {"nucleo": (900, 900), "cerebro": 950, "agentes": {"ventas": (901, 901), "coordinador": (902, 902)}}
        r = {ruta: (u, g, md, ma) for ruta, u, g, md, ma, _ in permisos_raiz.reglas(cfg, i)}
        self.assertEqual(r[cfg.r("registro")], (900, 900, 0o750, 0o640))
        self.assertEqual(r[cfg.r("cerebro")], (900, 950, 0o2750, 0o640))
        self.assertEqual(r[cfg.r("cola", "ventas")], (900, 901, 0o2750, 0o640))
        self.assertEqual(r[cfg.carpeta_agente("ventas")], (901, 901, 0o2770, 0o660))
        self.assertEqual(r[cfg.memoria("ventas")], (901, 901, 0o2775, 0o664))
        self.assertEqual(r[cfg.raiz][:3], (900, 950, 0o710))

    def test_aplicar_sin_los_usuarios_no_toca_nada(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        r = subprocess.run([os.path.join(K, "eco"), "permisos", "aplicar", "--modo", "usuarios", "--simular"], capture_output=True, text=True,
                           env={**os.environ, "ECO_RAIZ": self.cfg.raiz}, timeout=60)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("FALTA: no existe el usuario del núcleo 'nucleo-x'", r.stdout)
        r = subprocess.run([os.path.join(K, "eco"), "permisos", "aplicar", "--modo", "usuarios"], capture_output=True, text=True,
                           env={**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": "ventas"}, timeout=60)
        self.assertEqual(r.returncode, 3)

    def test_completar_usuarios_al_activar(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        for a in d["agentes"]:
            a.pop("usuario")
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        cfg = config.cargar(self.cfg.raiz)
        dados = permisos_raiz.completar_usuarios(cfg)
        self.assertEqual([u for _, u in dados], ["eco-ag-01", "eco-ag-02", "eco-ag-03"])
        self.assertEqual(config.cargar(self.cfg.raiz).agente("ventas")["usuario"], "eco-ag-02")


from servicio_base import ConServicio


class CrearPorPedidoDelDueno(ConServicio):
    """Crear un agente por pedido del dueño se aplica directo también en el modo por agente: el coordinador (el uid de la
    prueba) llama a crear_agente por el socket; el agente nuevo recibe un usuario libre de la reserva."""

    def test_crear_directo_por_el_socket(self):
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        with open(self.cfg.r("AUTORIZACION.md"), "w") as f:
            f.write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")
        with open(self.cfg.r("config.json")) as f:
            d = json.load(f)
        d.update(usuarios={"modo": "por_agente", "nucleo": "nucleo-x", "dueno": "dueno-x", "grupo_cerebro": "cerebro-x"},
                 reserva_usuarios="eco-ag-01..05", agentes_nuevos_sin_codigo=True)
        for a, u in zip(d["agentes"], (YO, "eco-ag-02", "eco-ag-03")):
            a["usuario"] = u
        d["agentes"][0]["nivel"] = "libre"
        with open(self.cfg.r("config.json"), "w") as f:
            json.dump(d, f, indent=1)
        dir_sock = tempfile.mkdtemp(prefix="eco-sock-", dir="/tmp")
        sock = os.path.join(dir_sock, "n.sock")
        env = {k: v for k, v in os.environ.items() if k not in ("ECO_AGENTE", "ECO_SOCKET")}
        env["ECO_RAIZ"] = self.cfg.raiz
        srv = subprocess.Popen([os.path.join(K, "eco"), "nucleo", "--socket", sock], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if os.path.exists(sock):
                    break
                time.sleep(0.05)
            origen.marcar(self.cfg, "coordinador", "isla", "t-1", "creá un agente de compras")   # lo marca el lanzador
            msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "crear_agente", "arguments": {"ficha": {
                "nombre": "compras", "rol": {"tipo": "area", "funcion": "Compras", "reglas": [], "respaldo": []}}}}}
            r = subprocess.run([os.path.join(K, "eco"), "mcp"], input=json.dumps(msg) + "\n", capture_output=True, text=True, timeout=180,
                               env={**os.environ, "ECO_SOCKET": sock, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": "ventas"})
            res = json.loads(r.stdout.splitlines()[-1])["result"]
            print("\n  crear_agente por el socket ->", res["content"][0]["text"][:200])
            self.assertFalse(res["isError"], res)
            with open(self.cfg.r("config.json")) as f:
                nuevo = next(a for a in json.load(f)["agentes"] if a["nombre"] == "compras")
            self.assertEqual(nuevo["usuario"], "eco-ag-01")       # el primero libre de la reserva
            self.assertIs(nuevo["codigo"], False)
            with open(self.cfg.r("registro", "nucleo.log")) as f:
                self.assertIn(f"ORDEN agente=coordinador", f.read())
        finally:
            srv.kill()
            srv.wait()
            shutil.rmtree(dir_sock, ignore_errors=True)


class AjustesDeLaLaptop(SocketBase):
    """Lo que encontró opus-aislamiento al armar la parte de NexOS del pedido 10."""

    def test_el_agente_del_dueno_por_el_socket(self):
        # Nexo (el coordinador) corre con el usuario del dueño: con ECO_AGENTE=coordinador es Nexo; sin él, el lanzador
        self.arrancar(agente_usuario="eco-ag-02", dueno=YO)
        d = json.load(open(self.cfg.r("config.json")))
        d["agentes"][0]["usuario"] = YO
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.assertEqual(config.validar(d), [])
        r = self.eco("decir", "ventas", "hola desde Nexo", agente="coordinador")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ACEPTADO de=coordinador para=ventas", open(self.cfg.r("registro", "a2a.log")).read())
        self.assertIn("ORDEN agente=coordinador (usuario del dueño)", self.log())
        r = self.eco("origen", "marcar", "ventas", "isla", agente="coordinador")   # como Nexo no puede lo del lanzador
        self.assertEqual(r.returncode, 3)
        msg = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                            "clientInfo": {"name": "prueba", "version": "1"}}}
        r = self.eco("mcp", agente="coordinador", entrada=json.dumps(msg) + "\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("coordinador", json.loads(r.stdout.splitlines()[0])["result"]["instructions"])
        r = self.eco("decir", "ventas", "del lanzador", agente="auditor")         # otro ECO_AGENTE desde el dueño: lanzador
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ACEPTADO de=dueno para=ventas", open(self.cfg.r("registro", "a2a.log")).read())
        r = self.eco("origen", "marcar", "ventas", "isla", agente="")
        self.assertEqual(r.returncode, 0, r.stderr)
        dos = copy.deepcopy(d)
        dos["agentes"][1]["usuario"] = YO
        self.assertTrue(any("ya es de" in e for e in identidad.validar(dos)))     # uno solo con el usuario del dueño

    def test_el_lanzador_marca_ocupado(self):
        from eco_kit.comun import buscador
        self.arrancar(agente_usuario="eco-ag-02", dueno=YO)
        r = self.eco("turno", "ocupado", agente="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(buscador.ocupado(self.cfg))
        self.assertEqual(self.eco("turno", "libre", agente="").returncode, 0)
        self.assertFalse(buscador.ocupado(self.cfg))
        self.assertEqual(self.eco("turno", "empezar", "ventas", agente="").returncode, 0)   # un turno también marca ocupado
        self.assertTrue(buscador.ocupado(self.cfg))
        self.eco("turno", "libre", agente="")
        self.assertTrue(buscador.ocupado(self.cfg))                                       # con un turno abierto, sigue
        self.assertEqual(self.eco("turno", "terminar", "ventas", agente="").returncode, 0)
        self.assertFalse(buscador.ocupado(self.cfg))

    def test_ver_ficha_trae_codigo(self):
        d = cfg_usuarios(copy.deepcopy(EJ))
        d["agentes"][1]["codigo"] = False
        cfg = config.Cfg(d, self.cfg.raiz)
        self.assertIs(equipo.f_ficha(cfg, "coordinador", {"agente": "ventas"})["codigo"], False)
        self.assertEqual(equipo.f_ficha(cfg, "coordinador", {"agente": "ventas"})["usuario"], YO)
        self.assertIs(equipo.f_ficha(cfg, "coordinador", {"agente": "auditor"})["codigo"], True)
