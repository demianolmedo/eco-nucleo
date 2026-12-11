"""Pruebas de lo nuevo en 1.1.0: admin, MCP propios, arranque en modo sistema, marca de arranque, credencial por stdin,
datos de tipo servicio. Todo es opcional: con la configuración de ejemplo el kit se comporta como 1.0.0."""
import copy, io, json, os, plistlib, sys, tempfile, time, unittest
from unittest import mock
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config, perfiles
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR, DUENO
from eco_kit.comun import politica as _politica
_politica.resolver = lambda host, puerto: ["93.184.216.34"]  # fase 3, E9: sin DNS real en las pruebas
from eco_kit.comun.salida import Negado
from eco_kit.mac import launchd, credenciales, vigias

EJ = json.load(open(os.path.join(K, "config.ejemplo.json")))


def datos(f=None):
    d = copy.deepcopy(EJ)
    if f:
        f(d)
    return d


def cfg_de(d, tmp):
    c = config.Cfg(d, os.path.join(tmp, "raiz"))
    for n in c.nombres():
        os.makedirs(c.carpeta_agente(n), exist_ok=True)
        os.makedirs(c.memoria(n), exist_ok=True)
    for z in ("credenciales", "cerebro", "kit", "registro", "auditoria", "perfiles"):
        os.makedirs(c.r(z), exist_ok=True)
    return c


