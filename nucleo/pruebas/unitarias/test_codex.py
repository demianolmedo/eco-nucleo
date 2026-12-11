"""Fase 8: el adaptador de Codex (motores/codex.py) contra codex-falso. Sin tokens."""
import copy, json, os, re, subprocess, time, unittest
from base import ConRaiz, EJ, K
from eco_kit.comun import config, perfiles, avisar
from eco_kit.motores import base, codex
from eco_kit.mac import sesion, decir, despiertos, credenciales


def datos(cambiar=None):
    d = copy.deepcopy(EJ)
    d.update(esquema=2, credenciales_en="archivo", despiertos_max=3, avisos={"canal": "ninguno"},
             pruebas={"codex_bin": os.path.join(K, "pruebas", "codex-falso"), "claude_bin": os.path.join(K, "pruebas", "claude-falso"),
                      "misma_llave": True, "sin_puente": True})
    d["agentes"][1].update(motor="codex", canal="ninguno", nivel="libre")
    d["personas"] = [p for p in d["personas"] if p["agente"] != "ventas"]
    if cambiar:
        cambiar(d)
    return d


class ConCodex(ConRaiz):
    cambiar = None

    def setUp(self):
        super().setUp()
        d = datos(self.cambiar)
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        for n in self.cfg.nombres():
            open(self.cfg.perfil(n), "w").write(json.dumps(perfiles.generar(self.cfg, n)))
        avisar.enviar = lambda cfg, t, **kw: True
        os.environ["ECO_SIN_NOTIFICACIONES"] = "1"

    def esperar(self, cond, s=30):
        limite = time.time() + s
        while time.time() < limite:
            if cond():
                return True
            time.sleep(0.2)
        return False

    def sesiones_codex(self):
        d = os.path.join(codex.dir_cuenta(self.cfg, "principal"), "sessions")
        return [json.loads(l) for a in sorted(os.listdir(d)) for l in open(os.path.join(d, a))] if os.path.isdir(d) else []


class Adaptador(ConCodex):
    def test_contrato_y_capacidades(self):
        m = base.de(self.cfg, "ventas")
        self.assertIs(m, codex.MOTOR)
        self.assertEqual(m.capacidades(), {"canal_oficial": False, "hooks": True, "mcp": True, "sesion_viva": False})
        self.assertEqual(m.detectar(self.cfg)["version"], "falso")
        orden, entorno = codex.orden_login(self.cfg, "principal")   # NexOS 10g: iniciar_sesion la lanza; aquí solo se mira la orden
        self.assertEqual((orden[1:], entorno["CODEX_HOME"]), (["login", "--device-auth"], codex.dir_cuenta(self.cfg, "principal")))
        self.assertTrue(callable(m.estado_inicio))
        self.assertEqual(self.cfg.memoria("ventas"), base.memoria_comun(self.cfg, "ventas"))

    def test_perfil_hook_sandbox_y_carpeta_de_cuenta(self):
        codex.escribir_perfil(self.cfg, "ventas")
        d = codex.dir_cuenta(self.cfg, "principal")
        self.assertEqual(oct(os.stat(d).st_mode & 0o777), "0o700")
        toml = open(os.path.join(d, "agente-ventas.config.toml")).read()
        self.assertIn('[mcp_servers.eco]', toml)
        self.assertIn('ECO_AGENTE = "ventas"', toml)
        self.assertIn("permiso evaluar --motor codex", toml)
        p = json.load(open(os.path.join(d, "agente-ventas.eco.json")))
        self.assertEqual(p["sandbox"], "workspace-write")
        self.assertEqual(codex.lint(p, self.cfg), [])
        for nivel, caja in (("lee", "read-only"), ("pide", "workspace-write"), ("libre", "workspace-write")):
            self.cfg.agente("ventas")["nivel"] = nivel
            self.assertEqual(codex.perfil(self.cfg, "ventas")["sandbox"], caja)

    def test_orden_sin_shell_y_llave_solo_por_entorno(self):
        d = datos(lambda d: [d.update(cuentas=[{"id": "api", "tipo": "clave-openai", "etiqueta": "Clave"}]),
                             d["agentes"][1].update(respaldo=[{"cuenta": "api", "modelo": "gpt-5-mini"}])])
        cfg = config.Cfg(d, self.cfg.raiz)
        clave = "-".join(("sk", "prueba", os.urandom(8).hex()))
        credenciales.guardar_de_cuenta(cfg, "api", clave)
        orden = codex.orden_turno(cfg, "ventas")
        self.assertIsInstance(orden, list)
        self.assertNotIn(clave, " ".join(orden))
        self.assertEqual(orden[orden.index("-m") + 1], "gpt-5-mini")
        self.assertIn("--dangerously-bypass-hook-trust", orden)
        self.assertEqual(codex.entorno_turno(cfg, "ventas")["CODEX_API_KEY"], clave)
        self.assertEqual(codex.entorno_turno(cfg, "ventas")["CODEX_HOME"], codex.dir_cuenta(cfg, "api"))
        self.assertNotIn("CODEX_API_KEY", codex.entorno_turno(self.cfg, "ventas"))  # una suscripción no lleva clave


