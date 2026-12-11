"""Base de las pruebas del servicio (fase 3): raíz temporal, claude-falso, servidor de sesiones propio y el servicio
local corriendo en un hilo, con una llave del dueño de prueba que vive solo en memoria (el núcleo guarda su huella)."""
import json, os, secrets, time, urllib.error, urllib.request
from base import ConRaiz, K
from eco_kit.comun import sesiones
from eco_kit.servicio import servidor, llave_dueno


class ConServicio(ConRaiz):
    extra = {"pruebas": {"claude_bin": os.path.join(K, "pruebas", "claude-falso"), "misma_llave": True, "sin_puente": True}}

    def setUp(self):
        super().setUp()
        self.llave = "prueba-" + secrets.token_urlsafe(24)
        llave_dueno.guardar_huella(self.cfg, llave_dueno.huella_de(self.llave))
        self.srv = servidor.Servidor(self.cfg.raiz, prueba=True)
        self.srv.arrancar(en_hilo=True)

    def tearDown(self):
        try:
            self.srv.parar()
        finally:
            sesiones.apagar(self.cfg)
            super().tearDown()

    def pedir(self, metodo, ruta, cuerpo=None, llave=True, cabeceras=None, crudo=None):
        h = dict(cabeceras or {})
        if llave is True:
            h["Authorization"] = f"Bearer {self.llave}"
        elif llave:
            h["Authorization"] = f"Bearer {llave}"
        datos = crudo
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode()
        if datos is not None:
            h.setdefault("Content-Type", "application/json")
        r = urllib.request.Request(f"http://127.0.0.1:{self.srv.puerto}{ruta}", data=datos, method=metodo, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=60) as x:
                cuerpo = x.read()
                return x.status, (json.loads(cuerpo) if cuerpo else None), dict(x.headers)
        except urllib.error.HTTPError as e:
            cuerpo = e.read()
            try:
                return e.code, json.loads(cuerpo or b"{}"), dict(e.headers)
            except ValueError:
                return e.code, None, dict(e.headers)

    def rutas_de_ejemplo(self):
        """Todas las rutas de la tabla, con valores de ejemplo en lugar de {x}."""
        from eco_kit.servicio import rutas
        import re
        res = []
        for metodo, patron, *_ in rutas.TABLA + rutas.SOLO_PRUEBA:
            res.append((metodo, re.sub(r"\{\w+\}", "ventas", patron)))
        return res
