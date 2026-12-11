import os, unittest
from base import ConRaiz
from eco_kit.comun import memoria, handoff, estado, buscador, fichas, avisar


class Memoria(ConRaiz):
    def setUp(self):
        super().setUp()
        self.enviados = []
        avisar.enviar = lambda cfg, t, **kw: self.enviados.append(t) or True
        self.ind = os.path.join(self.cfg.memoria("ventas"), "MEMORY.md")
        with open(self.ind, "a") as f:
            f.write("".join(f"- [Tema {i}](tema_{i}.md): gancho\n" for i in range(12)))
        memoria.iniciar(self.cfg)

    def test_9_guardia_avisa_y_aceptar_limpia(self):
        self.assertEqual(memoria.guardia(self.cfg), [])
        txt = open(self.ind).read().splitlines(True)
        self.escribir(self.ind, "".join(l for l in txt if not any(f"tema_{i}.md" in l for i in range(6))))
        p = memoria.guardia(self.cfg)
        self.assertEqual([c for c, _ in p], ["memoria-perdida-ventas"])
        self.assertIn("perdió 6 enlaces", p[0][1])
        self.assertEqual(len(self.enviados), 1)
        self.assertEqual(len(memoria.guardia(self.cfg)), 1)       # sigue avisado, sin mandar otro mensaje
        self.assertEqual(len(self.enviados), 1)
        self.assertEqual(memoria.guardia(self.cfg, aceptar="ventas"), [])
        self.assertEqual(memoria.guardia(self.cfg), [])
        self.assertTrue(any(t.startswith("Resuelto") for t in self.enviados))

    def test_tope_del_indice(self):
        with open(self.ind, "a") as f:
            f.write("- relleno\n" * 250)
        self.assertIn("memoria-tope-ventas", [c for c, _ in memoria.guardia(self.cfg)])

    def test_10_reponer_borrada(self):
        m = os.path.join(self.cfg.memoria("ventas"), "cliente_x.md")
        self.escribir(m, "contenido original\n")
        memoria.guardia(self.cfg)
        os.remove(m)
        memoria.guardia(self.cfg)            # el borrado queda en el git
        memoria.reponer(self.cfg, m)
        self.assertEqual(open(m).read(), "contenido original\n")

    def test_git_no_guarda_credenciales_ni_transcripciones(self):
        self.escribir(self.cfg.r("credenciales", "ventas.modelo"), "x")
        self.escribir(os.path.join(os.path.dirname(self.cfg.memoria("ventas")), "sesion.jsonl"), "{}")
        memoria.guardia(self.cfg)
        archivos = memoria.git(self.cfg, "ls-files").stdout
        self.assertIn("config.json", archivos)
        self.assertIn("MEMORY.md", archivos)
        self.assertNotIn("credenciales", archivos)
        self.assertNotIn(".jsonl", archivos)


class Handoff(ConRaiz):
    def test_revisar(self):
        self.assertEqual(handoff.revisar_uno(self.cfg, "ventas"), [])
        r = handoff.ruta(self.cfg, "ventas")
        self.escribir(r, "## Hecho\n- algo\n")
        p = handoff.revisar_uno(self.cfg, "ventas")
        self.assertIn("falta la sección pendiente", p)
        self.assertIn("falta la línea description:", p)
        buena = open(handoff.ruta(self.cfg, "auditor")).read()
        self.escribir(r, buena + "\nclave: sk-" "ant-" + "b" * 30 + "\n")
        self.assertTrue(any("forma de credencial" in x for x in handoff.revisar_uno(self.cfg, "ventas")))

    def test_inyectar(self):
        self.assertTrue(handoff.inyectar(self.cfg, "ventas").startswith("[ECO handoff]"))


