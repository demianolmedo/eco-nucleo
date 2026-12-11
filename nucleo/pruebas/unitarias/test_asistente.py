"""Fase 5: el asistente por la API local. El estado se guarda y se retoma después de cerrar; el primer agente nace desde
cero con permisos mínimos; la llave del bot de prueba solo aparece en credenciales/ (también después de aplicar el plan);
la memoria de la máquina recomienda cuántos agentes trabajan a la vez."""
import json, os, subprocess, sys, unittest
from servicio_base import ConServicio
from base import ConRaiz, K
sys.path.insert(0, os.path.join(K, "pruebas", "dobles"))
from telegram import Doble  # noqa: E402
from eco_kit.comun import asistente  # noqa: E402
from eco_kit.servicio import servidor  # noqa: E402

LLAVE = "".join(["7000", "00001"]) + ":" + "-".join(["AAprueba", "falsa", "del", "asistente", "0000000"])


class ConKit(ConServicio):
    def setUp(self):
        super().setUp()
        os.rmdir(self.cfg.r("kit"))   # los planes necesitan el kit, como en test_servicio.Planes
        os.symlink(K, self.cfg.r("kit"))
        open(self.cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba del dueño, con fecha y alcance de la prueba unitaria.\n")

    def aplicar(self):
        st, plan, _ = self.pedir("POST", "/v1/asistente/equipo", {})
        self.assertEqual(st, 202, plan)
        self.assertEqual(self.pedir("POST", "/v1/plan/aprobar", {"huella": plan["plan"]["huella"]})[0], 200)
        st, r, _ = self.pedir("POST", "/v1/plan/aplicar", {})
        self.assertEqual(st, 200, r)
        return plan


class Retomar(ConServicio):
    def test_cerrar_en_el_paso_6_y_reabrir_retoma_en_el_paso_6(self):
        st, e0, _ = self.pedir("GET", "/v1/asistente")
        ags = [{"nombre": "coordinador", "nombre_visible": "Coordinador", "que_hace": "Reparte el trabajo"}]
        st, e, _ = self.pedir("PUT", "/v1/asistente", {"paso": 6, "quien": "yo", "plantilla": "chico", "agentes": ags})
        self.assertEqual((st, e["paso"]), (200, 6))
        # cerrar la app: el núcleo se apaga y vuelve a arrancar (otro servidor sobre la misma raíz)
        self.srv.parar()
        self.srv = servidor.Servidor(self.cfg.raiz, prueba=True)
        self.srv.arrancar(en_hilo=True)
        st, e2, _ = self.pedir("GET", "/v1/asistente")
        guardado = json.load(open(self.cfg.r("registro", "asistente.json")))
        print(f"\n  [retomar] al empezar: paso {e0['paso']}; guardado el paso 6; tras cerrar y reabrir el núcleo: paso {e2['paso']}, "
              f"plantilla {e2['plantilla']}, {len(e2['agentes'])} agente(s); registro/asistente.json tiene: {sorted(guardado)}")
        # la raíz de la prueba ya trae un equipo sin el asistente: modo "ya instalado" (NexOS), arranca hecho
        self.assertEqual((e0["paso"], e0["hecho"], e2["paso"], e2["agentes"]), (9, True, 6, ags))

    def test_entradas_invalidas(self):
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"paso": 10})[0], 422)
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"agentes": [{"nombre": "Con Espacios"}]})[0], 422)
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"hecho": True})[0], 422)   # hecho lo pone el núcleo
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"agentes": [{"nombre": "a"}, {"nombre": "a"}]})[0], 422)


class YaInstalado(ConKit):
    def test_con_equipo_y_sin_asistente_abre_en_equipo(self):
        """NexOS (10g, "modo ya instalado"): un equipo instalado sin el asistente no muestra los 9 pasos."""
        st, e, _ = self.pedir("GET", "/v1/asistente")
        self.assertEqual((st, e["hecho"]), (200, True))
        os.remove(self.cfg.r("config.json"))
        from eco_kit.comun import asistente
        self.assertFalse(asistente.leer(self.cfg)["hecho"])        # sin equipo (la app recién instalada): el asistente, como siempre


class PrimerAgente(ConKit):
    def test_el_primer_agente_desde_cero_nace_con_permisos_minimos(self):
        st, _, _ = self.pedir("PUT", "/v1/asistente", {"plantilla": "vacio", "paso": 8,
                                                       "agentes": [{"nombre": "ana", "nombre_visible": "Ana", "que_hace": "Atiende consultas"}]})
        self.assertEqual(st, 200)
        plan = self.aplicar()
        d = json.load(open(self.cfg.r("config.json")))
        ana = d["agentes"]
        perfil = json.load(open(self.cfg.perfil("ana")))
        permisos = perfil.get("permissions") or {}
        print(f"\n  [desde cero] plan {plan['plan']['huella'][:12]}… aplicado; agentes en config.json: {[a['nombre'] for a in ana]}; "
              f"ana = {json.dumps(ana[0], ensure_ascii=False)}; coordinador: {d['coordinador']}")
        print(f"  [desde cero] perfil de ana: defaultMode={permisos.get('defaultMode')}, {len(permisos.get('deny', []))} reglas deny, "
              f"{len(permisos.get('allow', []))} allow; canal: {ana[0]['canal']}; access.json: {os.path.exists(os.path.join(self.cfg.canal_dir('ana'), 'access.json'))}")
        self.assertEqual([a["nombre"] for a in ana], ["ana"])
        self.assertEqual((ana[0]["rol"], ana[0]["nivel"], ana[0]["herramientas"], ana[0]["canal"]), ("coordinador", "pide", [], "ninguno"))
        self.assertEqual(ana[0]["identidad"]["nombre_visible"], "Ana")


