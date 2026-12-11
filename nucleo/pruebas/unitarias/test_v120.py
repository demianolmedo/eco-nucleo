"""Pruebas de lo nuevo en 1.2.0: cerebro organizado (estructura, revisión, manifiesto de ingesta), biblioteca de fuentes,
búsqueda por significado (con un Ollama falso en este equipo), punteros del hook y permisos por carpeta de área.
Todo es opcional: sin "cerebro" en la configuración, el kit se comporta como 1.1.x."""
import copy, datetime, http.server, io, json, os, sys, threading, time, unittest
from unittest import mock
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from base import ConRaiz, EJ
from eco_kit.comun import config, cerebro, buscador, perfiles
from eco_kit.comun.politica import Politica, PERMITIR, PROHIBIR, PEDIR
from eco_kit.comun.salida import Negado, ErrorUso
from eco_kit.instalador import plan

NOTA = ("---\ntitle: Proceso de cobranza\ndate: 2026-11-10\ntype: area\ntags: [ventas, cobranza]\n"
        "summary: Cómo se cobra.\n---\n\n# Cobranza\nVer [[Luis Pérez]] y [[MOC - ventas]].\n")


class Config120(unittest.TestCase):
    def _errores(self, cer):
        d = copy.deepcopy(EJ)
        d["cerebro"] = cer
        return [x for x in config.validar(d) if x.startswith("cerebro")]

    def test_sin_cerebro_es_como_antes(self):
        self.assertEqual(config.validar(copy.deepcopy(EJ)), [])
        c = config.Cfg(copy.deepcopy(EJ), "/tmp/x")
        self.assertEqual(c.cerebro["dominios"], [])
        self.assertEqual(c.cerebro["pista_max"], 4)

    def test_valores(self):
        self.assertEqual(self._errores({"dominios": ["tecnologia", "ventas"], "fuentes": ["/Library/x"],
                                        "semantico": {"url": "http://127.0.0.1:11435", "modelo": "nomic-embed-text-v2-moe"}}), [])
        self.assertTrue(self._errores({"dominios": ["#Ventas"]}))
        self.assertTrue(self._errores({"dominios": ["a", "a"]}))
        self.assertTrue(self._errores({"fuentes": ["relativa/x"]}))
        self.assertTrue(self._errores({"semantico": {"url": "http://10.0.0.5:11434", "modelo": "m"}}))   # nada sale del equipo
        self.assertTrue(self._errores({"semantico": {"url": "https://api.ejemplo.com:443", "modelo": "m"}}))
        self.assertTrue(self._errores({"semantico": {"url": "http://127.0.0.1:11435"}}))
        self.assertTrue(self._errores({"pista_max": 20}))


