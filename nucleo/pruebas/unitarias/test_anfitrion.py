"""Fase 4: el anfitrión de sesiones (anfitrion/, Rust) y su cliente (comun/sesiones_anfitrion.py). Sin motor: /bin/sh y
claude-falso. Las pruebas de interfaz corren contra las dos implementaciones (anfitrión y la de respaldo) con el mismo resultado."""
import json, os, socket, stat, subprocess, tempfile, time, unittest
from base import ConRaiz, K
from eco_kit.comun import sesiones, sesiones_anfitrion as anf, sesiones_tmux as respaldo

BIN = anf.binario()


@unittest.skipUnless(BIN, "falta compilar el anfitrión (cargo build --release en anfitrion/)")
class Protocolo(ConRaiz):
    def tearDown(self):
        anf.apagar(self.cfg)
        super().tearDown()

    def pedir(self, d):
        return anf.pedir(self.cfg, d)

    def test_salud_y_conducto_solo_del_usuario(self):
        r = self.pedir({"pedido": "salud"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["protocolo"], 1)
        c = anf.conducto(self.cfg)
        self.assertEqual(stat.S_IMODE(os.stat(c).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(c)).st_mode), 0o700)
        self.assertEqual(os.stat(c).st_uid, os.getuid())

    def test_no_arranca_con_la_carpeta_abierta(self):
        d = tempfile.mkdtemp()
        os.chmod(d, 0o755)
        r = subprocess.run([BIN, "--conducto", os.path.join(d, "x.sock")], capture_output=True, text=True, timeout=10)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("700", r.stderr)

    def test_pedido_invalido_no_repite_lo_recibido(self):
        s = socket.socket(socket.AF_UNIX)
        anf.pedir(self.cfg, {"pedido": "salud"})
        s.connect(anf.conducto(self.cfg))
        dato = "-".join(("valor", "de", "prueba", "123"))  # texto de prueba armado por partes (no es una llave)
        s.sendall(json.dumps({"pedido": "nueva", "nombre": "x", "orden": ["/bin/sh"], "campo_extra": dato}).encode() + b"\n")
        r = s.recv(4096).decode()
        s.close()
        self.assertIn('"ok":false', r)
        self.assertNotIn(dato, r)

    def test_linea_gigante_rechazada(self):
        anf.pedir(self.cfg, {"pedido": "salud"})
        s = socket.socket(socket.AF_UNIX)
        s.connect(anf.conducto(self.cfg))
        s.sendall(b'{"pedido":"pegar","nombre":"x","texto":"' + b"a" * (1024 * 1024 + 10) + b'"}\n')
        r = s.recv(4096).decode()
        s.close()
        self.assertIn("demasiado grande", r)

    def test_entorno_y_tecleo_no_quedan_en_el_registro(self):
        secreto = "llave-de-prueba-" + os.urandom(6).hex()
        os.environ["ECO_PRUEBA_SECRETO"] = secreto
        try:
            ok, det = anf.nueva(self.cfg, "eco-x", ["/bin/sh", "-c", "sleep 30"])
            self.assertTrue(ok, det)
            anf.pegar(self.cfg, "eco-x", secreto)
        finally:
            os.environ.pop("ECO_PRUEBA_SECRETO", None)
        anf.matar(self.cfg, "eco-x")
        self.assertNotIn(secreto, open(self.cfg.r("registro", "anfitrion.log")).read())

    def test_se_cierra_solo_si_le_borran_el_conducto(self):
        pid = self.pedir({"pedido": "salud"})["pid"]
        os.remove(anf.conducto(self.cfg))
        def vivo():  # un proceso que terminó puede quedar como zombi del que lo lanzó: eso no cuenta como vivo
            st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
            return bool(st) and not st.startswith("Z")
        limite = time.time() + 30
        while time.time() < limite and vivo():
            time.sleep(0.5)
        self.assertFalse(vivo())

    def test_sin_red(self):
        p = self.pedir({"pedido": "salud"})["pid"]
        r = subprocess.run(["lsof", "-nP", "-a", "-p", str(p), "-i"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "")


class Interfaz:
    """Las mismas pruebas para las dos implementaciones de comun/sesiones.py."""
    IMPL = None

    def setUp(self):
        super().setUp()
        self.antes = sesiones._impl
        sesiones._impl = self.IMPL

    def tearDown(self):
        sesiones.apagar(self.cfg)
        sesiones._impl = self.antes
        super().tearDown()

    def esperar(self, cond, s=10):
        limite = time.time() + s
        while time.time() < limite:
            if cond():
                return True
            time.sleep(0.1)
        return False

    def test_ciclo_completo(self):
        c = self.cfg
        ok, det = sesiones.nueva(c, "eco-uno", ["/bin/sh", "-c", "printf 'hola; mundo\\n'; exec cat"])
        self.assertTrue(ok, det)
        self.assertTrue(sesiones.existe(c, "eco-uno"))
        self.assertIn("eco-uno", sesiones.lista(c))
        self.assertTrue(self.esperar(lambda: "hola; mundo" in sesiones.capturar(c, "eco-uno")))
        self.assertTrue(sesiones.pid(c, "eco-uno"))
        self.assertTrue(sesiones.pegar(c, "eco-uno", "linea pegada"))
        self.assertTrue(sesiones.teclas(c, "eco-uno", "enter"))
        self.assertTrue(self.esperar(lambda: sesiones.capturar(c, "eco-uno").count("linea pegada") >= 2))  # el eco y la salida de cat
        self.assertTrue(sesiones.teclas(c, "eco-uno", "ctrl-c"))
        self.assertTrue(self.esperar(lambda: not sesiones.existe(c, "eco-uno")))   # el proceso terminó: la sesión se cierra sola
        ok, _ = sesiones.nueva(c, "eco-dos", ["/bin/sh", "-c", "sleep 30"])
        self.assertTrue(ok)
        sesiones.matar(c, "eco-dos")
        self.assertFalse(sesiones.existe(c, "eco-dos"))
        self.assertEqual([s for s in sesiones.lista(c) if s.startswith("eco-")], [])

    def test_colores_y_tamano(self):
        c = self.cfg
        sesiones.nueva(c, "eco-col", ["/bin/sh", "-c", "printf 'normal \\033[2mtenue\\033[0m fin\\n'; tput cols; sleep 30"])
        self.assertTrue(self.esperar(lambda: "fin" in sesiones.capturar(c, "eco-col")))
        self.assertIn("\x1b[2mtenue\x1b[0m", sesiones.capturar(c, "eco-col", colores=True).replace("\x1b[0m\x1b[2m", "\x1b[2m"))
        self.assertIn("200", sesiones.capturar(c, "eco-col"))
        sesiones.matar(c, "eco-col")


@unittest.skipUnless(BIN, "falta compilar el anfitrión")
class InterfazAnfitrion(Interfaz, ConRaiz):
    IMPL = anf


@unittest.skipUnless(respaldo.disponible(), "sin la implementación de respaldo en esta máquina")
class InterfazRespaldo(Interfaz, ConRaiz):
    IMPL = respaldo


if __name__ == "__main__":
    unittest.main()
