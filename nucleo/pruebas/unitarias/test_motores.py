"""Fase 3: contrato de motor (PLAN 2.3) e interfaz de sesiones. Nadie fuera de motores/claude.py conoce al motor."""
import os, re, subprocess, unittest
from base import ConRaiz, K
from eco_kit.motores import base
from eco_kit.comun import sesiones

CONTRATO = ("detectar", "instalar", "sesion_estado", "iniciar_sesion", "generar", "abrir", "cerrar", "estado", "entregar", "uso", "capacidades")


class Contrato(ConRaiz):
    def test_el_adaptador_cumple_el_contrato(self):
        self.assertEqual(base.nombres(), ["claude", "codex"])  # fase 8: Codex tiene su adaptador
        self.assertEqual(base.por_defecto(), "claude")
        m = base.de(self.cfg, "ventas")
        for op in CONTRATO:
            self.assertTrue(callable(getattr(m, op, None)), op)
            self.assertIsNot(getattr(type(m), op), getattr(base.Motor, op, None) if op not in ("estado", "uso") else None, op)
        self.assertEqual(set(m.capacidades()), {"canal_oficial", "hooks", "mcp", "sesion_viva"})
        self.assertEqual(m.estado(self.cfg, "ventas"), "caido")  # sin sesión
        self.assertEqual(set(base.A_CONTRATO.values()) <= set(base.ESTADOS), True)

    def test_generar_e_instalar_no_tocan_nada(self):
        m = base.de(self.cfg, "ventas")
        g = m.generar(self.cfg, "ventas")
        self.assertEqual(g["perfil"]["permissions"]["defaultMode"], "dontAsk")
        pasos = m.instalar("2.1.329")
        self.assertEqual([p["paso"] for p in pasos], [1, 2, 3])
        with self.assertRaises(ValueError):
            m.instalar("2.1; rm -rf /")

    def test_solo_el_adaptador_nombra_al_motor(self):
        """Criterio 5: el binario, CLAUDE.md y .claude/ solo se nombran en motores/claude.py; tmux, solo en comun/sesiones_tmux.py."""
        r = subprocess.run(["grep", "-rnE", r"claude|CLAUDE\.md|\.claude/", os.path.join(K, "eco_kit"), "--include=*.py"], capture_output=True, text=True)
        fuera = [l for l in r.stdout.splitlines() if not l.startswith(os.path.join(K, "eco_kit", "motores", "claude.py"))]
        self.assertEqual(fuera, [])
        r = subprocess.run(["grep", "-rn", "tmux", os.path.join(K, "eco_kit"), "--include=*.py"], capture_output=True, text=True)
        fuera = [l for l in r.stdout.splitlines() if not l.startswith(os.path.join(K, "eco_kit", "comun", "sesiones_tmux.py"))]
        self.assertEqual(fuera, [])


class Sesiones(ConRaiz):
    def test_interfaz(self):
        for op in ("nueva", "existe", "matar", "capturar", "pegar", "teclas", "lista"):
            self.assertTrue(callable(getattr(sesiones, op)), op)
        self.assertEqual(sesiones.implementaciones(), ["anfitrion", "apedido", "tmux"])  # NexOS pedido 6: apedido, solo si se pide
        self.assertIn("tmux", sesiones.binarios())          # se prohíben los de todas las implementaciones
        self.assertIn("eco-anfitrion", sesiones.binarios())
        with self.assertRaises(TypeError):
            sesiones.nueva(self.cfg, "eco-x", "texto de shell")

    def test_sesion_real_con_lista_de_argumentos(self):
        ok, det = sesiones.nueva(self.cfg, "eco-prueba", ["/bin/sh", "-c", "echo 'hola; mundo' && sleep 30"])
        try:
            self.assertTrue(ok, det)
            self.assertIn("eco-prueba", sesiones.lista(self.cfg))
            import time
            time.sleep(0.5)
            self.assertIn("hola; mundo", sesiones.capturar(self.cfg, "eco-prueba"))
            self.assertTrue(sesiones.teclas(self.cfg, "eco-prueba", "ctrl-c"))
        finally:
            sesiones.matar(self.cfg, "eco-prueba")
            sesiones.apagar(self.cfg)
        self.assertFalse(sesiones.existe(self.cfg, "eco-prueba"))


if __name__ == "__main__":
    unittest.main()
