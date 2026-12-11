"""Mantenimiento de la memoria (notas de NexOS del 9-dic-2026; regla del dueño: la memoria se maneja sola y robusta).
- eco cerebro duplicados: iguales y parecidos (por palabras y, con vectores, por significado). Solo informa.
- eco buscar --medir: acierto del buscador con un banco de preguntas, por modo.
- eco buscar --indexar --tanda N: vectores en tandas, con prioridad baja, sin pedido en curso, y el modelo se descarga."""
import hashlib, http.server, json, os, subprocess, sys, threading
from base import ConRaiz, K
from eco_kit.comun import buscador, duplicados
from test_v120 import _vector

LARGO = ("La cotización para Acme se arma con la lista de precios de enero, el descuento por volumen del diez por ciento "
         "y el flete a cargo del cliente. Se manda por correo con copia al coordinador y se anota en el cerebro el mismo día.")


class OllamaFalso(http.server.BaseHTTPRequestHandler):
    pedidos = []
    al_recibir = None

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        OllamaFalso.pedidos.append({"n": len(d.get("input") or []), "keep_alive": d.get("keep_alive", "sin")})
        if OllamaFalso.al_recibir:
            OllamaFalso.al_recibir()
        cuerpo = json.dumps({"embeddings": [_vector(x) for x in d["input"]]} if "input" in d else {"version": "falso"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"version": "falso"}')

    def log_message(self, *a):
        pass


class ConOllama(ConRaiz):
    def setUp(self):
        super().setUp()
        OllamaFalso.pedidos, OllamaFalso.al_recibir = [], None
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), OllamaFalso)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def encender(self):
        self.cfg.cerebro["semantico"] = {"url": f"http://127.0.0.1:{self.srv.server_port}", "modelo": "falso-v1"}

    def huellas(self):
        res = {}
        for base in (self.cfg.r("cerebro"), self.cfg.r("agentes") if os.path.isdir(self.cfg.r("agentes")) else self.cfg.r("cerebro")):
            for d, _, archs in os.walk(base):
                for a in archs:
                    if a.endswith(".md"):
                        with open(os.path.join(d, a), "rb") as f:
                            res[os.path.join(d, a)] = hashlib.sha256(f.read()).hexdigest()
        for n in self.cfg.nombres():
            for a in os.listdir(self.cfg.memoria(n)):
                with open(os.path.join(self.cfg.memoria(n), a), "rb") as f:
                    res[os.path.join(self.cfg.memoria(n), a)] = hashlib.sha256(f.read()).hexdigest()
        return res