class Compatibilidad(unittest.TestCase):
    """La configuración de ejemplo (sin campos nuevos) da lo mismo que en 1.0.0."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = cfg_de(datos(), self.tmp)

    def test_valores_por_defecto(self):
        self.assertEqual(config.validar(EJ), [])
        self.assertEqual(self.cfg.arranque["modo"], "gui")
        for a in self.cfg.agentes:
            self.assertFalse(a["admin"])
            self.assertFalse(a["mcp_propios"])

    def test_perfil_igual_que_antes(self):
        for n in self.cfg.nombres():
            p = perfiles.generar(self.cfg, n)
            self.assertNotIn("enableAllProjectMcpServers", p)
            self.assertEqual(p["permissions"]["deny"], perfiles.negaciones(self.cfg))
            self.assertEqual(perfiles.lint(p, self.cfg), [])

    def test_mcp_ajeno_sigue_pidiendo_al_dueno(self):
        v = Politica(self.cfg, "ventas")
        self.assertEqual(v.evaluar("mcp__context7__query-docs", {})[:2], (PEDIR, DUENO))

    def test_launchd_gui(self):
        self.assertFalse(launchd.sistema(self.cfg))
        self.assertTrue(launchd.ruta_plist(self.cfg).endswith(os.path.join("Library", "LaunchAgents", self.cfg.etiqueta_latido + ".plist")))
        self.assertNotIn("UserName", plistlib.loads(launchd.contenido(self.cfg).encode()))


class Validacion(unittest.TestCase):
    def test_admin_y_mcp(self):
        self.assertIn("agente auditor: el auditor no puede ser admin", config.validar(datos(lambda d: d["agentes"][2].update(admin=True))))
        self.assertIn("solo puede haber un agente admin",
                      config.validar(datos(lambda d: (d["agentes"][0].update(admin=True), d["agentes"][1].update(admin=True)))))
        self.assertIn("agente ventas: mcp_propios debe ser true o false", config.validar(datos(lambda d: d["agentes"][1].update(mcp_propios="si"))))
        self.assertEqual(config.validar(datos(lambda d: (d["agentes"][0].update(admin=True), d["agentes"][1].update(mcp_propios=True)))), [])

    def test_arranque(self):
        self.assertIn("arranque.modo: gui o sistema", config.validar(datos(lambda d: d.update(arranque={"modo": "otro"}))))
        e = config.validar(datos(lambda d: d.update(arranque={"modo": "sistema"})))
        self.assertIn("arranque.usuario: hace falta el usuario de macOS que corre el kit", e)
        self.assertIn("arranque.log: hace falta una ruta absoluta, fuera de la raíz", e)
        self.assertIn("arranque.marca: tiene que ser una ruta absoluta", config.validar(datos(lambda d: d.update(arranque={"marca": "rel/x"}))))
        ok = {"modo": "sistema", "usuario": "agentes", "log": "/var/log/agentes/latido.log", "marca": "/var/run/agentes-pf.ok"}
        self.assertEqual(config.validar(datos(lambda d: d.update(arranque=ok))), [])

    def test_datos_servicio(self):
        self.assertEqual(config.validar(datos(lambda d: d.update(datos=[{"nombre": "ado", "tipo": "servicio", "credencial_en": "~/x/ado.pat", "agentes": ["ventas"]}]))), [])


class Admin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = cfg_de(datos(lambda d: d["agentes"][0].update(admin=True)), self.tmp)
        self.adm = Politica(self.cfg, "coordinador")
        self.v = Politica(self.cfg, "ventas")

    def test_admin_hace_todo(self):
        for orden in ("tmux ls", "launchctl list", "python3 x.py", "cat " + self.cfg.r("credenciales", "ventas.modelo"), "eco instalar plan"):
            self.assertEqual(self.adm.evaluar("Bash", {"command": orden})[0], PERMITIR, orden)
        self.assertEqual(self.adm.evaluar("Read", {"file_path": self.cfg.r("credenciales", "ventas.modelo")})[0], PERMITIR)
        self.assertEqual(self.adm.evaluar("Write", {"file_path": self.cfg.r("perfiles", "ventas.json")})[0], PERMITIR)
        self.assertEqual(self.adm.evaluar("WebFetch", {"url": "https://x"})[0], PERMITIR)
        self.assertEqual(self.adm.evaluar("mcp__algo__x", {})[0], PERMITIR)

    def test_web_del_admin_cerrada_por_configuracion(self):
        self.cfg.agente("coordinador")["admin_web"] = False
        p = Politica(self.cfg, "coordinador")
        self.assertEqual(p.evaluar("WebFetch", {"url": "https://x"})[:2], (PEDIR, DUENO))
        self.cfg.agente("coordinador")["permisos_extra"] = [{"herramienta": "WebSearch", "patron": "*"}]
        self.assertEqual(Politica(self.cfg, "coordinador").evaluar("WebSearch", {"query": "q"})[0], PERMITIR)

    def test_los_demas_no_cambian(self):
        self.assertEqual(self.v.evaluar("Bash", {"command": "tmux ls"})[0], PROHIBIR)
        self.assertEqual(self.v.evaluar("Read", {"file_path": self.cfg.r("credenciales", "x")})[0], PROHIBIR)

    def test_perfil_admin(self):
        p = perfiles.generar(self.cfg, "coordinador")
        self.assertEqual(p["permissions"]["deny"], [])
        self.assertEqual(p["permissions"]["defaultMode"], "dontAsk")
        self.assertEqual(perfiles.lint(p, self.cfg), [])
        pv = perfiles.generar(self.cfg, "ventas")
        self.assertEqual(pv["permissions"]["deny"], perfiles.negaciones(self.cfg))
        pv["permissions"]["deny"] = []  # un perfil de área sin negaciones sigue siendo un problema
        self.assertTrue(perfiles.lint(pv, self.cfg))


class McpPropios(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = cfg_de(datos(lambda d: d["agentes"][1].update(mcp_propios=True)), self.tmp)
        self.v = Politica(self.cfg, "ventas")

    def test_mcp_y_skills_en_su_carpeta(self):
        self.assertEqual(self.v.evaluar("mcp__context7__query-docs", {})[0], PERMITIR)
        carpeta = self.cfg.carpeta_agente("ventas")
        self.assertEqual(self.v.evaluar("Write", {"file_path": os.path.join(carpeta, ".mcp.json")})[0], PERMITIR)
        # fase 7, E6: ni siquiera con MCP propios el agente escribe sus skills (las instala el núcleo cuando el dueño aprueba una propuesta)
        self.assertEqual(self.v.evaluar("Write", {"file_path": os.path.join(carpeta, ".claude", "skills", "x", "SKILL.md")})[0], PROHIBIR)
        self.assertEqual(self.v.evaluar("Write", {"file_path": self.cfg.r("claude", "skills", "x", "SKILL.md")})[0], PROHIBIR)
        self.assertEqual(self.v.evaluar("Write", {"file_path": os.path.join(self.cfg.carpeta_agente("coordinador"), ".mcp.json")})[0], PROHIBIR)

    def test_perfil(self):
        self.assertTrue(perfiles.generar(self.cfg, "ventas").get("enableAllProjectMcpServers"))
        self.assertNotIn("enableAllProjectMcpServers", perfiles.generar(self.cfg, "auditor"))


class ArranqueSistema(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        arr = {"modo": "sistema", "usuario": "agentes", "log": "/var/log/agentes/latido.log", "marca": os.path.join(self.tmp, "pf.ok")}
        self.cfg = cfg_de(datos(lambda d: d.update(arranque=arr)), self.tmp)

    def test_plist_de_referencia(self):
        self.assertTrue(launchd.sistema(self.cfg))
        self.assertEqual(launchd.ruta_plist(self.cfg), self.cfg.r("arranque", self.cfg.etiqueta_latido + ".plist"))
        p = plistlib.loads(launchd.contenido(self.cfg).encode())
        self.assertEqual(p["UserName"], "agentes")
        self.assertEqual(p["StandardOutPath"], "/var/log/agentes/latido.log")

    def test_no_carga_ni_descarga_por_su_cuenta(self):
        with mock.patch.object(launchd, "cargado", return_value=False), mock.patch("subprocess.run") as run:
            ok, det = launchd.cargar(self.cfg)
            self.assertFalse(ok)
            self.assertTrue(det.startswith("SIGUE ROOT"))
            run.assert_not_called()
        with mock.patch.object(launchd, "cargado", return_value=True), mock.patch("subprocess.run") as run:
            self.assertFalse(launchd.descargar(self.cfg))
            run.assert_not_called()

    def test_marca_de_arranque(self):
        st = {}
        with mock.patch.object(vigias.sesion, "abrir") as abrir:
            problemas, _ = vigias.sesiones(self.cfg, st)
            self.assertEqual(problemas[0][0], "marca-arranque")
            abrir.assert_not_called()
            open(self.cfg.arranque["marca"], "w").close()
            viejo = time.time() - 10 * 60
            os.utime(self.cfg.arranque["marca"], (viejo, viejo))
            problemas, _ = vigias.sesiones(self.cfg, st)
            self.assertIn("tiene 10 min", problemas[0][1])
            abrir.assert_not_called()
            os.utime(self.cfg.arranque["marca"], None)
            with mock.patch.object(vigias.ses, "existe", return_value=True), \
                 mock.patch.object(vigias.sesion, "proceso", return_value=(123, {})):
                problemas, bien = vigias.sesiones(self.cfg, st)
            self.assertEqual(problemas, [])
            self.assertIn("marca-arranque", bien)


class CredencialStdin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = cfg_de(datos(), self.tmp)

    def test_por_stdin(self):
        valor = "x" * 40
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.stdin", io.StringIO(valor + "\n")), \
             mock.patch("sys.stdout", io.StringIO()) as out:
            os.environ.pop("ECO_AGENTE", None)
            self.assertEqual(credenciales.poner(self.cfg, "ventas", "modelo", desde_stdin=True), 0)
        self.assertEqual(credenciales.leer(self.cfg.llave_modelo("ventas")), valor)
        self.assertEqual(oct(os.stat(self.cfg.llave_modelo("ventas")).st_mode)[-3:], "600")
        self.assertNotIn(valor, out.getvalue())

    def test_un_agente_no_puede(self):
        with mock.patch.dict(os.environ, {"ECO_AGENTE": "ventas"}), mock.patch("sys.stdin", io.StringIO("y" * 40 + "\n")):
            with self.assertRaises(Negado):
                credenciales.poner(self.cfg, "ventas", "modelo", desde_stdin=True)
        self.assertEqual(credenciales.leer(self.cfg.llave_modelo("ventas")), "")

    def test_sin_stdin_sigue_pidiendo_terminal(self):
        with mock.patch("sys.stdin", io.StringIO("z" * 40)):
            with self.assertRaises(Negado):
                credenciales.poner(self.cfg, "ventas", "modelo")


class LlaveCompartida(unittest.TestCase):
    def _cargar(self, d, valores):
        tmp = tempfile.mkdtemp()
        cfg = cfg_de(d, tmp)
        for n, v in valores.items():
            credenciales._escribir(cfg.llave_modelo(n), v)
        for a in cfg.agentes:
            if a["canal"] == "telegram":
                credenciales._escribir(cfg.token_bot(a["nombre"]), "TELEGRAM_BOT_TOKEN=" + a["nombre"] * 12)
        credenciales._escribir(cfg.token_avisos(), "avisos" * 8)
        return cfg

    def test_sin_opcion_la_repetida_es_falla(self):
        cfg = self._cargar(datos(), {"coordinador": "a" * 40, "ventas": "a" * 40, "auditor": "b" * 40})
        filas, problemas = credenciales.revisar(cfg)
        self.assertIn("REPETIDA", [f[2] for f in filas])
        self.assertTrue(any("misma credencial" in x for x in problemas))

    def test_con_opcion_es_aviso(self):
        self.assertEqual(config.validar(datos(lambda d: d.update(llave_compartida=True))), [])
        self.assertIn("llave_compartida: true o false", config.validar(datos(lambda d: d.update(llave_compartida="si"))))
        cfg = self._cargar(datos(lambda d: d.update(llave_compartida=True)), {"coordinador": "a" * 40, "ventas": "a" * 40, "auditor": "a" * 40})
        filas, problemas = credenciales.revisar(cfg)
        self.assertEqual([f[2] for f in filas if f[1] == "modelo"], ["bien", "compartida", "compartida"])
        self.assertEqual(problemas, [])

    def test_con_opcion_un_bot_repetido_sigue_siendo_falla(self):
        cfg = self._cargar(datos(lambda d: d.update(llave_compartida=True)), {"coordinador": "a" * 40, "ventas": "a" * 40, "auditor": "a" * 40})
        credenciales._escribir(cfg.token_bot("ventas"), "TELEGRAM_BOT_TOKEN=" + "coordinador" * 12)
        _, problemas = credenciales.revisar(cfg)
        self.assertTrue(any("ventas (bot)" in x for x in problemas))


class AvisosYEntorno(unittest.TestCase):
    def test_avisos_sin_bot(self):
        self.assertIn("avisos.canal: telegram, coordinador o ninguno", config.validar(datos(lambda d: d.update(avisos={"canal": "otro"}))))
        d = datos(lambda d: (d.update(avisos={"canal": "ninguno"}, llave_compartida=True),
                             [a.update(canal="ninguno") for a in d["agentes"]], d.update(personas=[])))
        self.assertEqual(config.validar(d), [])
        tmp = tempfile.mkdtemp()
        cfg = cfg_de(d, tmp)
        for n in cfg.nombres():
            credenciales._escribir(cfg.llave_modelo(n), "k" * 40)
        filas, problemas = credenciales.revisar(cfg)
        self.assertEqual(problemas, [])
        self.assertNotIn("avisos", [f[0] for f in filas])
        cfg2 = cfg_de(datos(), tempfile.mkdtemp())
        self.assertIn("avisos", [f[0] for f in credenciales.revisar(cfg2)[0]])

    def test_dueno_sin_telegram(self):
        sin_bots = lambda d: ([a.update(canal="ninguno") for a in d["agentes"]], d.update(personas=[]))
        for tg in (None, 0):
            def f(d, tg=tg):
                sin_bots(d); d.update(avisos={"canal": "ninguno"})
                d["dueno"] = {"nombre": "AgentesNexo"} if tg is None else {"nombre": "AgentesNexo", "telegram_id": tg}
            d = datos(f)
            self.assertEqual(config.validar(d), [], tg)
            c = config.Cfg(d, os.path.join(tempfile.mkdtemp(), "raiz"))
            self.assertFalse(c.otros_escriben())
        # con bot de avisos (o un agente con bot) el id sigue siendo obligatorio
        self.assertIn("dueno: faltan nombre o telegram_id numérico",
                      config.validar(datos(lambda d: (sin_bots(d), d.update(dueno={"nombre": "X"})))))
        self.assertIn("dueno: faltan nombre o telegram_id numérico",
                      config.validar(datos(lambda d: (d.update(avisos={"canal": "ninguno"}), d.update(dueno={"nombre": "X", "telegram_id": 0})))))

    def test_claude_entorno(self):
        self.assertEqual(config.validar(datos(lambda d: d.update(claude_entorno={"DISABLE_UPDATES": "1"}))), [])
        for malo in ({"HOME": "/x"}, {"ECO_RAIZ": "/x"}, {"CLAUDE_CODE_OAUTH_TOKEN": "x"}, {"minusc": "1"}, {"X": 1}):
            self.assertTrue(any(x.startswith("claude_entorno") for x in config.validar(datos(lambda d: d.update(claude_entorno=malo)))), malo)


class Confianza(unittest.TestCase):
    def test_imports_del_kit_preaprobados(self):
        from eco_kit.mac import sesion
        cfg = cfg_de(datos(), tempfile.mkdtemp())
        sesion.sembrar_confianza(cfg)
        d = json.load(open(cfg.r("claude", ".claude.json")))
        for n in cfg.nombres():
            p = d["projects"][cfg.carpeta_agente(n)]
            self.assertTrue(p["hasTrustDialogAccepted"])
            self.assertTrue(p["hasClaudeMdExternalIncludesApproved"])
            self.assertTrue(p["hasClaudeMdExternalIncludesWarningShown"])


class Arreglos111(unittest.TestCase):
    def test_continue_solo_con_conversacion(self):
        from eco_kit.mac import sesion
        cfg = cfg_de(datos(), tempfile.mkdtemp())
        self.assertFalse(sesion.hay_conversacion(cfg, "ventas"))
        from eco_kit.motores import claude as motor_claude  # fase 3: la carpeta de conversaciones es del motor
        carpeta = motor_claude.dir_proyecto(cfg, "ventas")
        os.makedirs(carpeta, exist_ok=True)
        open(os.path.join(carpeta, "x.jsonl"), "w").close()
        self.assertTrue(sesion.hay_conversacion(cfg, "ventas"))

    def test_probar_respeta_config(self):
        from eco_kit.mac import probar
        d = datos(lambda d: (d.update(avisos={"canal": "ninguno"}),
                             d["agentes"][1].update(permisos_extra=[{"herramienta": "Bash", "patron": "python3 *"}])))
        cfg = cfg_de(d, tempfile.mkdtemp())
        self.assertEqual(probar.c16_avisos(cfg)[0], probar.NA)
        self.assertEqual(probar.c16_avisos(cfg, True)[0], probar.NA)
        self.assertEqual(probar.c19_permisos(cfg)[0], probar.BIEN)
        self.assertEqual(probar.c19_permisos(cfg_de(datos(), tempfile.mkdtemp()))[0], probar.BIEN)


class AbrirConMarca(unittest.TestCase):
    def test_abrir_exige_marca(self):
        from eco_kit.mac import sesion
        tmp = tempfile.mkdtemp()
        cfg = cfg_de(datos(lambda d: d.update(arranque={"marca": os.path.join(tmp, "pf.ok")})), tmp)
        credenciales._escribir(cfg.llave_modelo("ventas"), "k" * 40)
        open(cfg.perfil("ventas"), "w").write("{}")
        with mock.patch.object(sesion.sesiones, "existe", return_value=False), mock.patch.object(sesion.sesiones, "nueva") as nueva:
            ok, det = sesion.abrir(cfg, "ventas")
            self.assertFalse(ok)
            self.assertIn("marca de arranque", det)
            nueva.assert_not_called()

    def test_plan_textos(self):
        from eco_kit.instalador import plan
        src = open(plan.__file__).read()
        self.assertNotIn("no ve ni guarda credenciales", src)
        self.assertIn("llave_compartida", src)


if __name__ == "__main__":
    unittest.main()