class Turnos(ConCodex):
    def test_un_turno_por_mensaje_y_resume_en_el_mismo_hilo(self):
        self.assertTrue(sesion.abrir(self.cfg, "ventas")[0])
        self.assertTrue(sesion.abierta(self.cfg, "ventas"))
        self.assertEqual(sesion.estado(self.cfg, "ventas"), "libre")
        estado, _ = decir.decir(self.cfg, "ventas", "hola, ¿estás?", "coordinador")
        self.assertEqual(estado, "entregado")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        self.assertEqual(codex.MOTOR.ultimo_texto(self.cfg, "ventas"), "recibido")
        hilo = codex._leer(self.cfg, "ventas")["thread_id"]
        decir.decir(self.cfg, "ventas", "segundo mensaje", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        codex.MOTOR.actualizar(self.cfg, "ventas")
        self.assertEqual(codex._leer(self.cfg, "ventas")["thread_id"], hilo)          # resume: el mismo hilo
        usuarios = [x["texto"] for x in self.sesiones_codex() if x["rol"] == "user"]
        self.assertEqual(len(usuarios), 2)
        self.assertIn("Te despertaron", usuarios[0])                                 # el primero lleva su handoff
        self.assertNotIn("Te despertaron", usuarios[1])
        self.assertGreater(codex.MOTOR.uso(self.cfg, "ventas").get("input_tokens", 0), 0)

    def test_un_turno_a_la_vez_y_lo_demas_espera_en_la_cola(self):
        sesion.abrir(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", "CUELGATE", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "ocupado", 5))
        estado, _ = decir.decir(self.cfg, "ventas", "otro mensaje", "coordinador", espera_s=2)
        self.assertEqual(estado, "en cola")
        codex.MOTOR.interrumpir(self.cfg, "ventas", "")

    def test_el_hook_niega_lo_prohibido_y_deja_el_pedido(self):
        sesion.abrir(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", "EJECUTA: tmux ls", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        self.assertIn("NEGADO: Prohibido para todos", codex.MOTOR.ultimo_texto(self.cfg, "ventas"))
        decir.decir(self.cfg, "ventas", "EJECUTA: python3 /opt/informes/x.py", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        self.assertIn("Pedido P-1", codex.MOTOR.ultimo_texto(self.cfg, "ventas"))
        ped = json.load(open(self.cfg.r("registro", "permisos.json")))["pedidos"]
        self.assertEqual(ped["P-1"]["agente"], "ventas")
        decir.decir(self.cfg, "ventas", "EJECUTA: ls", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        self.assertIn("SALIDA(0)", codex.MOTOR.ultimo_texto(self.cfg, "ventas"))  # lo permitido pasa (sin salida del hook)

    def test_sin_cupo(self):
        sesion.abrir(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", "SINCUPO", "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "sin-cupo"))
        self.assertEqual(codex.MOTOR.estado(self.cfg, "ventas"), "sin-cupo")

    def test_duerme_con_handoff_y_despierta(self):
        sesion.abrir(self.cfg, "ventas")
        ok, det = despiertos.dormir(self.cfg, "ventas", espera_s=20)
        self.assertTrue(ok, det)
        self.assertFalse(sesion.abierta(self.cfg, "ventas"))
        self.assertEqual(despiertos.estado_de(self.cfg, "ventas"), "dormido")
        estado, _ = decir.decir(self.cfg, "ventas", "te necesito", "coordinador")  # un mensaje lo despierta
        self.assertEqual(estado, "entregado")
        self.assertTrue(sesion.abierta(self.cfg, "ventas"))

    def test_una_llamada_mcp_desde_codex(self):
        sesion.abrir(self.cfg, "ventas")
        decir.decir(self.cfg, "ventas", 'MCP: anotar {"titulo": "Cliente Acme", "texto": "Paga a 30 días"}', "coordinador")
        self.assertTrue(self.esperar(lambda: sesion.estado(self.cfg, "ventas") == "libre"))
        self.assertIn('"nueva": true', codex.MOTOR.ultimo_texto(self.cfg, "ventas"))
        self.assertTrue(os.path.exists(os.path.join(self.cfg.memoria("ventas"), "cliente-acme.md")))


class Instrucciones(ConCodex):
    def test_agents_md_con_rol_ficha_y_memoria(self):
        from eco_kit.instalador import plan
        ruta, txt = plan.instrucciones(self.cfg, self.cfg.agente("ventas"))
        self.assertEqual(ruta, "agentes/ventas/AGENTS.md")
        self.assertIn("Quién eres", txt)
        self.assertIn(self.cfg.memoria("ventas"), txt)
        self.assertNotIn("@/", txt)  # Codex no importa archivos: el rol va copiado adentro

    def test_solo_el_adaptador_nombra_a_codex(self):
        """Criterio 7: `codex`, `AGENTS.md` y `CODEX_HOME` solo en motores/codex.py. Pedido 2 de NexOS: AGENTS.md es el estándar
        agents.md y Antigravity también lo lee, así que motores/antigravity.py puede nombrar ese archivo (no `codex` ni CODEX_HOME)."""
        r = subprocess.run(["grep", "-rnE", r"codex|AGENTS\.md|CODEX_HOME", os.path.join(K, "eco_kit"), "--include=*.py"], capture_output=True, text=True)
        agy = os.path.join(K, "eco_kit", "motores", "antigravity.py")
        fuera = [l for l in r.stdout.splitlines() if not l.startswith(os.path.join(K, "eco_kit", "motores", "codex.py"))
                 and not (l.startswith(agy) and not re.search(r"codex|CODEX_HOME", l, re.I))]
        self.assertEqual(fuera, [])


if __name__ == "__main__":
    unittest.main()
