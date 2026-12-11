"""Capacidades, fase C1 (NexOS, sección 4c de la spec del ecosistema isla y app, criterio 28b).

El núcleo lee <raíz>/panel/capacidades.json (lo escribe el panel de la isla), descarta la entrada inválida y no el archivo,
lo ignora si es un enlace o si cualquiera puede escribirlo, no lee otra versión, y sin el archivo (o con más de 15 minutos
sin tocarse) da "sin_datos" y solo las herramientas de fábrica. La app de escritorio no cambia."""
import json, os, time
from unittest import mock
from base import ConRaiz
from servicio_base import ConServicio
from eco_kit.comun import capacidades, herramientas, sesiones, apedido
from eco_kit.mcp import equipo as mcp_equipo
from eco_kit.servicio import datos

SECRETO = "sk-" + "prueba-que-no-debe-salir-0123456789"


def entrada(i, **k):
    base = {"id": i, "tipo": "skill", "nombre": i.capitalize(), "nivel": "nexos", "de": "NexOS", "puede": ["hace algo útil"],
            "estado": "prendida", "version": "1.0", "fija": False, "para": "todos"}
    base.update(k)
    return base


def tipico(**extra):
    return {"version": 1, "catalogo_fecha": "2026-12-10", "capacidades": [
        entrada("documentos", puede=["crea y edita textos, planillas y presentaciones"], version="1.2", version_nueva="1.3",
                ultimo_uso="2026-12-10T09:30:00Z", peso_mb=0),
        entrada("computadora", tipo="conector", nombre="Esta computadora", fija=True, version="3.0"),
        entrada("blender", tipo="app", nombre="Blender", nivel="fabricante", de="Fundación Blender", estado="disponible", peso_mb=1200),
    ], "esperando_ok": ["blender", "no-existe"], **extra}


def escribir(cfg, contenido, modo=0o640, hace_s=0):
    os.makedirs(cfg.r("panel"), exist_ok=True)
    r = capacidades.ruta(cfg)
    with open(r, "w") as f:
        f.write(contenido if isinstance(contenido, str) else json.dumps(contenido))
    os.chmod(r, modo)
    t = time.time() - hace_s
    os.utime(r, (t, t))
    return r