class Revisar(ConRaiz):
    extra = {"cerebro": {"dominios": ["ventas", "sistema"]}}

    def setUp(self):
        super().setUp()
        self.escribir(self.cfg.r("cerebro", "personas", "Luis Pérez.md"), "---\nname: persona-luis\n---\n# Luis\n")
        for ruta, (si, txt) in cerebro.generados(self.cfg).items():
            self.escribir(self.cfg.r(ruta), txt)

    def test_nota_correcta_y_generados(self):
        self.escribir(self.cfg.r("cerebro", "2-areas", "ventas", "cobranza.md"), NOTA)
        errores, avisos = cerebro.revisar(self.cfg)
        self.assertEqual(errores, [])
        self.assertNotIn("2-areas/ventas/cobranza.md", [r for r, _ in avisos])

    def test_errores(self):
        a = self.cfg.r("cerebro", "3-recursos")
        self.escribir(os.path.join(a, "sin-fm.md"), "# Hola\n")
        self.escribir(os.path.join(a, "campos.md"), "---\ntitle: X\n---\n# X\n")
        self.escribir(os.path.join(a, "dominio.md"), NOTA.replace("[ventas, cobranza]", "[cobranza]"))
        self.escribir(os.path.join(a, "roto.md"), NOTA.replace("[[Luis Pérez]]", "[[Nadie]]"))
        self.escribir(os.path.join(a, "clave.md"), NOTA + "\nclave: sk-" "ant-" + "a" * 30 + "\n")
        self.escribir(os.path.join(a, "fecha.md"), NOTA.replace("2026-11-10", "10/11/2026"))
        errores, _ = cerebro.revisar(self.cfg)
        por = {}
        for r, e in errores:
            por.setdefault(r, []).append(e)
        self.assertIn("sin frontmatter", por["3-recursos/sin-fm.md"])
        self.assertTrue(any("faltan campos" in e for e in por["3-recursos/campos.md"]))
        self.assertTrue(any("tag de dominio" in e for e in por["3-recursos/dominio.md"]))
        self.assertTrue(any("[[Nadie]]" in e for e in por["3-recursos/roto.md"]))
        self.assertTrue(any("credencial" in e for e in por["3-recursos/clave.md"]))
        self.assertTrue(any("AAAA-MM-DD" in e for e in por["3-recursos/fecha.md"]))
        self.assertNotIn("sk-ant", json.dumps(errores))   # nunca el valor
        self.assertEqual(cerebro.main(["revisar"]), 1)

    def test_avisos_huerfana_y_entrada(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "sola.md"), NOTA.replace("Ver [[Luis Pérez]] y [[MOC - ventas]].", "Nada."))
        vieja = self.cfg.r("cerebro", "0-entrada", "vieja.md")
        self.escribir(vieja, "sin clasificar\n")
        t = time.time() - 10 * 86400
        os.utime(vieja, (t, t))
        errores, avisos = cerebro.revisar(self.cfg)
        self.assertEqual(errores, [])   # la bandeja no se exige
        self.assertTrue(any(r == "3-recursos/sola.md" and "huérfana" in a for r, a in avisos))
        self.assertTrue(any(r == "0-entrada/vieja.md" and "días" in a for r, a in avisos))
        self.assertEqual(cerebro.main(["revisar"]), 0)

    def test_sin_dominios_no_exige_tag(self):
        self.cfg.cerebro["dominios"] = []
        self.escribir(self.cfg.r("cerebro", "3-recursos", "x.md"), NOTA.replace("[ventas, cobranza]", "[cobranza]"))
        self.assertEqual(cerebro.revisar(self.cfg)[0], [])

    def test_legado_da_avisos(self):
        """Compatibilidad con instalaciones 1.0/1.1 (p. ej. Rent): notas viejas sin frontmatter no rompen la revisión."""
        self.escribir(self.cfg.r("cerebro", "decisiones", "d1.md"), "## Decisión\nSe trabaja de lunes a viernes. Ver [[Nadie]].\n")
        self.escribir(self.cfg.r("cerebro", "biblioteca", "manual.md"), "# Manual\n")
        errores, avisos = cerebro.revisar(self.cfg)
        self.assertEqual(errores, [])
        self.assertIn(("decisiones/d1.md", "sin frontmatter"), avisos)
        self.assertIn(("decisiones/d1.md", "enlace roto: [[Nadie]]"), avisos)
        self.escribir(self.cfg.r("cerebro", "biblioteca", "clave.md"), "token ghp_" + "b" * 36 + "\n")
        self.assertTrue(any(r == "biblioteca/clave.md" for r, _ in cerebro.revisar(self.cfg)[0]))

    def test_frontmatter_listas(self):
        fm = cerebro.frontmatter("---\ntitle: X\ntags:\n  - Ventas\n  - '#otro'\n---\n")
        self.assertEqual(cerebro.tags_de(fm), ["ventas", "otro"])


