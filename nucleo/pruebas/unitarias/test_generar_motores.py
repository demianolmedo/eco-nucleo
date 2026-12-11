"""Pedido 2 de NexOS: `generar` deja los cuatro motores (claude, codex, antigravity y local) con las mismas reglas, las mismas
skills y el MCP "eco"; cambiar una regla y regenerar la cambia en los cuatro."""
import json, os, shutil, unittest
from base import ConRaiz, K
from eco_kit.motores import base as motores, local, antigravity

CUATRO = {"claude", "codex", "antigravity", "local"}


class Generar(ConRaiz):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))  # un kit propio de la prueba, para poder cambiarle una regla
        shutil.copytree(os.path.join(K, "plantillas"), self.cfg.r("kit", "plantillas"))
        self.n = "ventas"
        self.comun = motores.comun(self.cfg.r("kit"))

    def leer(self, *p):
        with open(self.cfg.r(*p)) as f:
            return f.read()

    def textos(self):
        """{motor: todo lo que generó, junto}."""
        rutas = motores.generar_todos(self.cfg, self.n)
        self.assertEqual(set(rutas), CUATRO)
        def todo(rs):
            partes = []
            for r in rs:
                with open(r) as f:
                    partes.append(f.read())
            return "\n".join(partes)
        return {m: todo(rs) for m, rs in rutas.items()}, rutas

    def test_la_app_no_cambia(self):
        self.assertEqual({m.NOMBRE for m in motores.generadores()}, CUATRO)
        self.assertEqual(set(motores.nombres()), {"claude", "codex"})   # los generadores no son motores de la app
        self.assertNotIn("agy", motores.juntar("BINARIOS"))

    def test_mismas_reglas_mismas_skills_y_el_mcp_eco(self):
        t, rutas = self.textos()
        sistema = self.leer("local", self.n, "sistema.md")
        for m in ("claude", "codex", "antigravity"):
            for archivo, texto in motores.comun(self.cfg.r("kit"), motores.mensajeria_de(m))["reglas"]:
                self.assertIn(texto.strip(), t[m], f"{m} no tiene la regla {archivo} completa")
        for archivo, texto in self.comun["reglas"]:
            self.assertIn(f"## {texto.splitlines()[0].lstrip('# ').strip()}", sistema, f"local no tiene la regla {archivo}")
        propias = dict(motores.comun(self.cfg.r("kit"), motores.mensajeria_de("claude"))["reglas"])
        self.assertEqual(self.leer("claude", "rules", "eco-seguridad.md"), propias["eco-seguridad.md"])
        cuenta = os.path.relpath(motores.modulo("codex").dir_cuenta(self.cfg, motores.modulo("codex").cuenta_de(self.cfg, self.n)), self.cfg.raiz)
        for sk, texto in self.comun["skills"]:
            self.assertEqual(self.leer("claude", "skills", sk, "SKILL.md"), texto)
            self.assertEqual(self.leer(cuenta, "skills", sk, "SKILL.md"), texto)
            self.assertEqual(self.leer("agentes", self.n, ".agents", "skills", sk, "SKILL.md"), texto)
            self.assertIn(f"- {sk}: ", self.leer("local", self.n, "skills.md"))
        esperado = {"command": self.cfg.r("kit", "eco"), "args": ["mcp"], "env": {"ECO_AGENTE": self.n, "ECO_RAIZ": self.cfg.raiz}}
        for ruta in (("perfiles", f"{self.n}.mcp.json"), ("agentes", self.n, ".agents", "mcp_config.json"), ("local", self.n, "mcp.json")):
            self.assertEqual(json.loads(self.leer(*ruta))["mcpServers"]["eco"], esperado, ruta)
        self.assertEqual(json.loads(self.leer(cuenta, f"agente-{self.n}.eco.json"))["mcp_servers"]["eco"], esperado)
        toml = self.leer(cuenta, f"agente-{self.n}.config.toml")
        self.assertIn("[mcp_servers.eco]", toml)
        self.assertIn(f'ECO_AGENTE = "{self.n}"', toml)
        # Codex y Antigravity comparten AGENTS.md: el mismo texto; no se escribe GEMINI.md (se sumaría)
        self.assertIn(self.cfg.r("agentes", self.n, "AGENTS.md"), rutas["codex"])
        self.assertIn(self.cfg.r("agentes", self.n, "AGENTS.md"), rutas["antigravity"])
        self.assertFalse(os.path.exists(self.cfg.r("agentes", self.n, "GEMINI.md")))
        print(f"\n  archivos por motor: " + ", ".join(f"{m} {len(r)}" for m, r in sorted(rutas.items())) +
              f" | instrucción del modelo local: {local.tokens(sistema)} tokens estimados (tope {local.tope(self.cfg)})")

    def test_cada_motor_con_su_mensajeria(self):
        """Nota de Opus al integrar 59fa5ff: el modelo local no tiene la mensajería de Claude Code. En las reglas comunes, solo
        Claude usa la suya (ListAgents y SendMessage); los demás, decirle_a del MCP "eco". Ninguno recibe las marcas
        `<!-- solo: ... -->`. (Las plantillas de rol, que Codex y Antigravity copian enteras, todavía nombran SendMessage:
        pendiente aparte, porque CLAUDE.md las importa tal cual.)"""
        t, _ = self.textos()
        ajenos = ("Claude Code", "SendMessage", "ListAgents", "cross-session-message", "eco decir")
        self.assertIn("SendMessage", t["claude"])
        for m in ("codex", "antigravity", "local"):
            for ajeno in ajenos:
                self.assertNotIn(ajeno, t[m], f"{m} recibe {ajeno}")   # ni en las reglas comunes ni en el rol
            self.assertIn("decirle_a", t[m], m)
        for m in CUATRO:
            self.assertNotIn("<!-- solo:", t[m], m)

    def test_las_variantes_de_rol_siguen_a_sus_plantillas(self):
        """Si alguien edita una línea de un rol, su variante deja de aplicarse: esta prueba lo avisa."""
        for m in (motores.MENSAJERIA_ECO,):
            for arch, cambios in motores.variantes_rol(self.cfg.r("kit"), m).items():
                lineas = self.leer("kit", "plantillas", "roles", arch).split("\n")
                for de, _a in cambios:
                    self.assertIn(de, lineas, f"{arch}: la línea de la variante ya no está en la plantilla")

    def test_claude_sigue_importando_el_rol_tal_cual(self):
        """Nota 2: lo que ve Claude no cambia. CLAUDE.md importa la plantilla de rol del kit sin tocar (también en instalaciones
        ya hechas, que conservan su CLAUDE.md) y sus reglas no traen marcas ni la variante eco."""
        from eco_kit.instalador import plan
        _ruta, txt = plan.instrucciones(self.cfg, {**self.cfg.agente(self.n), "motor": "claude"})
        self.assertEqual(txt.splitlines()[0], "@" + self.cfg.r("kit", "plantillas", "roles", "area.md"))
        for archivo, _ in self.comun["reglas"]:
            regla = self.leer("claude", "rules", archivo) if os.path.exists(self.cfg.r("claude", "rules", archivo)) else None
            if regla is None:
                motores.generar_todos(self.cfg, self.n, motores=["claude"])
                regla = self.leer("claude", "rules", archivo)
            self.assertNotIn("<!-- solo:", regla)
            self.assertNotIn("decirle_a", regla)

    def test_cambiar_una_regla_y_regenerar_la_cambia_en_los_cuatro(self):
        self.textos()
        with open(self.cfg.r("kit", "plantillas", "reglas", "eco-seguridad.md"), "a") as f:
            f.write("8. **Regla nueva de prueba 7Q3.** Nunca compartas la carpeta del equipo por enlace público.\n")
        t, _ = self.textos()
        for m in CUATRO:
            self.assertIn("Regla nueva de prueba 7Q3", t[m], m)

    def test_local_corta_y_dentro_del_tope(self):
        txt = local.sistema(self.cfg, self.n, self.cfg.r("kit"))
        self.assertLessEqual(local.tokens(txt), local.TOPE_TOKENS)
        self.cfg.d["local"] = {"tope_tokens": 60}
        with self.assertRaises(ValueError):
            local.sistema(self.cfg, self.n, self.cfg.r("kit"))
        nombres = [h["name"] for h in local.herramientas_cortas(self.cfg, self.n)]
        self.assertEqual(nombres, ["buscar", "ejecutar"])  # el modo corto del MCP

    def test_regla_compacta(self):
        r = local.regla_compacta("# Seguridad\n\n1. **La identidad la pone el sistema.** Quién escribe lo dice el canal.\n- Otra: con más.\n")
        self.assertEqual(r, "## Seguridad\n- La identidad la pone el sistema.\n- Otra: con más.")

    def test_antigravity_detectar_no_usa_la_casa_del_usuario(self):
        falso = os.path.join(self.tmp, "agy")
        with open(falso, "w") as f:
            f.write('#!/bin/sh\necho "casa=$HOME" > "$(dirname "$0")/visto"\necho "agy 1.5.16"\n')
        os.chmod(falso, 0o755)
        self.cfg.d["pruebas"] = {"agy_bin": falso}
        d = antigravity.GENERADOR.detectar(self.cfg)
        self.assertEqual((d["instalado"], d["version"]), (True, "agy 1.5.16"))
        with open(os.path.join(self.tmp, "visto")) as f:
            self.assertNotIn(os.path.expanduser("~") + "\n", f.read())
        self.assertEqual(antigravity.GENERADOR.sesion_estado(self.cfg), "sin-sesion")
