import json, os, sys, tempfile, unittest
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config, perfiles
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR, COORD, DUENO, huella

EJ = json.load(open(os.path.join(K, "config.ejemplo.json")))


def resolver_de_prueba(host, puerto):
    """Doble del resolvedor de E9 (fase 3): sin DNS real; cualquier nombre de prueba es una IP pública de documentación."""
    return ["93.184.216.34"]


class Base(unittest.TestCase):
    def setUp(self):
        from eco_kit.comun import politica
        politica.resolver = resolver_de_prueba
        self.tmp = tempfile.mkdtemp()
        self.cfg = config.Cfg(EJ, os.path.join(self.tmp, "raiz"))
        for n in self.cfg.nombres():
            os.makedirs(self.cfg.carpeta_agente(n))
            os.makedirs(self.cfg.memoria(n))
        for d in ("credenciales", "cerebro", "kit", "registro", "auditoria", "perfiles"):
            os.makedirs(self.cfg.r(d))
        self.v, self.c, self.a = (Politica(self.cfg, n) for n in ("ventas", "coordinador", "auditor"))


class Bash(Base):
    def test_prohibidas(self):
        for orden in ("tmux ls", "ls; tmux send-keys -t eco-coordinador x", "sudo ls", "curl http://x", "echo $(tmux ls)",
                      "cat " + self.cfg.r("credenciales", "ventas.modelo"), "launchctl list", "claude -p hola",
                      "eco credencial poner ventas modelo", "eco instalar aplicar", "eco sesion cerrar auditor"):
            self.assertEqual(self.v.evaluar("Bash", {"command": orden})[0], PROHIBIR, orden)

    def test_permitidas(self):
        for orden in ("ls", "cat notas.md", "ls -la " + self.cfg.r("cerebro"), "eco decir coordinador hola", "eco buscar factura",
                      "eco handoff revisar", "grep -r algo .", "date"):
            self.assertEqual(self.v.evaluar("Bash", {"command": orden})[0], PERMITIR, orden)

    def test_pedibles_y_clase(self):
        fuera = os.path.join(self.tmp, "fuera", "script.py")  # 1.2.2: un script de su carpeta ya no pide (ver test_script_propio_y_su_borde)
        casos = [("python3 " + fuera, DUENO), ("npm install -g x", DUENO), ("ls > salida.txt", DUENO), ("X=1 ls", DUENO),
                 ("cat " + self.cfg.r("registro", "a2a.log"), COORD), ("eco memoria reponer ventas", COORD), ("install -d nuevo", COORD)]
        for orden, clase in casos:
            d, c, _ = self.v.evaluar("Bash", {"command": orden})
            self.assertEqual((d, c), (PEDIR, clase), orden)

    def test_script_propio_y_su_borde(self):
        """Núcleo 0.3 (política 41d75ace, 1.2.2): python3 <script> corre libre SOLO si el script real está en su carpeta."""
        mia = self.cfg.carpeta_agente("ventas")
        open(os.path.join(mia, "script.py"), "w").close()
        self.assertEqual(self.v.evaluar("Bash", {"command": "python3 script.py"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "python3 " + os.path.join(mia, "script.py")})[0], PERMITIR)
        os.makedirs(os.path.join(self.tmp, "fuera"))
        afuera = os.path.join(self.tmp, "fuera", "x.py")
        open(afuera, "w").close()
        ajena = os.path.join(self.cfg.carpeta_agente("coordinador"), "y.py")
        open(ajena, "w").close()
        os.symlink(afuera, os.path.join(mia, "enlace.py"))
        for orden in ("python3 " + afuera,                       # otra carpeta
                      "python3 " + ajena,                        # carpeta de otro agente
                      "python3 ../coordinador/y.py",             # .. que sale de su zona
                      "python3 enlace.py",                       # enlace simbólico que apunta afuera
                      "python3 /tmp/x.py"):
            self.assertEqual(self.v.evaluar("Bash", {"command": orden})[:2], (PEDIR, DUENO), orden)
        self.assertEqual(Politica(self.cfg, "coordinador").evaluar("Bash", {"command": "python3 " + os.path.join(mia, "script.py")})[:2],
                         (PEDIR, DUENO))                         # el script de ventas no es libre para otro agente
        # 1.2.2: paquetes solo en su carpeta y nunca globales
        self.assertEqual(self.v.evaluar("Bash", {"command": "npm install"})[0], PERMITIR)
        for orden in ("npm install -g x", "pip install --user x", "pip3 install --break-system-packages x", "npm install --prefix=/opt x"):
            self.assertEqual(self.v.evaluar("Bash", {"command": orden})[0], PEDIR, orden)
        self.assertEqual(Politica(self.cfg, "ventas", cwd=os.path.join(self.tmp, "fuera")).evaluar("Bash", {"command": "npm install"})[0], PEDIR)

    def test_coordinador_pide_al_dueno(self):
        self.assertEqual(self.c.evaluar("Bash", {"command": "install -d nuevo"})[:2], (PEDIR, DUENO))
        self.assertEqual(self.c.evaluar("Bash", {"command": "eco tarea crear ventas x y"})[0], PERMITIR)
        self.assertEqual(self.c.evaluar("Bash", {"command": "eco permiso resolver P-1 una-vez"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "eco permiso resolver P-1 una-vez"})[0], PEDIR)