class Ingesta(ConRaiz):
    def setUp(self):
        self.fuente = None
        super().setUp()
        self.fuente = os.path.join(self.tmp, "fuentes")
        for rel, txt in (("a.md", "uno"), ("sub/b.txt", "dos"), ("sub/c.py", "no"), (".git/d.md", "no"), ("node_modules/e.md", "no")):
            self.escribir(os.path.join(self.fuente, rel), txt)
        os.symlink(os.path.join(self.fuente, "a.md"), os.path.join(self.fuente, "enlace.md"))
        self.cfg.cerebro["fuentes"] = [self.fuente]
        d = json.load(open(self.cfg.r("config.json")))
        d["cerebro"] = {"fuentes": [self.fuente]}
        json.dump(d, open(self.cfg.r("config.json"), "w"))

    def test_pendientes_marcar_y_cambio(self):
        lista, total = cerebro.pendientes(self.cfg)
        rutas = sorted(os.path.relpath(r, self.fuente) for r, _ in lista)
        self.assertEqual(rutas, ["a.md", "sub/b.txt"])
        self.assertEqual(total, 2)
        self.assertEqual(len(cerebro.pendientes(self.cfg, tope=1)[0]), 1)
        self.assertEqual(cerebro.marcar(self.cfg, [os.path.join(self.fuente, "a.md")]), 1)
        self.assertEqual([os.path.relpath(r, self.fuente) for r, _ in cerebro.pendientes(self.cfg)[0]], ["sub/b.txt"])
        a = os.path.join(self.fuente, "a.md")
        with open(a, "a") as f:
            f.write(" más")
        os.utime(a, (time.time() + 5, time.time() + 5))
        self.assertIn((a, "cambiado"), cerebro.pendientes(self.cfg)[0])
        with self.assertRaises(ErrorUso):
            cerebro.marcar(self.cfg, [os.path.join(self.tmp, "otra.md")])

    def test_solo_el_coordinador_marca(self):
        with mock.patch.dict(os.environ, {"ECO_AGENTE": "ventas"}):
            with self.assertRaises(Negado):
                cerebro.main(["marcar", os.path.join(self.fuente, "a.md")])
        with mock.patch.dict(os.environ, {"ECO_AGENTE": "coordinador"}):
            self.assertEqual(cerebro.main(["marcar", os.path.join(self.fuente, "a.md")]), 0)


class Biblioteca(ConRaiz):
    def setUp(self):
        super().setUp()
        self.fuente = os.path.join(self.tmp, "fuentes")
        self.escribir(os.path.join(self.fuente, "repo", "README.md"), "## Despliegue\nEl servicio zarigüeya se despliega los martes.\n")
        self.escribir(os.path.join(self.fuente, "notas.txt"), "texto plano con la palabra ornitorrinco\n")
        self.cfg.cerebro["fuentes"] = [self.fuente]

    def test_biblioteca_y_fuentes_de_area(self):
        res = buscador.buscar(self.cfg, "zarigüeya", buscador.fuentes_de(self.cfg, "ventas"))
        self.assertEqual(res[0][1], "biblioteca")
        self.assertEqual(buscador.buscar(self.cfg, "ornitorrinco")[0][1], "biblioteca")

    def test_archivo_y_entrada_despues_de_lo_vigente(self):
        self.escribir(self.cfg.r("cerebro", "4-archivo", "viejo.md"), "## T\ntarifa tarifa tarifa tarifa\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "nuevo.md"), "## T\ntarifa\n")
        res = buscador.buscar(self.cfg, "tarifa")
        self.assertTrue(res[0][0].endswith("nuevo.md"))
        self.assertEqual(buscador.marca(self.cfg, res[1][0]), "ARCHIVO")

    def test_pista(self):
        self.escribir(self.cfg.r("cerebro", "decisiones", "d.md"), "## Decisión\nLa zarigüeya se despliega los martes por la mañana.\n")
        buscador.indexar(self.cfg)
        self.assertEqual(buscador.pista(self.cfg, "hola", "ventas"), [])           # mensaje corto
        self.assertEqual(buscador.pista(self.cfg, "/clear algo largo de verdad", "ventas"), [])
        lineas = buscador.pista(self.cfg, "¿cuándo se despliega la zarigüeya?", "ventas")
        self.assertTrue(lineas and all(l.startswith("[cerebro] ") for l in lineas))
        self.assertLessEqual(len(lineas), 4)
        self.cfg.cerebro["pista_max"] = 0
        self.assertEqual(buscador.pista(self.cfg, "¿cuándo se despliega la zarigüeya?", "ventas"), [])

    def test_pista_nunca_falla(self):
        buscador.indexar(self.cfg)
        with open(buscador._base(self.cfg), "wb") as f:
            f.write(b"basura" * 200)
        for s in ("-wal", "-shm"):
            if os.path.exists(buscador._base(self.cfg) + s):
                os.remove(buscador._base(self.cfg) + s)
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"prompt": "¿cuándo se despliega la zarigüeya?"}))), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(buscador.main(["--pista"]), 0)
        self.assertEqual(out.getvalue(), "")