class Duplicados(ConOllama):
    def notas(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "cotizar.md"), f"---\ntitle: Cotizar\n---\n\n{LARGO}\n")
        self.escribir(os.path.join(self.cfg.memoria("ventas"), "como-cotizar.md"), f"---\nname: otra\nagent: ventas\n---\n{LARGO}\n")
        self.escribir(self.cfg.r("cerebro", "2-areas", "ventas", "cotizar-v2.md"),
                      LARGO.replace("diez por ciento", "doce por ciento") + " Revisado en marzo.")
        self.escribir(self.cfg.r("cerebro", "4-archivo", "cotizar-viejo.md"),
                      '---\nsuperada_por: "[[cotizar-v2]]"\n---\n' + LARGO.replace("enero", "diciembre"))
        self.escribir(self.cfg.r("cerebro", "3-recursos", "otra-cosa.md"), "Las facturas de proveedores se pagan los viernes "
                      "por transferencia, con la orden de compra firmada por el coordinador y el remito escaneado en la carpeta.")

    def test_iguales_parecidos_y_lo_que_no_entra(self):
        self.notas()
        r = duplicados.buscar(self.cfg)
        print("\n  duplicados ->", json.dumps(r, ensure_ascii=False))
        self.assertEqual(r["exactos"], [["cerebro/3-recursos/cotizar.md", "memoria de ventas/como-cotizar.md"]])   # el frontmatter no cuenta
        pares = {frozenset((d["a"], d["b"])) for d in r["parecidos"]}
        self.assertEqual(pares, {frozenset(("cerebro/2-areas/ventas/cotizar-v2.md", "cerebro/3-recursos/cotizar.md")),
                                 frozenset(("cerebro/2-areas/ventas/cotizar-v2.md", "memoria de ventas/como-cotizar.md"))})
        self.assertFalse(any("cotizar-viejo.md" in x for p in pares for x in p))   # superada: ya está resuelta
        self.assertFalse(any("otra-cosa.md" in x for p in pares for x in p))
        self.assertFalse(any("MEMORY.md" in x or "handoff_latest" in x for p in pares for x in p))
        self.assertIn("no tiene vectores", r["aviso"])

    def test_nunca_cambia_nada(self):
        self.notas()
        antes = self.huellas()
        duplicados.buscar(self.cfg)
        self.assertEqual(self.huellas(), antes)

    def test_por_significado_con_vectores_ya_calculados(self):
        self.encender()
        self.escribir(self.cfg.r("cerebro", "3-recursos", "mascotas.md"), "## Clientes\nAtendemos al can de la señora Gómez los martes.\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "perros.md"), "## Atención\nEl perro de Gómez viene cada semana a control.\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "otra.md"), "## Cobros\nLas facturas salen el lunes.\n")
        buscador.indexar(self.cfg)
        antes = len(OllamaFalso.pedidos)
        r = duplicados.buscar(self.cfg)
        self.assertEqual(len(OllamaFalso.pedidos), antes)   # no calcula vectores: usa los del buscador
        print("\n  por significado ->", r["por_significado"])
        self.assertEqual([{d["a"], d["b"]} for d in r["por_significado"]], [{"cerebro/3-recursos/mascotas.md", "cerebro/3-recursos/perros.md"}])
        self.assertNotIn("aviso", r)

    def test_orden_y_permisos(self):
        self.notas()
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        eco = os.path.join(K, "eco")
        r = subprocess.run([eco, "cerebro", "duplicados"], capture_output=True, text=True, env=env, timeout=30)
        print("\n" + r.stdout)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Solo informe: no se cambió nada", r.stdout)
        self.assertIn("Iguales (1 grupos)", r.stdout)
        r = subprocess.run([eco, "cerebro", "duplicados", "--json"], capture_output=True, text=True, env={**env, "ECO_AGENTE": "coordinador"}, timeout=30)
        self.assertEqual(json.loads(r.stdout)["notas"], 5)
        r = subprocess.run([eco, "cerebro", "duplicados"], capture_output=True, text=True, env={**env, "ECO_AGENTE": "ventas"}, timeout=30)
        self.assertEqual(r.returncode, 3)
        r = subprocess.run([eco, "cerebro", "duplicados", "--umbral", "2"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.returncode, 2)


BANCO = [{"pregunta": "facturas lunes", "esperada": "cobros.md"},
         {"pregunta": "perro", "esperada": "mascotas.md"},
         {"pregunta": "flete del cliente", "esperada": ["cotizar.md"]}]


class Medir(ConOllama):
    def notas(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "cobros.md"), "## Cobros\nLas facturas salen el lunes.\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "mascotas.md"), "## Clientes\nAtendemos al can de la señora Gómez.\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "cotizar.md"), "## Cotizar\n" + LARGO + "\n")

    def test_solo_palabras_si_el_significado_esta_apagado(self):
        self.notas()
        r = buscador.medir(self.cfg, BANCO)
        print("\n  medir (apagado) ->", json.dumps(r, ensure_ascii=False))
        self.assertEqual(list(r["modos"]), ["palabras"])
        self.assertEqual(r["modos"]["palabras"]["en_5"], 0.667)            # "perro" no está escrito
        self.assertEqual(r["fallas"]["palabras"], ["perro"])
        self.assertIn("apagada", r["aviso"])
        with open(self.cfg.r("registro", "medicion-buscador.jsonl")) as f:
            self.assertEqual(json.loads(f.readlines()[-1])["preguntas"], 3)

    def test_los_tres_modos_con_significado(self):
        self.encender()
        self.notas()
        buscador.indexar(self.cfg)
        r = buscador.medir(self.cfg, BANCO)
        print("\n  medir (encendido) ->", json.dumps(r["modos"], ensure_ascii=False))
        self.assertEqual(list(r["modos"]), ["palabras", "significado", "ambos"])
        self.assertEqual(r["modos"]["ambos"]["en_5"], 1.0)
        self.assertNotIn("perro", r["fallas"]["ambos"])

    def test_banco_invalido_y_orden(self):
        for malo in ([], [{"pregunta": "x"}], [{"pregunta": "", "esperada": "a"}], {"pregunta": "x"}):
            with self.assertRaises(ValueError):
                buscador.medir(self.cfg, malo)
        self.notas()
        banco = os.path.join(self.tmp, "banco.json")
        with open(banco, "w") as f:
            json.dump(BANCO, f)
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        r = subprocess.run([os.path.join(K, "eco"), "buscar", "--medir", banco], capture_output=True, text=True, env=env, timeout=30)
        print("\n" + r.stdout)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("palabras", r.stdout)
        self.assertIn("67%", r.stdout)
        r = subprocess.run([os.path.join(K, "eco"), "buscar", "--medir", "/no/existe.json"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.returncode, 2)


class IndexarEnTandas(ConOllama):
    def notas(self, secciones=80):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "largo.md"), "".join(f"## Parte {i}\nTexto de la parte {i}.\n" for i in range(secciones)))

    def test_tanda_con_tope_y_descarga_al_final(self):
        self.encender()
        self.notas()
        r = buscador.indexar_tanda(self.cfg, 40)
        total = buscador.pendientes(self.cfg)[0]   # los 80 trozos de la nota más los de memorias y handoffs de la plantilla
        print("\n  tanda 40 ->", r, "| trozos:", total, "| pedidos:", OllamaFalso.pedidos)
        self.assertEqual((r["vectores"], r["pendientes"]), (40, total - 40))
        self.assertEqual([p["keep_alive"] for p in OllamaFalso.pedidos], ["sin", 0])   # 32 + 8: el último descarga el modelo
        r = buscador.indexar_tanda(self.cfg, 1000)
        self.assertEqual((r["vectores"], r["pendientes"]), (total - 40, 0))
        OllamaFalso.pedidos = []
        r = buscador.indexar_tanda(self.cfg, 1000)
        self.assertEqual((r["vectores"], r["pendientes"], OllamaFalso.pedidos), (0, 0, []))   # nada pendiente: no carga el modelo

    def test_no_calcula_con_un_pedido_en_curso_y_corta_si_empieza_uno(self):
        self.encender()
        self.notas()
        ocupado = self.cfg.r("registro", "ocupado")
        self.escribir(ocupado, "")
        r = buscador.indexar_tanda(self.cfg, 1000)
        self.assertEqual((r["vectores"], r["saltado"]), (0, "hay un pedido en curso"))
        self.assertEqual(OllamaFalso.pedidos, [])
        os.utime(ocupado, (0, 0))   # quedó de un corte hace mucho: no cuenta
        self.assertFalse(buscador.ocupado(self.cfg))
        os.remove(ocupado)
        OllamaFalso.al_recibir = lambda: self.escribir(ocupado, "")   # empieza un pedido durante el primer lote
        r = buscador.indexar_tanda(self.cfg, 1000)
        print("\n  corte a mitad ->", r)
        self.assertEqual(r["vectores"], 32)                            # terminó el lote en curso y paró
        self.assertEqual(r["pendientes"], buscador.pendientes(self.cfg)[0] - 32)

    def test_apagado_y_orden_con_prioridad_baja(self):
        self.notas(3)
        r = buscador.indexar_tanda(self.cfg)
        self.assertGreaterEqual(r["reindexados"], 1)
        self.assertEqual((r["vectores"], r["pendientes"], r["saltado"]), (0, 0, "la búsqueda por significado está apagada"))
        codigo = ("import os, sys; sys.path.insert(0, sys.argv[1]); from eco_kit.comun import config, buscador; "
                  "cfg = config.cargar(); buscador.indexar_tanda(cfg, 5); print(os.nice(0))")
        r = subprocess.run([sys.executable, "-c", codigo, K], capture_output=True, text=True, env={**os.environ, "ECO_RAIZ": self.cfg.raiz}, timeout=30)
        self.assertEqual(r.stdout.strip(), "19", r.stderr)
        r = subprocess.run([os.path.join(K, "eco"), "buscar", "--indexar", "--tanda", "5"], capture_output=True, text=True,
                           env={**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}, timeout=30)
        print("\n  " + r.stdout.strip())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Vectores salteados: la búsqueda por significado está apagada", r.stdout)
        r = subprocess.run([os.path.join(K, "eco"), "buscar", "--indexar", "--tanda", "x"], capture_output=True, text=True,
                           env={**os.environ, "ECO_RAIZ": self.cfg.raiz}, timeout=30)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    import unittest
    unittest.main()