class Leer(ConRaiz):
    def test_tipico_y_las_de_fabrica(self):
        escribir(self.cfg, tipico())
        items, isla = capacidades.lista(self.cfg)
        self.assertEqual(isla["estado"], "ok")
        self.assertEqual(isla["catalogo_fecha"], "2026-12-10")
        por = {c["id"]: c for c in items}
        fab = [c for c in items if c["tipo"] == "fabrica"]
        self.assertEqual(len(fab), len(herramientas.catalogo()))
        self.assertTrue(all(c["nivel"] == "nexos" and c["fija"] and c["id"].startswith("fabrica.") for c in fab))
        self.assertTrue(por["blender"]["pide_ok"])
        self.assertTrue(por["documentos"]["hay_actualizacion"])
        self.assertFalse(por["computadora"]["pide_ok"])
        print("\n  capacidades ->", len(items), "| isla:", isla, "| de la isla:", [c["id"] for c in items if c["tipo"] != "fabrica"])

    def test_entrada_invalida_se_descarta_y_las_demas_siguen(self):
        d = tipico()
        d["capacidades"] += [
            entrada("mala1", puede=["baja de https://ejemplo.invalid/x"]),          # una dirección en un texto (28b)
            entrada("mala2", nombre="Ruta /etc/algo"),
            entrada("mala3", de="alguien@correo"),
            entrada("mala4", tipo="plugin"),
            entrada("mala5", para=["ventas"]),                                       # en la versión 1, siempre "todos"
            entrada("documentos"),                                                   # id repetido
            entrada("mala6", puede=["x"] * 7),
            {**entrada("con-campo-nuevo"), "clave": SECRETO, "algo_futuro": 1},     # campos que no conoce: se dejan afuera
        ]
        escribir(self.cfg, d)
        items, isla = capacidades.lista(self.cfg)
        ids = [c["id"] for c in items if c["tipo"] != "fabrica"]
        self.assertEqual(ids, ["documentos", "computadora", "blender", "con-campo-nuevo"])
        self.assertEqual(isla["descartadas"], 7)
        self.assertNotIn(SECRETO, json.dumps(items))
        self.assertNotIn("algo_futuro", json.dumps(items))
        self.assertIn("7 entradas descartadas", open(self.cfg.r("registro", "capacidades.log")).read())

    def test_sin_archivo_da_sin_datos_y_solo_las_de_fabrica(self):
        items, isla = capacidades.lista(self.cfg)
        self.assertEqual(isla["estado"], "sin_datos")
        self.assertTrue(items and all(c["tipo"] == "fabrica" for c in items))

    def test_viejo_de_mas_de_15_minutos_da_sin_datos(self):
        escribir(self.cfg, tipico(), hace_s=16 * 60)
        items, isla = capacidades.lista(self.cfg)
        self.assertEqual(isla["estado"], "sin_datos")
        self.assertTrue(all(c["tipo"] == "fabrica" for c in items))
        escribir(self.cfg, tipico(), hace_s=4 * 60)
        self.assertEqual(capacidades.lista(self.cfg)[1]["estado"], "ok")

    def test_otra_version_no_se_lee_y_lo_dice(self):
        escribir(self.cfg, {**tipico(), "version": 2})
        items, isla = capacidades.lista(self.cfg)
        self.assertEqual(isla["estado"], "version_distinta")
        self.assertTrue(all(c["tipo"] == "fabrica" for c in items))

    def test_enlace_o_escribible_por_cualquiera_se_ignora(self):
        escribir(self.cfg, tipico(), modo=0o666)
        self.assertEqual(capacidades.lista(self.cfg)[1]["estado"], "sin_datos")
        r = escribir(self.cfg, tipico())
        otro = os.path.join(self.tmp, "afuera.json")
        os.replace(r, otro)
        os.symlink(otro, r)
        self.assertEqual(capacidades.lista(self.cfg)[1]["estado"], "sin_datos")
        os.remove(r)
        escribir(self.cfg, "{no es json")
        self.assertEqual(capacidades.lista(self.cfg)[1]["estado"], "sin_datos")

    def test_el_mcp_devuelve_lo_mismo(self):
        escribir(self.cfg, tipico())
        r = mcp_equipo.f_capacidades(self.cfg, "ventas", {})
        self.assertEqual(r["total"], len(capacidades.lista(self.cfg)[0]))
        self.assertEqual(r["isla"]["estado"], "ok")
        self.assertIn("blender", [c["id"] for c in r["capacidades"]])


class AppDeEscritorioNoCambia(ConRaiz):
    def test_estado_sin_isla(self):
        os.environ.pop("ECO_SESIONES", None)
        sesiones._impl = None
        self.assertFalse(capacidades.hay_isla(self.cfg))
        self.assertNotIn("isla", datos.estado(self.cfg, "0.1.0"))
        with mock.patch.object(apedido, "activo", lambda: True):
            self.assertTrue(datos.estado(self.cfg, "0.1.0")["isla"])


class API(ConServicio):
    def test_get_capacidades_paginado_con_filtros(self):
        st, r, _ = self.pedir("GET", "/v1/capacidades")
        self.assertEqual((st, r["isla"]["estado"], r["isla"]["hay_isla"]), (200, "sin_datos", False))
        d = tipico()
        d["capacidades"].append(entrada("mala", puede=["baja de https://ejemplo.invalid"]))
        escribir(self.cfg, d)
        st, r, _ = self.pedir("GET", "/v1/capacidades?tipo=skill&orden=nombre:asc&por_pagina=25")
        self.assertEqual((st, [c["id"] for c in r["items"]]), (200, ["documentos"]))
        self.assertEqual(r["isla"]["descartadas"], 1)
        self.assertTrue(r["isla"]["hay_isla"])
        self.assertIn("fabrica", r["conteos"]["tipo"])
        st, r, _ = self.pedir("GET", "/v1/capacidades?buscar=PRESENTACION")
        self.assertEqual([c["id"] for c in r["items"]], ["documentos"])
        self.assertNotIn("puede_texto", r["items"][0])
        st, r, _ = self.pedir("GET", "/v1/capacidades?nivel=fabricante&estado=disponible")
        self.assertEqual([c["id"] for c in r["items"]], ["blender"])
        st, r, _ = self.pedir("GET", "/v1/capacidades?por_pagina=10&pagina=2")
        self.assertEqual((st, r["pagina"]), (200, 2))
        self.assertNotIn("ejemplo.invalid", json.dumps(self.pedir("GET", "/v1/capacidades?por_pagina=100")[1]))
        print("\n  GET /v1/capacidades ->", r["total"], "en total | isla:", r["isla"])
