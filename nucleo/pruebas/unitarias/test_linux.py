"""Pedido 1 de NexOS: la capa Linux del núcleo. Corre en Mac (con dobles: ES_LINUX parchado, systemctl/notify-send/secret-tool
falsos) y en Linux de verdad. Nunca toca el systemd ni el ~/.config del usuario: XDG_CONFIG_HOME y XDG_DATA_HOME van a la
carpeta temporal de la prueba."""
import os, subprocess, sys, types, unittest
from unittest import mock
from base import ConRaiz
from eco_kit import plataforma
from eco_kit.linux import rutas, systemd, notificar, llavero


class ConXdg(ConRaiz):
    def setUp(self):
        super().setUp()
        self.xdg = {"XDG_CONFIG_HOME": os.path.join(self.tmp, "xdg-config"), "XDG_DATA_HOME": os.path.join(self.tmp, "xdg-datos")}
        self._env = mock.patch.dict(os.environ, self.xdg)
        self._env.start()
        self.addCleanup(self._env.stop)


class Plataforma(unittest.TestCase):
    def test_linux_elige_lo_suyo_y_cae_en_mac(self):
        with mock.patch.object(plataforma, "ES_WINDOWS", False), mock.patch.object(plataforma, "ES_LINUX", True):
            self.assertEqual(plataforma.nombre(), "linux")
            self.assertEqual(plataforma.modulo("rutas").__name__, "eco_kit.linux.rutas")
            self.assertEqual(plataforma.modulo("notificar").__name__, "eco_kit.linux.notificar")
            self.assertEqual(plataforma.modulo("llavero").__name__, "eco_kit.linux.llavero")
            self.assertEqual(plataforma.modulo("sesion").__name__, "eco_kit.mac.sesion")          # POSIX: la de Mac
            self.assertEqual(plataforma.modulo("despiertos").__name__, "eco_kit.mac.despiertos")
            self.assertEqual(plataforma.arranque().__name__, "eco_kit.linux.systemd")

    def test_mac_y_windows_no_cambian(self):
        with mock.patch.object(plataforma, "ES_WINDOWS", False), mock.patch.object(plataforma, "ES_LINUX", False):
            self.assertEqual(plataforma.nombre(), "mac")
            self.assertEqual(plataforma.arranque().__name__, "eco_kit.mac.launchd")
            self.assertEqual(plataforma.modulo("notificar").__name__, "eco_kit.mac.notificar")
        with mock.patch.object(plataforma, "ES_WINDOWS", True), mock.patch.object(plataforma, "ES_LINUX", False):
            self.assertEqual(plataforma.nombre(), "win")
            self.assertEqual(plataforma.arranque().__name__, "eco_kit.win.arranque")

    def test_la_plataforma_real(self):
        self.assertEqual(plataforma.nombre(), {"darwin": "mac", "win32": "win"}.get(sys.platform, "linux"))


class ProgramasDelSistema(ConRaiz):
    """NexOS, tanda 2 (captura 15): el servicio del núcleo corre con un PATH de systemd sin /run/current-system/sw/bin, no
    encontraba ningún motor y la app decía "Sin conexión con el motor". En Linux los motores se buscan también ahí."""
    def _programa(self, carpeta, nombre):
        os.makedirs(carpeta, exist_ok=True)
        b = os.path.join(carpeta, nombre)
        with open(b, "w") as f:
            f.write("#!/bin/sh\necho 9.9.9\n")
        os.chmod(b, 0o755)
        return b

    def test_buscar_en_las_carpetas_del_sistema(self):
        sis = os.path.join(self.tmp, "sw-bin")
        b = self._programa(sis, "motor-de-prueba")
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}), mock.patch.object(rutas, "bin_sistema", lambda: [sis]):
            with mock.patch.object(plataforma, "ES_LINUX", True):
                self.assertEqual(plataforma.buscar("motor-de-prueba"), b)
                self.assertEqual(plataforma.path_programas().split(os.pathsep)[-1], sis)
            with mock.patch.object(plataforma, "ES_LINUX", False):       # en Mac y Windows, el PATH de siempre
                self.assertIsNone(plataforma.buscar("motor-de-prueba"))
                self.assertEqual(plataforma.path_programas(), "/usr/bin:/bin")

    def test_ollama_cuenta_como_motor_para_la_salud(self):
        from eco_kit.servicio import datos
        from eco_kit.motores import base as motores
        sis = os.path.join(self.tmp, "sw-bin")
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}), mock.patch.object(rutas, "bin_sistema", lambda: [sis]), \
                mock.patch.object(plataforma, "ES_LINUX", True), mock.patch.object(motores, "todos", lambda: []):
            self.assertEqual(datos.estado(self.cfg, "x")["salud"], "sin-motor")
            self._programa(sis, "ollama")
            self.assertNotEqual(datos.estado(self.cfg, "x")["salud"], "sin-motor")   # "detenido" o "ok": los agentes de prueba no tienen sesión


