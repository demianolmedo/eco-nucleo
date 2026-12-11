"""NexOS, pedido 3: el hilo entre motores (comun/relevo.py). Los tres casos del "hecho cuando" (motor nuevo, motor que vuelve,
hilo vacío) y los bordes: sin cambio de motor, topes, handoff viejo, resumen del modelo local que falla y la orden `eco relevo`."""
import json, os, subprocess, time
from base import ConRaiz, K
from eco_kit.comun import relevo, estado


HANDOFF_REAL = """---
name: handoff_latest
description: "Cotizaciones de Acme"
---

## Hecho
- Cotización a Acme enviada.

## Pendiente
- Llamar a Acme el lunes.
"""


class Relevo(ConRaiz):
    def setUp(self):
        super().setUp()
        self.escribir(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md"), HANDOFF_REAL)

    def turno(self, motor, i):
        return relevo.anotar_turno(self.cfg, "ventas", motor, f"pedido {i}", f"respuesta {i}", pasos=[f"paso {i}"])

    def test_hilo_vacio_no_hay_relevo(self):
        self.assertIsNone(relevo.armar(self.cfg, "ventas", "codex"))
        self.assertEqual(relevo.ultimo_visto(self.cfg, "ventas", "codex"), 0)

    def test_sin_cambio_de_motor_no_hay_relevo(self):
        for i in range(3):
            self.turno("claude", i)
        self.assertIsNone(relevo.armar(self.cfg, "ventas", "claude"))   # sigue con su sesión nativa: cero costo

    def test_motor_nuevo_recibe_los_ultimos_6_textuales(self):
        estado.reemplazar(self.cfg, "Cobros", "rojo", "Cobros con tarjeta caídos")
        for i in range(1, 10):
            self.turno("claude", i)
        t = relevo.armar(self.cfg, "ventas", "codex", punteros=[("cerebro/precios.md", "lista de precios 2026"), "memoria/acme.md"] * 3)
        print("\n" + t)
        self.assertTrue(t.startswith("[Relevo] Sigues una conversación que venía con otro motor (claude)"))
        self.assertIn("## Handoff\n### Hecho\n- Cotización a Acme enviada.", t)   # sin frontmatter y un nivel abajo
        self.assertNotIn("name: handoff_latest", t)
        self.assertIn("## Últimos turnos (6)", t)
        self.assertNotIn("pedido 3\n", t)
        for i in range(4, 10):
            self.assertIn(f"Pedido: pedido {i}\nRespuesta: respuesta {i}\nPasos: paso {i}", t)
        self.assertIn("Hay 3 turnos anteriores", t)
        self.assertIn("[rojo] Cobros con tarjeta caídos", t)
        self.assertEqual(t.count("\n- cerebro/precios.md") + t.count("\n- memoria/acme.md"), 4)   # tope de 4 punteros

    def test_motor_que_vuelve_recibe_solo_lo_que_no_vio(self):
        for i in range(1, 4):
            self.turno("claude", i)
        for i in range(4, 6):
            self.turno("codex", i)
        self.assertEqual(relevo.ultimo_visto(self.cfg, "ventas", "claude"), 3)
        t = relevo.armar(self.cfg, "ventas", "claude")
        print("\n" + t)
        self.assertIn("Vuelves a esta conversación: desde tu último turno (3) siguió codex", t)
        self.assertIn("## Últimos turnos (2)", t)
        self.assertIn("pedido 4", t)
        self.assertIn("pedido 5", t)
        self.assertNotIn("pedido 3", t)
        self.assertNotIn("## Handoff", t)   # el handoff no cambió desde su último turno: no se repite
        hf = os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md")
        os.utime(hf, (time.time() + 5, time.time() + 5))   # se reescribió después
        self.assertIn("## Handoff", relevo.armar(self.cfg, "ventas", "claude"))
        # y con --visto explícito (la sesión nativa se perdió): todo lo posterior a ese turno
        self.assertIn("pedido 2", relevo.armar(self.cfg, "ventas", "claude", visto=1))

    def test_el_handoff_de_plantilla_no_va(self):
        """Nota de Opus (9-dic): el de la instalación son ~80 fichas de ruido en cada cambio de motor."""
        import shutil
        shutil.copy(os.path.join(K, "plantillas", "memoria", "handoff_latest.md"), self.cfg.memoria("ventas"))
        self.turno("claude", 1)
        t = relevo.armar(self.cfg, "ventas", "codex")
        self.assertNotIn("## Handoff", t)
        self.assertNotIn("Agente instalado", t)
        self.assertIn("## Últimos turnos (1)", t)
        self.assertTrue(relevo.es_de_plantilla(open(relevo.PLANTILLA_HANDOFF).read().replace("\n", "\r\n")))
        self.assertFalse(relevo.es_de_plantilla(HANDOFF_REAL))

    def test_partes_con_tope_de_400_y_handoff_viejo_afuera(self):
        relevo.anotar_turno(self.cfg, "ventas", "claude", "a" * 1000, "b" * 1000)
        viejo = time.time() - 72 * 3600
        os.utime(os.path.join(self.cfg.memoria("ventas"), "handoff_latest.md"), (viejo, viejo))
        t = relevo.armar(self.cfg, "ventas", "local")
        self.assertIn("Pedido: " + "a" * 399 + "…", t)
        self.assertNotIn("a" * 400, t)
        self.assertNotIn("## Handoff", t)

    def test_resumen_del_modelo_local_y_si_falla(self):
        for i in range(1, 9):
            self.turno("claude", i)
        t = relevo.armar(self.cfg, "ventas", "codex", resumir=lambda x: "palabra " * 300)
        self.assertIn("## Antes (resumen de 2 turnos)", t)
        self.assertEqual(t.split("## Antes (resumen de 2 turnos)\n")[1].split("\n")[0].count("palabra"), 150)

        def roto(x):
            raise TimeoutError

        t = relevo.armar(self.cfg, "ventas", "codex", resumir=roto)
        self.assertNotIn("## Antes", t)
        self.assertIn("## Últimos turnos (6)", t)

    def test_registro_en_conversaciones_y_validaciones(self):
        n = self.turno("claude", 1)
        self.assertEqual(n, 1)
        hoy = time.strftime("%Y-%m-%d")
        conv = open(os.path.join(self.cfg.r("conversaciones"), "ventas", hoy + ".md")).read()
        self.assertIn("ventas (claude, turno 1)", conv)
        self.assertEqual(oct(os.stat(relevo._ruta(self.cfg, "ventas")).st_mode & 0o777), "0o600")
        with open(relevo._ruta(self.cfg, "ventas"), "a") as f:
            f.write('{"n": 2, "mot')                            # corte a mitad de escritura
        self.assertEqual(self.turno("codex", 2), 2)
        for mal in (("intruso", "claude"), ("ventas", "../x"), ("ventas", "")):
            with self.assertRaises(ValueError):
                relevo.anotar_turno(self.cfg, mal[0], mal[1], "p", "r")

    def test_orden_eco_relevo(self):
        json.dump(json.load(open(self.cfg.r("config.json"))), open(self.cfg.r("config.json"), "w"))
        env = {**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        eco = os.path.join(K, "eco")
        r = subprocess.run([eco, "relevo", "turno", "ventas", "claude"], input=json.dumps({"pedido": "hola", "respuesta": "chau"}),
                           capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "1"), r.stderr)
        r = subprocess.run([eco, "relevo", "armar", "ventas", "codex"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Pedido: hola", r.stdout)
        r = subprocess.run([eco, "relevo", "armar", "ventas", "claude"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        r = subprocess.run([eco, "relevo", "armar", "ventas"], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    import unittest
    unittest.main()


class Historial(ConRaiz):
    """Sección Conversaciones: todo pedido queda anotado, también el que falló, pidió permiso o recibió "Ahora no"."""
    def test_canal_estado_e_id(self):
        from eco_kit.comun import relevo
        n1 = relevo.anotar_turno(self.cfg, "ventas", "claude", "hacé el informe", "listo", canal="isla", id_="p-1")
        n2 = relevo.anotar_turno(self.cfg, "ventas", "directo", "abrí firefox", "", canal="isla", estado="fallo", id_="p-2", error="no está instalado")
        relevo.anotar_turno(self.cfg, "ventas", "claude", "borrá todo", "", canal="telegram", estado="pide_permiso", id_="p-3")
        relevo.anotar_turno(self.cfg, "ventas", "claude", "borrá todo", "", canal="telegram", estado="ahora_no", id_="p-3")
        t = relevo.turnos(self.cfg, "ventas")
        self.assertEqual([x.get("estado", "hecho") for x in t], ["hecho", "fallo", "pide_permiso", "ahora_no"])
        self.assertEqual((t[1]["error"], t[1]["motor"], t[2]["canal"]), ("no está instalado", "directo", "telegram"))
        with self.assertRaises(ValueError):
            relevo.anotar_turno(self.cfg, "ventas", "claude", "x", "", estado="raro")
        with self.assertRaises(ValueError):
            relevo.anotar_turno(self.cfg, "ventas", "claude", "x", "", canal="fax")
        # el relevo entre motores lleva solo lo respondido
        bloque = relevo.armar(self.cfg, "ventas", "codex") or ""
        self.assertIn("hacé el informe", bloque)
        self.assertNotIn("abrí firefox", bloque)


class Directo(ConRaiz):
    def test_lo_directo_no_es_un_cambio_de_motor(self):
        """Un pedido directo ("subí el volumen", sin motor) no hace que el próximo pedido al motor de siempre arme un relevo."""
        relevo.anotar_turno(self.cfg, "coordinador", "local", "¿qué hay para hoy?", "Dos reuniones", canal="isla")
        relevo.anotar_turno(self.cfg, "coordinador", "directo", "subí el volumen", "Listo", canal="voz")
        self.assertIsNone(relevo.armar(self.cfg, "coordinador", "local"))
        relevo.anotar_turno(self.cfg, "coordinador", "claude", "armá el informe", "Hecho", canal="agente")
        self.assertIn("armá el informe", relevo.armar(self.cfg, "coordinador", "local") or "")
        self.assertNotIn("subí el volumen", relevo.armar(self.cfg, "coordinador", "local") or "")
