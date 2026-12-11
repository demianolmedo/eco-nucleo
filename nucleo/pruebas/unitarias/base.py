"""Base de las pruebas: arma una raíz temporal mínima con la configuración de ejemplo."""
import json, os, shutil, sys, tempfile, unittest
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config

EJ = json.load(open(os.path.join(K, "config.ejemplo.json")))

# Las pruebas nunca muestran un aviso en la pantalla (9-dic-2026: salían "Editor de Scripts ... ventas ... autorizar").
# 1) Todo lo que lancen (eco, el anfitrión, las sesiones de claude-falso y sus hooks) hereda ECO_SIN_NOTIFICACIONES.
# 2) Por si algo lo saltea: un osascript falso adelante en el PATH, que no muestra nada y deja testigo; cada prueba falla
#    si el testigo tiene algo (ConRaiz.tearDown).
os.environ["ECO_SIN_NOTIFICACIONES"] = "1"
os.environ["ECO_PRUEBAS_SIN_AVISOS"] = "1"   # esta sí viaja a los entornos armados desde cero (config.sin_avisos)
_FALSOS = tempfile.mkdtemp(prefix="eco-sin-avisos-")
TESTIGO_OSASCRIPT = os.path.join(_FALSOS, "osascript.log")
with open(os.path.join(_FALSOS, "osascript"), "w") as _f:
    _f.write('#!/bin/sh\necho "$@" >> "' + TESTIGO_OSASCRIPT + '"\nexit 0\n')
os.chmod(os.path.join(_FALSOS, "osascript"), 0o755)
os.environ["PATH"] = _FALSOS + os.pathsep + os.environ.get("PATH", "")


def osascript_llamado():
    try:
        with open(TESTIGO_OSASCRIPT) as f:
            return f.read()
    except OSError:
        return ""


class ConRaiz(unittest.TestCase):
    extra = {}

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="ecoprueba-"))
        d = json.loads(json.dumps(EJ))
        d.update(self.extra)
        self.cfg = config.Cfg(d, os.path.join(self.tmp, "raiz"))
        for sub in ("cerebro/personas", "credenciales", "registro", "auditoria", "perfiles", "kit", "credenciales/canales"):
            os.makedirs(self.cfg.r(*sub.split("/")))
        with open(self.cfg.r("config.json"), "w") as f:
            json.dump(d, f)
        for n in self.cfg.nombres():
            os.makedirs(self.cfg.carpeta_agente(n))
            os.makedirs(self.cfg.memoria(n))
            for pl in ("MEMORY.md", "handoff_latest.md"):
                shutil.copy(os.path.join(K, "plantillas", "memoria", pl), self.cfg.memoria(n))
        shutil.copy(os.path.join(K, "plantillas", "memoria", "estado_vigente.md"), self.cfg.r("cerebro"))
        os.environ["ECO_RAIZ"] = self.cfg.raiz

    def tearDown(self):
        try:  # fase 4: si la prueba levantó un anfitrión de sesiones para esta raíz, se apaga
            from eco_kit.comun import sesiones_anfitrion
            sesiones_anfitrion.apagar(self.cfg)
        except Exception:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("ECO_RAIZ", None)
        llamado = osascript_llamado()
        if llamado:
            os.remove(TESTIGO_OSASCRIPT)
            self.fail(f"una prueba llamó a osascript (saldría un aviso en la pantalla del dueño): {llamado[:300]}")

    def escribir(self, ruta, texto):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w") as f:
            f.write(texto)