class Estado(ConRaiz):
    def test_publicar(self):
        self.escribir(self.cfg.r("cerebro", "estado_vigente.md"),
                      "# Estado\n- [verde] Web\n- [rojo] Correo caído desde el 14\n- [amarillo] Dominio vence el 30\n")
        self.assertEqual(sorted(estado.publicar(self.cfg)), sorted(self.cfg.nombres()))
        txt = open(os.path.join(self.cfg.memoria("auditor"), "MEMORY.md")).read()
        self.assertIn("- [rojo] Correo caído desde el 14", txt)
        self.assertNotIn("- [verde] Web", txt)
        self.assertLess(txt.index("[rojo]"), txt.index("[amarillo]"))
        estado.publicar(self.cfg)
        self.assertEqual(open(os.path.join(self.cfg.memoria("auditor"), "MEMORY.md")).read().count(estado.INI), 1)


class Buscador(ConRaiz):
    def test_11_frase_sembrada_y_base_danada(self):
        m = os.path.join(self.cfg.memoria("ventas"), "proveedor.md")
        self.escribir(m, "---\nname: proveedor\n---\n\n## Condiciones\nEl proveedor Maderas del Río entrega los miércoles.\n")
        self.escribir(os.path.join(self.cfg.memoria("coordinador"), "secreto.md"), "## Nota\nmiércoles de directorio\n")
        self.escribir(self.cfg.r("cerebro", "decisiones", "d1.md"), "## Decisión\nNo se trabaja los miercoles feriados.\n")
        res = buscador.buscar(self.cfg, "MIERCOLES rio")
        self.assertEqual(res[0][0], m)
        solo_ventas = buscador.buscar(self.cfg, "miércoles", buscador.fuentes_de(self.cfg, "ventas"))
        self.assertEqual({f for _, f, *_ in solo_ventas}, {"ventas", "cerebro"})
        self.assertIsNone(buscador.fuentes_de(self.cfg, "auditor"))
        os.remove(m)
        self.assertEqual([r for r in buscador.buscar(self.cfg, "Maderas")], [])
        with open(buscador._base(self.cfg), "wb") as f:
            f.write(b"esto no es una base" * 100)
        for sufijo in ("-wal", "-shm"):
            if os.path.exists(buscador._base(self.cfg) + sufijo):
                os.remove(buscador._base(self.cfg) + sufijo)
        self.assertEqual(buscador.main(["miércoles"]), 1)

    def test_superada_va_al_final(self):
        self.escribir(os.path.join(self.cfg.memoria("ventas"), "precio_v1.md"), "---\nsuperada_por: \"[[precio_v2]]\"\n---\n## Precio\nprecio tarifa tarifa tarifa 100\n")
        self.escribir(os.path.join(self.cfg.memoria("ventas"), "precio_v2.md"), "## Precio\nprecio tarifa 120\n")
        res = buscador.buscar(self.cfg, "tarifa")
        self.assertTrue(res[0][0].endswith("precio_v2.md"))
        self.assertTrue(res[1][4])


class Fichas(ConRaiz):
    def test_generar(self):
        f = fichas.generar(self.cfg)
        self.assertIn("cerebro/personas/luis.md", f)
        self.assertIn("**Reporta a:** Ana Pérez", f["cerebro/personas/luis.md"])
        self.assertNotIn("100000002", f["cerebro/personas/luis.md"])


class Avisos(ConRaiz):
    def test_repeticion_y_resuelto(self):
        enviados = []
        avisar.enviar = lambda cfg, t, **kw: enviados.append(t) or True
        t0 = 1_000_000
        self.assertTrue(avisar.problema(self.cfg, "x", "disco lleno", t0))
        self.assertFalse(avisar.problema(self.cfg, "x", "disco lleno", t0 + 600))
        self.assertTrue(avisar.problema(self.cfg, "x", "disco lleno", t0 + 3700))
        self.assertFalse(avisar.problema(self.cfg, "x", "disco lleno", t0 + 5 * 3600))
        self.assertTrue(avisar.problema(self.cfg, "x", "disco lleno", t0 + 6 * 3600 + 5))
        self.assertFalse(avisar.bien(self.cfg, "x"))
        self.assertTrue(avisar.bien(self.cfg, "x"))
        self.assertEqual(len(enviados), 4)
        self.assertFalse(avisar.bien(self.cfg, "x"))


if __name__ == "__main__":
    unittest.main()