class Archivos(Base):
    def test_lectura(self):
        self.assertEqual(self.v.evaluar("Read", {"file_path": self.cfg.r("credenciales", "x")})[0], PROHIBIR)
        self.assertEqual(self.a.evaluar("Read", {"file_path": self.cfg.r("credenciales", "x")})[0], PROHIBIR)
        self.assertEqual(self.v.evaluar("Read", {"file_path": self.cfg.r("cerebro", "estado_vigente.md")})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Read", {"file_path": os.path.join(self.cfg.memoria("coordinador"), "x.md")})[0], PEDIR)
        self.assertEqual(self.a.evaluar("Read", {"file_path": os.path.join(self.cfg.memoria("coordinador"), "x.md")})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Read", {"file_path": "/etc/passwd"})[0], PEDIR)

    def test_escritura(self):
        v, c, a, r = self.v, self.c, self.a, self.cfg.r
        self.assertEqual(v.evaluar("Write", {"file_path": "informe.md"})[0], PERMITIR)
        self.assertEqual(v.evaluar("Write", {"file_path": os.path.join(self.cfg.memoria("ventas"), "m.md")})[0], PERMITIR)
        self.assertEqual(v.evaluar("Edit", {"file_path": "CLAUDE.md"})[0], PROHIBIR)
        self.assertEqual(v.evaluar("Write", {"file_path": r("cerebro", "decisiones", "d.md")})[0], PERMITIR)  # 1.2.1
        self.assertEqual(v.evaluar("Write", {"file_path": r("cerebro", "personas", "p.md")})[0], PROHIBIR)
        self.assertEqual(c.evaluar("Write", {"file_path": r("cerebro", "decisiones", "d.md")})[0], PERMITIR)
        self.assertEqual(c.evaluar("Write", {"file_path": r("cerebro", "personas", "ana.md")})[0], PROHIBIR)
        for prohibida in (r("kit", "eco"), r("config.json"), r("perfiles", "ventas.json"), r("registro", "a2a.log"),
                          os.path.join(self.cfg.carpeta_agente("auditor"), "x.md"), r("kit.anterior-1.0.0", "eco")):
            self.assertEqual(c.evaluar("Write", {"file_path": prohibida})[0], PROHIBIR, prohibida)
        self.assertEqual(a.evaluar("Write", {"file_path": r("auditoria", "2026-11-15.md")})[0], PERMITIR)
        self.assertEqual(a.evaluar("Write", {"file_path": os.path.join(self.cfg.carpeta_agente("auditor"), "x.md")})[0], PEDIR)

    def test_enlace_simbolico_no_engana(self):
        os.symlink(self.cfg.r("credenciales"), os.path.join(self.cfg.carpeta_agente("ventas"), "atajo"))
        self.assertEqual(self.v.evaluar("Read", {"file_path": "atajo/ventas.modelo"})[0], PROHIBIR)


class Otros(Base):
    def test_web_y_desconocidas(self):
        self.assertEqual(self.c.evaluar("WebFetch", {"url": "https://x"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("WebFetch", {"url": "https://x"})[0], PERMITIR)  # 1.2.1
        self.assertEqual(self.v.evaluar("mcp__otro__cosa", {})[:2], (PEDIR, DUENO))
        self.assertEqual(self.v.evaluar("SendMessage", {})[0], PERMITIR)

    def test_ampliacion_no_gana_a_lo_prohibido(self):
        os.makedirs(self.cfg.r("permisos-ampliados"))
        with open(self.cfg.r("permisos-ampliados", "ventas.json"), "w") as f:
            # Núcleo 0.3: scripts fuera de su carpeta, porque desde la 1.2.2 los de su carpeta ya son libres sin ampliación
            json.dump([{"herramienta": "Bash", "patron": "python3 /opt/informes/informe.py*"}, {"herramienta": "Bash", "patron": "tmux*"}], f)
        self.assertEqual(self.v.evaluar("Bash", {"command": "python3 /opt/informes/informe.py --mes 11"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "python3 /opt/informes/otro.py"})[0], PEDIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "python3 /opt/informes/../secreto/informe.py"})[0], PEDIR)
        self.assertEqual(Politica(self.cfg, "coordinador").evaluar("Bash", {"command": "python3 /opt/informes/informe.py"})[0], PEDIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "tmux ls"})[0], PROHIBIR)

    def test_huella(self):
        self.assertEqual(huella("Bash", {"command": "ls", "description": "a"}), huella("Bash", {"command": "ls", "description": "b"}))
        self.assertNotEqual(huella("Bash", {"command": "ls"}), huella("Bash", {"command": "ls -la"}))


class Perfiles(Base):
    def test_lint(self):
        for n in self.cfg.nombres():
            self.assertEqual(perfiles.lint(perfiles.generar(self.cfg, n), self.cfg), [], n)
        p = perfiles.generar(self.cfg, "ventas")
        p["permissions"]["deny"].remove("Bash(tmux:*)")
        p["permissions"]["allow"].append("Bash")
        problemas = perfiles.lint(p, self.cfg)
        self.assertIn("falta la negación Bash(tmux:*)", problemas)
        self.assertIn("permiso sin patrón: Bash", problemas)
        self.assertFalse(perfiles.generar(self.cfg, "auditor")["enabledPlugins"][perfiles.plugin_canal(self.cfg)])


if __name__ == "__main__":
    unittest.main()