# --- Ollama falso: un vector por "concepto" (perro y can son el mismo) --------------------------------------------------
CONCEPTOS = [("perro", "can", "perros", "canes"), ("despliegue", "despliega", "deploy"), ("factura", "facturas")]


def _vector(texto):
    t = texto.lower()
    v = [float(sum(t.count(p) for p in grupo)) for grupo in CONCEPTOS] + [0.01]
    return v


class _Ollama(http.server.BaseHTTPRequestHandler):
    llamadas = 0

    def do_POST(self):
        _Ollama.llamadas += 1
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        cuerpo = json.dumps({"embeddings": [_vector(x) for x in d["input"]]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *a):
        pass


class Semantico(ConRaiz):
    def setUp(self):
        super().setUp()
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), _Ollama)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.cfg.cerebro["semantico"] = {"url": f"http://127.0.0.1:{self.srv.server_port}", "modelo": "falso-v1"}

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def test_encuentra_por_significado(self):
        self.escribir(self.cfg.r("cerebro", "2-areas", "ventas", "mascotas.md"), "## Clientes\nAtendemos al can de la señora Gómez.\n")
        self.escribir(self.cfg.r("cerebro", "3-recursos", "otra.md"), "## Cobros\nLas facturas salen el lunes.\n")
        buscador.indexar(self.cfg)
        self.assertEqual(buscador.buscar(self.cfg, "perro", actualizar=False)[0][0],
                         self.cfg.r("cerebro", "2-areas", "ventas", "mascotas.md"))   # "perro" no está escrito: lo encuentra el significado

    def test_sin_ollama_sigue_por_palabras(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "otra.md"), "## Cobros\nLas facturas salen el lunes.\n")
        buscador.indexar(self.cfg)
        self.srv.shutdown()
        self.srv.server_close()
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), _Ollama)   # otro servidor vivo, para el tearDown
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        t0 = time.time()
        self.assertTrue(buscador.buscar(self.cfg, "facturas", actualizar=False))   # el puerto viejo ya no responde
        self.assertLess(time.time() - t0, 6)

    def test_cambio_de_modelo_rehace_vectores(self):
        self.escribir(self.cfg.r("cerebro", "3-recursos", "otra.md"), "## Cobros\nLas facturas salen el lunes.\n")
        buscador.indexar(self.cfg)
        con = buscador._abrir(self.cfg)
        self.assertGreater(con.execute("SELECT count(*) FROM vec").fetchone()[0], 0)
        con.close()
        self.cfg.cerebro["semantico"]["modelo"] = "falso-v2"
        antes = _Ollama.llamadas
        buscador.indexar(self.cfg)
        self.assertGreater(_Ollama.llamadas, antes)
        con = buscador._abrir(self.cfg)
        self.assertEqual(con.execute("SELECT v FROM meta WHERE k='modelo'").fetchone()[0], "falso-v2")
        con.close()