class Rutas(unittest.TestCase):
    def test_xdg(self):
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/x/datos", "XDG_CONFIG_HOME": "/x/conf"}):
            self.assertEqual(rutas.raiz_por_defecto("acme"), "/x/datos/AgentesNexo/acme")
            self.assertEqual(rutas.unidades(), "/x/conf/systemd/user")

    def test_xdg_relativa_no_vale(self):
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "relativa", "XDG_CONFIG_HOME": ""}):
            self.assertEqual(rutas.carpeta_usuario(), os.path.join(rutas.casa(), ".local", "share", "AgentesNexo"))
            self.assertEqual(rutas.unidades(), os.path.join(rutas.casa(), ".config", "systemd", "user"))


class Aislamiento(ConXdg):
    def test_carpeta_del_usuario_en_700(self):
        from eco_kit.comun import aislamiento
        with mock.patch.object(plataforma, "ES_WINDOWS", False), mock.patch.object(plataforma, "ES_LINUX", True):
            self.assertEqual(aislamiento.carpeta_usuario(), os.path.join(self.xdg["XDG_DATA_HOME"], "AgentesNexo"))
            c = aislamiento.crear_carpeta_usuario()
        self.assertEqual(os.stat(c).st_mode & 0o777, 0o700)


class Systemd(ConXdg):
    def test_unidades(self):
        s = systemd.contenido(self.cfg)
        self.assertIn("[Service]", s)
        self.assertIn("Type=oneshot", s)
        self.assertIn(f'ExecStart="{self.cfg.r("kit", "eco")}" latido', s)
        self.assertIn(f'Environment="ECO_RAIZ={self.cfg.raiz}"', s)
        self.assertIn(f"WorkingDirectory={self.cfg.raiz}\n", s)  # sin comillas: systemd-analyze verify las rechaza
        self.assertIn("NoNewPrivileges=yes", s)
        t = systemd.contenido_temporizador(self.cfg)
        self.assertIn("OnUnitActiveSec=60s", t)
        self.assertIn(f"Unit={self.cfg.etiqueta_latido}.service", t)
        self.assertIn("WantedBy=timers.target", t)
        self.assertEqual(systemd.ruta_plist(self.cfg), os.path.join(self.xdg["XDG_CONFIG_HOME"], "systemd", "user", self.cfg.etiqueta_latido + ".service"))

    def test_escapar(self):
        self.assertEqual(systemd._escapar('a "b" 100% c\\d'), '"a \\"b\\" 100%% c\\\\d"')
        self.assertEqual(systemd._ruta_cruda("/x/mi equipo 100%"), "/x/mi equipo 100%%")
        with self.assertRaises(ValueError):
            systemd._ruta_cruda("/x/a\nb")

    def test_cargar_y_descargar_con_systemctl_falso(self):
        ordenes = []

        def correr(args, **kw):
            ordenes.append(args)
            return types.SimpleNamespace(returncode=0 if args[2] != "is-active" else 3, stdout="", stderr="")
        with mock.patch("subprocess.run", side_effect=correr):
            ok, det = systemd.cargar(self.cfg)
            self.assertTrue(ok, det)
            self.assertTrue(os.path.exists(systemd.ruta_plist(self.cfg)))
            self.assertTrue(os.path.exists(systemd.ruta_temporizador(self.cfg)))
            self.assertIn(["systemctl", "--user", "enable", "--now", self.cfg.etiqueta_latido + ".timer"], ordenes)
            self.assertTrue(systemd.descargar(self.cfg))
        self.assertFalse(os.path.exists(systemd.ruta_temporizador(self.cfg)))
        self.assertIn(["systemctl", "--user", "disable", "--now", self.cfg.etiqueta_latido + ".timer"], ordenes)
        self.assertTrue(all(o[:2] == ["systemctl", "--user"] for o in ordenes))  # nunca el systemd del sistema

    def test_sistema_pide_linger_a_root(self):
        with mock.patch.object(self.cfg, "arranque", {"modo": "sistema", "usuario": "ana"}):
            self.assertIn("loginctl enable-linger ana", systemd.instrucciones_root(self.cfg))
            self.assertTrue(systemd.sistema(self.cfg))


