"""Ecosistema isla y app (NexOS, fases 1 y 2 del lado del núcleo).

Fase 1: a pedido, un agente sin turno es "listo" (no "dormido"); "pide-permiso" si algo suyo espera el OK del dueño;
"sin-conexion" si el panel dice que la conexión no anda; GET /v1/equipo trae `modo` y `resumen`.
Fase 2: el núcleo lee <raíz>/panel/conexiones.json (lo escribe el panel de la isla) y lo suma, de solo lectura, a
GET /v1/cuentas, a GET /v1/conexiones y a la herramienta ver_conexiones del MCP.
La app de escritorio (sin modo a pedido ni archivo del panel) no cambia."""
import json, os, stat, time
from unittest import mock
from base import ConRaiz
from servicio_base import ConServicio
from eco_kit.comun import apedido, conexiones, sesiones
from eco_kit.mac import decir
from eco_kit.mcp import equipo as mcp_equipo
from eco_kit.servicio import datos

SECRETO = "sk-" + "prueba-que-no-debe-salir-0123456789"


def panel(cfg, contenido, modo=0o640):
    os.makedirs(cfg.r("panel"), exist_ok=True)
    r = conexiones.ruta(cfg)
    with open(r, "w") as f:
        json.dump(contenido, f) if not isinstance(contenido, str) else f.write(contenido)
    os.chmod(r, modo)
    st = os.stat(r)          # el caché mira mtime, tamaño e inodo: se fuerza un mtime distinto en cada escritura
    os.utime(r, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    return r


def tipico(elegida="claude", estado_elegida="lista", **extra):
    return {"version": 1, "elegida": elegida, "conexiones": [
        {"id": "claude", "motor": "claude", "origen": "equipo", "etiqueta": "Claude", "modelo": "Sonnet", "estado": estado_elegida},
        {"id": "codex", "motor": "codex", "origen": "equipo", "etiqueta": "Codex", "estado": "sin-sesion"},
        {"id": "local", "motor": "local", "origen": "incluida", "etiqueta": "Modelo local", "modelo": "qwen3:4b", "estado": "lista"},
        {"id": "acme", "motor": "servidor", "origen": "servidor", "etiqueta": "Servidor de la empresa", "modelo": "llama3.1:8b", "estado": "lista"},
    ], **extra}


class ConApedido(ConRaiz):
    def setUp(self):
        super().setUp()
        self._env = mock.patch.dict(os.environ, {"ECO_SESIONES": "apedido"})
        self._env.start()
        sesiones._impl = None
        self.addCleanup(self._limpiar)

    def _limpiar(self):
        self._env.stop()
        sesiones._impl = None

    def estados(self):
        return {a["nombre"]: a["estado"] for a in datos.equipo(self.cfg)["agentes"]}


class Fase1EstadoReal(ConApedido):
    def test_sin_turno_es_listo_y_el_resumen_lo_cuenta(self):
        eq = datos.equipo(self.cfg)
        self.assertEqual(set(self.estados().values()), {"listo"})
        self.assertEqual(eq["modo"], "apedido")
        self.assertEqual(eq["resumen"]["total"], 3)
        self.assertEqual(eq["resumen"]["listo"], 3)
        apedido.empezar(self.cfg, "ventas", pid=os.getpid())
        decir.decir(self.cfg, "auditor", "revisá esto", "coordinador")
        eq = datos.equipo(self.cfg)
        self.assertEqual(self.estados(), {"coordinador": "listo", "ventas": "trabajando", "auditor": "esperando"})
        self.assertEqual({k: eq["resumen"][k] for k in ("listo", "trabajando", "esperando")}, {"listo": 1, "trabajando": 1, "esperando": 1})
        print("\n  a pedido ->", self.estados(), "| resumen:", eq["resumen"])

    def test_esperando_tu_ok_por_un_pedido_del_nucleo_o_una_tarjeta_de_la_isla(self):
        with open(self.cfg.r("registro", "permisos.json"), "w") as f:
            json.dump({"pedidos": {"P-1": {"agente": "ventas", "estado": "abierto", "herramienta": "Bash"},
                                   "P-2": {"agente": "auditor", "estado": "aprobado", "herramienta": "Bash"}}}, f)
        apedido.empezar(self.cfg, "ventas", pid=os.getpid())   # pidiendo permiso dentro de un turno: se nombra primero
        self.assertEqual(self.estados()["ventas"], "pide-permiso")
        self.assertEqual(self.estados()["auditor"], "listo")
        panel(self.cfg, tipico(esperando_ok=["coordinador", "no-existe"]))
        e = self.estados()
        self.assertEqual(e["coordinador"], "pide-permiso")
        self.assertEqual(datos.equipo(self.cfg)["resumen"]["pide-permiso"], 2)

    def test_sin_conexion_cuando_la_elegida_no_anda_y_vuelve(self):
        panel(self.cfg, tipico(estado_elegida="sin-sesion"))
        self.assertEqual(set(self.estados().values()), {"sin-conexion"})
        apedido.empezar(self.cfg, "ventas", pid=os.getpid())
        self.assertEqual(self.estados()["ventas"], "trabajando")     # un turno en curso sigue siendo trabajo
        apedido.terminar(self.cfg, "ventas")
        panel(self.cfg, tipico())
        self.assertEqual(set(self.estados().values()), {"listo"})
        self.cfg.agente("auditor")["pausado"] = True
        panel(self.cfg, tipico(estado_elegida="error"))
        self.assertEqual(self.estados()["auditor"], "pausa")

    def test_preparando_el_modelo_local_cuenta_como_sin_conexion(self):
        d = tipico(elegida="local")
        d["conexiones"][2].update(estado="preparando", avance=42)
        panel(self.cfg, d)
        self.assertEqual(set(self.estados().values()), {"sin-conexion"})        # todavía no anda
        c = next(x for x in datos.cuentas(self.cfg) if x.get("origen") == "incluida")
        self.assertEqual((c["estado"], c["avance"]), ("preparando", 42))
        mal = tipico()
        mal["conexiones"][2].update(estado="lista", avance=50)               # avance solo con preparando
        mal["conexiones"][1].update(estado="preparando", avance=101)
        res, problemas = conexiones.validar(mal)
        self.assertEqual([c["id"] for c in res["conexiones"]], ["claude", "acme"])
        self.assertEqual(len(problemas), 2)
        d["conexiones"][2]["avance"] = True
        self.assertNotIn("local", [c["id"] for c in conexiones.validar(d)[0]["conexiones"]])

    def test_el_mcp_trae_el_resumen(self):
        r = mcp_equipo.f_equipo(self.cfg, "ventas", {})
        self.assertEqual(r["modo"], "apedido")
        self.assertEqual(r["resumen"]["listo"], 3)


class Fase2Panel(ConRaiz):
    def test_valida_y_descarta_lo_que_no_es_del_formato(self):
        d = tipico()
        d["conexiones"] += [
            {"id": "mala1", "motor": "servidor", "origen": "servidor", "modelo": "http://10.0.0.1:11434", "estado": "lista"},
            {"id": "mala2", "motor": "servidor", "origen": "servidor", "estado": "lista", "clave": SECRETO},
            {"id": "mala3", "motor": "local", "origen": "equipo", "estado": "lista"},
            {"id": "mala4", "motor": "otro", "origen": "equipo", "estado": "lista"},
            {"id": "mala5", "motor": "codex", "origen": "equipo", "estado": "lista", "etiqueta": "usuario@correo"},
            {"id": "Claude", "motor": "codex", "origen": "equipo", "estado": "lista"},
        ]
        panel(self.cfg, d)
        p = conexiones.leer(self.cfg)
        self.assertEqual([c["id"] for c in p["conexiones"]], ["claude", "codex", "local", "acme"])
        self.assertNotIn(SECRETO, json.dumps(p))
        self.assertIn("PANEL", open(self.cfg.r("registro", "conexiones.log")).read())
        self.assertNotIn(SECRETO, open(self.cfg.r("registro", "conexiones.log")).read())

    def test_se_ignora_entero_si_no_es_de_fiar(self):
        panel(self.cfg, {**tipico(), "version": 2})
        self.assertIsNone(conexiones.leer(self.cfg))
        panel(self.cfg, {**tipico(), "servidores": [{"url": "http://x", "clave": SECRETO}]})
        self.assertIsNone(conexiones.leer(self.cfg))
        panel(self.cfg, "{no es json")
        self.assertIsNone(conexiones.leer(self.cfg))
        panel(self.cfg, tipico(), modo=0o666)                                 # cualquiera puede escribirlo
        self.assertIsNone(conexiones.leer(self.cfg))
        r = panel(self.cfg, tipico())
        self.assertIsNotNone(conexiones.leer(self.cfg))
        otro = os.path.join(self.tmp, "afuera.json")
        os.replace(r, otro)
        os.symlink(otro, r)                                                  # un enlace a otro lado
        self.assertIsNone(conexiones.leer(self.cfg))
        os.remove(r)
        self.assertIsNone(conexiones.leer(self.cfg))

    def test_cuentas_suma_las_de_este_equipo_y_el_local_como_incluida(self):
        panel(self.cfg, tipico())
        cs = datos.cuentas(self.cfg)
        por = {c["id"]: c for c in cs}
        self.assertEqual(set(por), {"equipo-claude", "equipo-codex", "incluida-local", "servidor-acme"})
        self.assertEqual(por["incluida-local"]["origen"], "incluida")
        self.assertEqual(por["incluida-local"]["tipo"], "local")
        self.assertEqual(por["equipo-claude"]["origen"], "equipo")
        self.assertTrue(por["equipo-claude"]["elegida"])
        self.assertEqual(por["equipo-claude"]["papel"], "principal")
        self.assertTrue(all(c["solo_lectura"] and "cupo" not in c for c in cs))
        self.assertEqual(por["equipo-claude"]["agentes"], [])   # sin modo a pedido, los agentes usan sus cuentas propias
        with mock.patch.object(apedido, "activo", lambda: True):
            self.assertEqual(datos.cuentas(self.cfg)[0]["agentes"], ["auditor", "coordinador", "ventas"])
        print("\n  cuentas con el panel ->", [(c["id"], c["origen"], c["estado"], c["elegida"]) for c in cs])

    def test_el_mcp_las_lee_sin_secretos(self):
        d = tipico()
        d["conexiones"].append({"id": "mala", "motor": "servidor", "origen": "servidor", "estado": "lista", "clave": SECRETO})
        panel(self.cfg, d)
        with mock.patch.object(apedido, "activo", lambda: True):
            r = mcp_equipo.f_conexiones(self.cfg, "ventas", {})
        self.assertEqual(r["total"], 4)
        self.assertEqual(r["agente_usa"]["ventas"], "equipo-claude")
        self.assertNotIn(SECRETO, json.dumps(r))
        print("\n  ver_conexiones ->", json.dumps(r, ensure_ascii=False)[:300])


class AppDeEscritorioNoCambia(ConRaiz):
    """Sin ECO_SESIONES=apedido y sin panel/conexiones.json, GET /v1/equipo y GET /v1/cuentas salen como antes."""

    def test_equipo_y_cuentas_sin_campos_nuevos(self):
        os.environ.pop("ECO_SESIONES", None)
        sesiones._impl = None
        self.assertFalse(apedido.activo())
        eq = datos.equipo(self.cfg)
        self.assertEqual(set(eq), {"agentes", "despiertos_max", "despiertos", "cerebro"})
        self.assertNotIn("listo", {a["estado"] for a in eq["agentes"]})
        self.assertTrue({a["estado"] for a in eq["agentes"]} <= {"dormido", "detenido", "pausa", "trabajando", "esperando"})
        self.assertEqual(datos.cuentas(self.cfg), [])
        self.assertIsNone(apedido.estado(self.cfg, "ventas"))
        # con el archivo del panel pero sin modo a pedido: el estado del equipo no lo mira
        panel(self.cfg, tipico(estado_elegida="sin-sesion"))
        eq2 = datos.equipo(self.cfg)
        self.assertEqual(set(eq2), set(eq))
        self.assertEqual([a["estado"] for a in eq2["agentes"]], [a["estado"] for a in eq["agentes"]])


class API(ConServicio):
    def test_cuentas_y_conexiones_por_la_api(self):
        st, cs, _ = self.pedir("GET", "/v1/cuentas")
        self.assertEqual((st, cs), (200, []))
        st, r, _ = self.pedir("GET", "/v1/conexiones")
        self.assertEqual((st, r["total"]), (200, 0))
        d = tipico()
        d["conexiones"].append({"id": "mala", "motor": "servidor", "origen": "servidor", "estado": "lista", "clave": SECRETO})
        panel(self.cfg, d)
        st, cs, _ = self.pedir("GET", "/v1/cuentas")
        self.assertEqual(st, 200)
        self.assertEqual({c["origen"] for c in cs}, {"equipo", "incluida", "servidor"})
        st, r, _ = self.pedir("GET", "/v1/conexiones?origen=equipo&orden=etiqueta:asc&por_pagina=25")
        self.assertEqual((st, r["total"], [c["id"] for c in r["items"]]), (200, 2, ["equipo-claude", "equipo-codex"]))
        self.assertEqual(r["conteos"]["origen"], {"equipo": 2, "incluida": 1, "servidor": 1})
        st, r, _ = self.pedir("GET", "/v1/conexiones?buscar=MODELO%20local")
        self.assertEqual([c["id"] for c in r["items"]], ["incluida-local"])
        st, _, _ = self.pedir("DELETE", "/v1/cuentas/equipo-claude")           # solo lectura: no se quita desde el núcleo
        self.assertEqual(st, 404)
        st, _, _ = self.pedir("GET", "/v1/cuentas/incluida-local/cupo")
        self.assertEqual(st, 404)
        todo = json.dumps(self.pedir("GET", "/v1/cuentas")[1]) + json.dumps(self.pedir("GET", "/v1/conexiones")[1])
        self.assertNotIn(SECRETO, todo)
        print("\n  GET /v1/conexiones?origen=equipo ->", [(c["id"], c["estado"]) for c in r["items"]] or "-")