class Permisos120(ConRaiz):
    def setUp(self):
        super().setUp()
        self.fuente = os.path.join(self.tmp, "fuentes")
        os.makedirs(self.fuente)
        self.cfg.cerebro["fuentes"] = [self.fuente]
        self.v, self.c = Politica(self.cfg, "ventas"), Politica(self.cfg, "coordinador")

    def test_area_escribe_en_su_carpeta(self):
        propia = self.cfg.r("cerebro", "2-areas", "ventas", "nota.md")
        self.assertEqual(self.v.puede_escribir(propia), PERMITIR)
        self.assertEqual(self.v.puede_escribir(self.cfg.r("cerebro", "2-areas", "otra", "nota.md")), PERMITIR)  # 1.2.1
        self.assertEqual(self.v.puede_escribir(self.cfg.r("cerebro", "mocs", "MOC - Inicio.md")), PERMITIR)
        self.assertEqual(self.c.puede_escribir(self.cfg.r("cerebro", "mocs", "MOC - Inicio.md")), PERMITIR)
        self.assertEqual(self.c.puede_escribir(self.cfg.r("cerebro", "sistema", "kit", "LEEME.md")), PROHIBIR)

    def test_fuentes_solo_lectura(self):
        f = os.path.join(self.fuente, "x.md")
        self.assertEqual(self.v.puede_leer(f), PERMITIR)
        self.assertEqual(self.v.puede_escribir(f), PROHIBIR)
        self.assertEqual(self.c.puede_escribir(f), PROHIBIR)

    def test_orden_eco_cerebro(self):
        self.assertEqual(self.v.evaluar("Bash", {"command": "eco cerebro revisar"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "eco cerebro pendientes --tope 5"})[0], PERMITIR)
        self.assertEqual(self.v.evaluar("Bash", {"command": "eco cerebro marcar /x"})[0], PEDIR)
        self.assertEqual(self.c.evaluar("Bash", {"command": "eco cerebro marcar /x"})[0], PERMITIR)


class Instalacion120(ConRaiz):
    extra = {"cerebro": {"dominios": ["ventas"]}}

    def test_perfil_con_hook_de_punteros(self):
        p = perfiles.generar(self.cfg, "ventas")
        self.assertIn("buscar --pista", json.dumps(p["hooks"]["UserPromptSubmit"]))
        self.assertEqual(perfiles.lint(p, self.cfg), [])
        self.cfg.cerebro["pista_max"] = 0
        self.assertNotIn("UserPromptSubmit", perfiles.generar(self.cfg, "ventas")["hooks"])

    def test_plan_crea_estructura_y_skills(self):
        rutas = {r for _, r, *_ in plan.contenidos(self.cfg, K)}
        for r in ("claude/skills/guardar-handoff/SKILL.md", "claude/skills/ingesta-cerebro/SKILL.md",
                  "claude/skills/sintesis-cerebro/SKILL.md", "cerebro/sistema/kit/LEEME.md", "cerebro/sistema/kit/plantilla-nota.md",
                  "cerebro/sistema/kit/taxonomia.md", "cerebro/mocs/MOC - Inicio.md", "cerebro/mocs/MOC - ventas.md"):
            self.assertIn(r, rutas)
        si = {r: s for _, r, _, s, *_ in plan.contenidos(self.cfg, K)}
        self.assertEqual(si["cerebro/mocs/MOC - Inicio.md"], "conservar")    # una vez creado, es del coordinador
        self.assertEqual(si["cerebro/sistema/kit/taxonomia.md"], "reemplazar")
        self.assertIn("cerebro/2-areas/ventas", cerebro.carpetas(self.cfg))
        self.assertNotIn("cerebro/2-areas/auditor", cerebro.carpetas(self.cfg))

    def test_contenidos_estables(self):
        """El plan no puede cambiar de un día a otro (los generados no llevan la fecha de hoy)."""
        a = {r: t for _, r, _, _, _, t in plan.contenidos(self.cfg, K)}
        with mock.patch.object(cerebro.datetime, "date", wraps=datetime.date) as d:
            d.today.return_value = datetime.date(2030, 1, 1)
            b = {r: t for _, r, _, _, _, t in plan.contenidos(self.cfg, K)}
        self.assertEqual(a, b)

    def test_sin_cerebro_en_config(self):
        c = config.Cfg(copy.deepcopy(EJ), self.cfg.raiz)
        rutas = {r for _, r, *_ in plan.contenidos(c, K)}
        self.assertIn("cerebro/mocs/MOC - Inicio.md", rutas)
        self.assertFalse(any(r.startswith("cerebro/mocs/MOC - ") and not r.endswith("Inicio.md") for r in rutas))


if __name__ == "__main__":
    unittest.main()