class Notificar(unittest.TestCase):
    def test_sin_notify_send(self):
        with mock.patch("shutil.which", return_value=None):
            self.assertFalse(notificar.notificar("t", "x"))

    def test_con_notify_send_sin_shell(self):
        with mock.patch("shutil.which", return_value="/bin/notify-send"), \
             mock.patch("subprocess.run", return_value=types.SimpleNamespace(returncode=0)) as r:
            self.assertTrue(notificar.notificar("-titulo", "uno\ndos"))
        self.assertEqual(r.call_args[0][0], ["/bin/notify-send", "--app-name=AgentesNexo", "--", "-titulo", "uno dos"])


class Credenciales(ConRaiz):
    extra = {"credenciales_en": "llavero"}

    def test_sin_secret_service_va_al_archivo_600(self):
        from eco_kit.mac import credenciales
        with mock.patch.object(plataforma, "ES_WINDOWS", False), mock.patch.object(plataforma, "ES_LINUX", True), \
             mock.patch("shutil.which", return_value=None):
            self.assertFalse(credenciales.en_llavero(self.cfg, "modelo"))
            credenciales.guardar(self.cfg, "ventas", "modelo", "sk-prueba-linux-1234567890")
            self.assertEqual(credenciales.leer_de(self.cfg, "ventas", "modelo"), "sk-prueba-linux-1234567890")
        ruta, _ = credenciales.destino(self.cfg, "ventas", "modelo")
        self.assertEqual(os.stat(ruta).st_mode & 0o777, 0o600)

    def test_secret_tool_recibe_el_valor_por_stdin(self):
        llamadas = []

        def correr(args, **kw):
            llamadas.append((args, kw.get("input")))
            return types.SimpleNamespace(returncode=0, stdout="sk-secreto" if args[1] == "lookup" else "", stderr="")
        with mock.patch("shutil.which", return_value="/bin/secret-tool"), mock.patch("subprocess.run", side_effect=correr):
            self.assertTrue(llavero.disponible(self.cfg))
            self.assertTrue(llavero.guardar(self.cfg, "ventas", "modelo", "sk-secreto"))
        store = next(c for c in llamadas if c[0][1] == "store")
        self.assertEqual(store[1], "sk-secreto")
        self.assertTrue(all("sk-secreto" not in " ".join(a) for a, _ in llamadas))  # E3: nunca en argv

    def test_pruebas_pueden_apagar_el_secret_service(self):
        self.cfg.d.setdefault("pruebas", {})["llavero_linux"] = False
        self.assertFalse(llavero.disponible(self.cfg))


@unittest.skipUnless(sys.platform.startswith("linux"), "solo en Linux")
class EnLinuxDeVerdad(ConXdg):
    def test_memoria(self):
        from eco_kit.comun import asistente
        self.assertGreater(asistente.memoria_gb() or 0, 0)

    def test_plataforma(self):
        self.assertTrue(plataforma.ES_LINUX)
        self.assertEqual(plataforma.arranque().__name__, "eco_kit.linux.systemd")
