"""9-dic-2026: las pruebas no pueden mostrar avisos en la pantalla del dueño. Comprueba que la protección de base.py está
puesta y que de verdad ataja: un aviso local con la variable quitada llega al osascript falso, no al de verdad."""
import os, subprocess, unittest
import base
from base import ConRaiz, K


class SinAvisos(unittest.TestCase):
    def test_la_variable_y_el_osascript_falso_estan_puestos(self):
        self.assertEqual(os.environ.get("ECO_SIN_NOTIFICACIONES"), "1")
        donde = subprocess.run(["sh", "-c", "command -v osascript"], capture_output=True, text=True).stdout.strip()
        self.assertTrue(donde.startswith(os.path.dirname(base.TESTIGO_OSASCRIPT)), donde)

    def test_con_la_variable_no_se_llama_a_osascript(self):
        from eco_kit.mac import notificar
        notificar.notificar("ventas", "autorizar")
        self.assertEqual(base.osascript_llamado(), "")

    def test_si_algo_saltea_la_variable_lo_ataja_el_falso(self):
        from eco_kit.mac import notificar
        guardada = os.environ.pop("ECO_SIN_NOTIFICACIONES")
        try:
            notificar.notificar("ventas", "autorizar")
        finally:
            os.environ["ECO_SIN_NOTIFICACIONES"] = guardada
        llamado = base.osascript_llamado()
        os.remove(base.TESTIGO_OSASCRIPT)
        print("\n  osascript falso recibió ->", llamado.strip())
        self.assertIn("display notification", llamado)


class EcoHeredaLaVariable(ConRaiz):
    def test_un_eco_lanzado_por_una_prueba_no_avisa(self):
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz}   # como lo hacen las pruebas: copian os.environ
        r = subprocess.run([os.path.join(K, "eco"), "avisar", "--prueba"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(base.osascript_llamado(), "", r.stdout + r.stderr)


class LosEntornosArmadosDesdeCero(ConRaiz):
    """El turno de Codex, la sesión de Claude y el latido arman su entorno desde cero: la variable tiene que pasar igual
    (por eso se escapaba el aviso de test_codex, con el texto que vio el dueño)."""
    def test_pasa_la_variable(self):
        from eco_kit.motores import codex
        from eco_kit.mac import launchd
        from eco_kit.comun import config
        self.assertEqual(config.sin_avisos(self.cfg), {"ECO_SIN_NOTIFICACIONES": "1"})
        self.assertEqual(codex.entorno_turno(self.cfg, "ventas").get("ECO_SIN_NOTIFICACIONES"), "1")
        self.assertIn("ECO_SIN_NOTIFICACIONES", launchd.contenido(self.cfg) if isinstance(launchd.contenido(self.cfg), str) else str(launchd.contenido(self.cfg)))
        guardada = os.environ.pop("ECO_PRUEBAS_SIN_AVISOS")
        try:
            # la prueba diaria de una instalación real corre con ECO_SIN_NOTIFICACIONES: eso NO viaja a las sesiones (app-pruebas)
            self.assertEqual(os.environ.get("ECO_SIN_NOTIFICACIONES"), "1")
            self.assertEqual(config.sin_avisos(self.cfg), {})
            self.assertNotIn("ECO_SIN_NOTIFICACIONES", codex.entorno_turno(self.cfg, "ventas"))
            self.cfg.d["pruebas"] = {"sin_notificaciones": True}                      # la e2e: por la configuración
            self.assertEqual(config.sin_avisos(self.cfg), {"ECO_SIN_NOTIFICACIONES": "1"})
        finally:
            os.environ["ECO_PRUEBAS_SIN_AVISOS"] = guardada
