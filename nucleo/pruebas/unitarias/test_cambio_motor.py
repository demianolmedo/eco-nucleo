"""Fase 8: un agente pasa de Claude Code a Codex y vuelve, por el plan de siempre. Mismo rol y misma memoria; al despertar en
el motor nuevo, su handoff va como primer mensaje."""
import copy, json, os, time, unittest
from servicio_base import ConServicio, K
from eco_kit.comun import config, avisar
from eco_kit.motores import codex
from eco_kit.mac import sesion, decir
from eco_kit.instalador import plan as planes


class CambioDeMotor(ConServicio):
    extra = {**ConServicio.extra, "esquema": 2, "credenciales_en": "archivo", "avisos": {"canal": "ninguno"}}

    def setUp(self):
        super().setUp()
        self.cfg.d["pruebas"]["codex_bin"] = os.path.join(K, "pruebas", "codex-falso")
        json.dump(self.cfg.d, open(self.cfg.r("config.json"), "w"))
        os.rmdir(self.cfg.r("kit"))
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño para el cambio de motor en una raíz temporal.\n")
        avisar.enviar = lambda cfg, t, **kw: True

    def cfg_actual(self):
        return config.cargar(self.cfg.raiz)

    def test_claude_a_codex_y_vuelta_con_la_memoria_intacta(self):
        mem = self.cfg.memoria("ventas")
        open(os.path.join(mem, "cliente_acme.md"), "w").write("---\nname: cliente_acme\n---\n# Acme\nPaga a 30 días.\n")
        handoff = open(os.path.join(mem, "handoff_latest.md")).read()
        antes = {f: open(os.path.join(mem, f)).read() for f in os.listdir(mem)}

        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"motor": "codex"})
        self.assertEqual(st, 202, c)
        acciones = [a["que"] for a in c["plan"]["acciones"]]
        self.assertIn("agentes/ventas/AGENTS.md", acciones)          # el plan genera las instrucciones del motor nuevo
        cfg = self.cfg_actual()
        self.assertEqual(cfg.agente("ventas")["motor"], "codex")
        self.assertEqual(cfg.memoria("ventas"), mem)                   # la misma carpeta de memoria
        sesion.abrir(cfg, "ventas")
        decir.decir(cfg, "ventas", "¿en qué quedamos?", "coordinador")
        limite = time.time() + 20
        while time.time() < limite and sesion.estado(cfg, "ventas") != "libre":
            time.sleep(0.2)
        primero = [json.loads(l) for a in sorted(os.listdir(os.path.join(codex.dir_cuenta(cfg, "principal"), "sessions")))
                   for l in open(os.path.join(codex.dir_cuenta(cfg, "principal"), "sessions", a))][0]["texto"]
        self.assertIn("Te despertaron", primero)                       # el handoff va primero
        self.assertIn(handoff.strip().splitlines()[-1], primero)

        st, c, _ = self.pedir("PUT", "/v1/agentes/ventas/ficha", {"motor": "claude"})
        self.assertEqual(st, 202, c)
        self.assertIn("agentes/ventas/CLAUDE.md", [a["que"] for a in c["plan"]["acciones"]])
        cfg = self.cfg_actual()
        self.assertEqual(cfg.memoria("ventas"), mem)
        despues = {f: open(os.path.join(mem, f)).read() for f in os.listdir(mem)}
        print(f"\n  memoria de ventas: {sorted(antes)} -> {sorted(despues)}; igual: {antes == despues}")
        self.assertEqual(antes, despues)


if __name__ == "__main__":
    unittest.main()