class LlaveSoloEnCredenciales(ConKit):
    def setUp(self):
        super().setUp()
        self.tg = Doble()
        self.tg.llaves_buenas.add(LLAVE)
        d = json.load(open(self.cfg.r("config.json")))
        d["avisos"] = {"canal": "ninguno", "api_base": self.tg.url}
        json.dump(d, open(self.cfg.r("config.json"), "w"))

    def tearDown(self):
        self.tg.cerrar()
        super().tearDown()

    def grep(self):
        r = subprocess.run(["grep", "-rl", "--", LLAVE, self.cfg.raiz], capture_output=True, text=True)
        return sorted(os.path.relpath(x, self.cfg.raiz) for x in r.stdout.split())

    def test_grep_de_la_llave_solo_en_credenciales_antes_y_despues_del_plan(self):
        ags = [{"nombre": "direccion", "nombre_visible": "Dirección", "que_hace": "Reparte el trabajo"},
               {"nombre": "comercial", "nombre_visible": "Comercial", "que_hace": "Propuestas y seguimiento"}]
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"plantilla": "chico", "agentes": ags, "paso": 7})[0], 200)
        st, r, _ = self.pedir("POST", "/v1/telegram/validar", {"agente": "direccion", "valor": LLAVE})
        self.assertEqual(st, 200, r)
        st, sin, _ = self.pedir("POST", "/v1/telegram/detectar", {"agente": "direccion"})
        self.tg.llega(700000001, "hola", chat="private", nombre="Ana")
        st, con, _ = self.pedir("POST", "/v1/telegram/detectar", {"agente": "direccion"})
        self.assertEqual(self.pedir("POST", "/v1/telegram/confirmar", {"agente": "direccion", "id": 123})[0], 409)   # no es quien escribió
        self.assertEqual(self.pedir("POST", "/v1/telegram/confirmar", {"agente": "direccion", "id": 700000001})[0], 200)
        antes = self.grep()
        self.aplicar()
        despues = self.grep()
        d = json.load(open(self.cfg.r("config.json")))
        acceso = json.load(open(os.path.join(self.cfg.canal_dir("direccion"), "access.json")))
        estado = json.load(open(self.cfg.r("registro", "asistente.json")))
        print(f"\n  [bot] validar -> {r}; detectar sin mensajes -> {sin}; con el hola -> {con}")
        print(f"  [E10] access.json de direccion (en {os.path.relpath(self.cfg.canal_dir('direccion'), self.cfg.raiz)}/): {acceso}; "
              f"dueño en config.json: {d['dueno'].get('telegram_id')}; canal de comercial: {next(a['canal'] for a in d['agentes'] if a['nombre'] == 'comercial')}")
        print(f"  [grep -rl <llave de prueba> <raíz>] antes del plan: {antes}; después de aplicarlo: {despues}; "
              f"en registro/asistente.json: {LLAVE in json.dumps(estado)} (guarda la huella {estado['bots'][0]['huella']})")
        # en la raíz de prueba el coordinador de ejemplo tiene su sesión abierta: ahí detectar no abre un segundo lector
        self.assertEqual(self.pedir("POST", "/v1/telegram/detectar", {"agente": "coordinador"})[0] in (404, 409), True)
        self.assertIsNone(sin["encontrado"])
        self.assertEqual(con["encontrado"], {"id": 700000001, "nombre": "Ana"})
        self.assertEqual(antes, ["credenciales/canales/direccion/.env"])
        self.assertTrue(despues and all(x.startswith("credenciales/") for x in despues), despues)
        self.assertEqual((acceso["dmPolicy"], acceso["allowFrom"], acceso["groups"]), ("allowlist", ["700000001"], {}))
        self.assertNotIn(LLAVE, json.dumps(estado))

    def test_llave_invalida_por_la_api(self):
        self.assertEqual(self.pedir("PUT", "/v1/asistente", {"agentes": [{"nombre": "coordinador", "nombre_visible": "C", "que_hace": ""}]})[0], 200)
        otra = LLAVE.replace("prueba", "rechaz")
        st, r, _ = self.pedir("POST", "/v1/telegram/validar", {"agente": "coordinador", "valor": otra})
        print(f"\n  [bot] llave rechazada por getMe -> {st} {r}")
        self.assertEqual(st, 422)
        self.assertNotIn(otra, json.dumps(r))


class Memoria(unittest.TestCase):
    def test_recomienda_agentes_a_la_vez_segun_la_memoria(self):
        def mac(gb):
            return lambda o, **k: subprocess.CompletedProcess(o, 0, str(gb * 1024 ** 3) + "\n", "")
        res = {gb: asistente.recomendar(asistente.memoria_gb(mac(gb), "darwin")) for gb in (8, 16, 24, 32, 64)}
        win = asistente.memoria_gb(lambda o, **k: subprocess.CompletedProcess(o, 0, str(16 * 1024 ** 3), ""), "win32")
        print(f"\n  [memoria] GB -> agentes a la vez: {res}; en Windows (16 GB simulados): {win} GB -> {asistente.recomendar(win)}; "
              f"esta Mac: {asistente.memoria_gb()} GB -> {asistente.recomendar(asistente.memoria_gb())}")
        self.assertEqual(res, {8: 2, 16: 4, 24: 4, 32: 8, 64: 8})
        self.assertEqual(win, 16)


if __name__ == "__main__":
    unittest.main()
