"""Reglas del paquete: frontera comun/mac, escaneo del empaquetador y versión."""
import os, re, subprocess, sys, tempfile, unittest
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Frontera(unittest.TestCase):
    def test_comun_no_llama_a_nada_de_macos(self):
        prohibido = re.compile(r"\b(tmux|launchctl|osascript|pgrep|pmset)\b|from \.\.mac|from eco_kit\.mac|import plistlib")
        mal = []
        for nombre in os.listdir(os.path.join(K, "eco_kit", "comun")):
            # politica y perfiles nombran órdenes prohibidas, no las llaman. sesiones_tmux.py es la costura de sesiones que pide
            # el encargo de la fase 3 (comun/sesiones.py + su implementación): es el único que llama a tmux.
            if nombre.endswith(".py") and nombre not in ("politica.py", "perfiles.py", "sesiones_tmux.py"):
                for n, linea in enumerate(open(os.path.join(K, "eco_kit", "comun", nombre)), 1):
                    if prohibido.search(linea) and not linea.lstrip().startswith(("#", '"""')):
                        mal.append(f"{nombre}:{n}: {linea.strip()[:80]}")
        self.assertEqual(mal, [])

    def test_sin_dependencias_externas(self):
        permitidos = {"os", "sys", "json", "re", "time", "datetime", "hashlib", "subprocess", "shutil", "fcntl", "sqlite3", "unicodedata", "contextlib", "glob",
                      "fnmatch", "shlex", "getpass", "stat", "tarfile", "urllib", "plistlib", "pwd", "platform", "traceback", "importlib", "zoneinfo", "eco_kit",
                      "array", "operator",  # 1.2.0: biblioteca estándar (vectores del buscador)
                      # fase 3: biblioteca estándar del servicio local, la llave del dueño y el contrato de motor
                      "http", "socket", "socketserver", "threading", "hmac", "secrets", "copy", "collections", "tempfile",
                      "pkgutil", "ipaddress",
                      "msvcrt", "xml", "ntpath",  # fase 4: el candado de archivos en Windows (eco_kit/plataforma.py)
                      "pty"}  # fase 5: biblioteca estándar; la seudoterminal del inicio de sesión del motor (motores/instalar.py)
        mal = set()
        for base, _, archs in os.walk(os.path.join(K, "eco_kit")):
            for a in archs:
                if a.endswith(".py"):
                    for linea in open(os.path.join(base, a)):
                        m = re.match(r"\s*(?:import|from)\s+([A-Za-z_][A-Za-z0-9_]*)", linea)
                        if m and not linea.lstrip().startswith("from .") and m.group(1) not in permitidos:
                            mal.add(f"{a}: {m.group(1)}")
        self.assertEqual(mal, set())


@unittest.skipUnless(os.path.exists(os.path.join(K, "herramientas", "empaquetar")), "el empaquetador no viaja en el paquete distribuido")
class Empaquetar(unittest.TestCase):
    def correr(self, *args):
        return subprocess.run([sys.executable, os.path.join(K, "herramientas", "empaquetar"), *args], capture_output=True, text=True)

    def test_paquete_pasa_y_rechaza_lo_sembrado(self):
        tmp = tempfile.mkdtemp(prefix="ecoprueba-")
        r = self.correr("--salida", tmp)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertTrue(any(n.endswith(".tar.gz") for n in os.listdir(tmp)))
        vet = os.path.join(tmp, "vetadas.txt")
        with open(vet, "w") as f:
            f.write("ecosistema\n")
        r = self.correr("--salida", tmp, "--vetadas", vet)
        self.assertEqual(r.returncode, 1)
        self.assertIn("palabra vetada", r.stdout)
        sembrado = os.path.join(K, "docs", "sembrado-de-prueba.md")
        try:
            with open(sembrado, "w") as f:
                f.write("clave: sk-" "ant-" + "c" * 30 + "\n")
            r = self.correr("--salida", tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("forma de credencial", r.stdout)
            self.assertNotIn("c" * 30, r.stdout)
        finally:
            os.remove(sembrado)


if __name__ == "__main__":
    unittest.main()
