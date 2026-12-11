"""Un panel de mentira para las pruebas de la verificación por retorno (fase C3): escucha en un socket de Unix y contesta
como contestaría nexos-panel ("¿la isla aprobó X con la huella H?"). `systemd` dice qué pid es el panel verdadero: por
defecto, este mismo proceso (el hilo del socket corre acá), y una prueba puede decir otro para simular un impostor."""
import datetime, json, os, socket, tempfile, threading, time
from unittest import mock
from eco_kit.comun import verificacion


class PanelFalso:
    def __init__(self, pid=None, corriendo=True):
        self.dir = tempfile.mkdtemp(prefix="pf", dir="/tmp")          # corto: macOS limita la ruta de un socket a 104
        self.ruta = os.path.join(self.dir, "aprobaciones.sock")
        self.si = {}                 # solicitud -> (huella, cuando, usado)
        self.preguntas = []
        self.pid = os.getpid() if pid is None else pid
        self.corriendo = corriendo
        self.cambiar_respuesta = None    # para probar respuestas raras
        self._srv = None

    def __enter__(self):
        self._env = mock.patch.dict(os.environ, {"ECO_SOCKET_PANEL": self.ruta, "ECO_VERIFICAR_ISLA": "1"})
        self._env.start()
        self._pid = mock.patch.object(verificacion, "pid_del_panel",
                                      lambda: (self.pid, None) if self.corriendo else (None, "el panel no está corriendo"))
        self._pid.start()
        self._srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._srv.bind(self.ruta)
        self._srv.listen(4)
        self._hilo = threading.Thread(target=self._atender, daemon=True)
        self._hilo.start()
        return self

    def __exit__(self, *a):
        self._pid.stop()
        self._env.stop()
        try:
            self._srv.close()
            os.remove(self.ruta)
            os.rmdir(self.dir)
        except OSError:
            pass

    def aprobar(self, solicitud, huella=None, hace_s=0):
        """La persona dijo que sí en la isla."""
        self.si[solicitud["id"]] = [huella or solicitud["huella"], time.time() - hace_s, False]

    def rechazar(self, solicitud, como="no"):
        """"Ahora no" (como="no") o "No ofrecer más" (como="no_ofrecer")."""
        self.si[solicitud["id"]] = [solicitud["huella"], time.time(), como]

    def _atender(self):
        while True:
            try:
                c, _ = self._srv.accept()
            except OSError:
                return
            with c:
                try:
                    q = json.loads(c.recv(4096).split(b"\n")[0])
                    self.preguntas.append(q)
                    h, cuando, usado = self.si.get(q["solicitud"], (None, None, None))
                    if usado in ("no", "no_ofrecer"):
                        resp = usado
                    elif h is None or usado:
                        resp = "no_se"
                    else:
                        resp = "si"
                        self.si[q["solicitud"]][2] = True        # vale una vez
                    r = {"version": 1, "solicitud": q["solicitud"], "huella": h or q["huella"], "nonce": q["nonce"], "respuesta": resp,
                         "cuando": datetime.datetime.fromtimestamp(cuando or time.time(), datetime.timezone.utc).isoformat(timespec="seconds")}
                    if self.cambiar_respuesta:
                        r = self.cambiar_respuesta(r)
                    c.sendall((json.dumps(r) + "\n").encode())
                except (OSError, ValueError, KeyError):
                    pass
