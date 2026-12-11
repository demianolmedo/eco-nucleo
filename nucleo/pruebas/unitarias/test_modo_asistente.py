"""Fase 9: el servicio arranca en una app recién instalada, sin config.json ("modo asistente"): atiende solo las rutas del
asistente, con la misma llave del dueño, y pasa al modo normal en cuanto el plan del asistente deja el equipo."""
import copy, http.client, json, os, shutil, subprocess, sys, tempfile, unittest
from base import EJ, K
from eco_kit.comun import config
from eco_kit.servicio import servidor, llave_dueno


class ModoAsistente(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ecoasis-")
        self.raiz = os.path.join(self.tmp, "Equipo")
        self.llave = os.urandom(24).hex()
        env = {**os.environ, "ECO_RAIZ": self.raiz}
        env.pop("ECO_AGENTE", None)
        # como la app: la llave por la entrada estándar, nunca en los argumentos
        r = subprocess.run([os.path.join(K, "eco"), "servicio", "iniciar", "--llave-stdin"], input=self.llave,
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.srv = servidor.Servidor(self.raiz, prueba=False)
        self.srv.arrancar(en_hilo=True)

    def tearDown(self):
        self.srv.parar()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pedir(self, metodo, ruta, llave=True):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.puerto, timeout=20)
        c.request(metodo, ruta, headers={"Authorization": f"Bearer {self.llave}"} if llave else {})
        r = c.getresponse()
        cuerpo = json.loads(r.read() or b"{}")
        c.close()
        return r.status, cuerpo

    def test_raiz_app_y_huella_sin_la_llave(self):
        r = subprocess.run([os.path.join(K, "eco"), "servicio", "raiz-app"], capture_output=True, text=True, timeout=30)
        print(f"\n  eco servicio raiz-app -> {r.stdout.strip()}")
        self.assertTrue(r.stdout.strip().endswith("/equipo"))
        guardado = open(os.path.join(self.raiz, "servicio", "llave.huella")).read()
        self.assertNotIn(self.llave, guardado)
        self.assertEqual(guardado.strip(), llave_dueno.huella_de(self.llave))
        env = {**os.environ, "ECO_RAIZ": self.raiz}
        env.pop("ECO_AGENTE", None)
        otra = subprocess.run([os.path.join(K, "eco"), "servicio", "iniciar", "--llave-stdin"], input="b" * 64, capture_output=True,
                              text=True, env=env, timeout=30)
        self.assertNotEqual(otra.returncode, 0)                          # ya hay llave del dueño: no se pisa

    def test_sin_equipo_solo_lo_del_asistente_y_despues_normal(self):
        self.assertFalse(os.path.exists(os.path.join(self.raiz, "config.json")))
        self.assertEqual(oct(os.stat(self.raiz).st_mode & 0o777), "0o700")
        st_e, est = self.pedir("GET", "/v1/estado")
        st_q, eq = self.pedir("GET", "/v1/equipo")
        st_s, _ = self.pedir("GET", "/v1/estado", llave=False)
        print(f"\n  sin config.json: GET /v1/estado -> {st_e}; GET /v1/equipo -> {st_q} {eq}; sin llave -> {st_s}; vigía: {self.srv.vigia}")
        self.assertEqual((st_e, st_q, st_s), (200, 409, 401))
        self.assertEqual(eq["modo"], "asistente")
        self.assertIsNone(self.srv.vigia)                                  # ni vigía ni latido sin equipo
        d = copy.deepcopy(EJ)
        d["raiz"] = self.raiz
        json.dump(d, open(os.path.join(self.raiz, "config.json"), "w"))      # lo que deja el plan del asistente
        st_q, eq = self.pedir("GET", "/v1/equipo")
        print(f"  con config.json: GET /v1/equipo -> {st_q} ({len(eq.get('agentes', []))} agentes); vigía andando: {self.srv.vigia is not None}")
        self.assertEqual(st_q, 200)
        self.assertIsNotNone(self.srv.vigia)


if __name__ == "__main__":
    unittest.main()
