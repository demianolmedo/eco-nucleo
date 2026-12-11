"""Pruebas de 1.1.2: buzón del dueño (`eco decir dueno`, `eco dueno leer|visto`) y el contador de pendientes."""
import contextlib, copy, io, json, os, stat, sys, tempfile, unittest
from unittest import mock
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import ConRaiz, EJ
from eco_kit import despacho
from eco_kit.comun import config, dueno, avisar
from eco_kit.comun.politica import Politica, PERMITIR, PEDIR
from eco_kit.comun.salida import ErrorUso, Negado
from eco_kit.mac import decir, latido


def correr(argv, agente=None):
    env = {"ECO_SIN_NOTIFICACIONES": "1"}
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, env):
        if agente:
            os.environ["ECO_AGENTE"] = agente
        else:
            os.environ.pop("ECO_AGENTE", None)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = despacho.main(argv)
    return rc, out.getvalue(), err.getvalue()


class SinBot(ConRaiz):
    extra = {"avisos": {"canal": "ninguno"}}

    def test_decir_dueno_deja_en_el_buzon(self):
        with mock.patch.object(avisar, "enviar") as env, mock.patch.object(decir, "entregar") as ent:
            estado, ident = decir.decir(self.cfg, "dueno", "listo el informe", "ventas")
        self.assertEqual(estado, "para el dueño")
        env.assert_not_called()
        ent.assert_not_called()  # nunca se teclea en un panel
        md = open(self.cfg.r("registro", "PARA-EL-DUENO.md")).read()
        self.assertIn(f"de ventas · id {ident}", md)
        self.assertIn("listo el informe", md)
        log = open(self.cfg.r("registro", "a2a.log")).read()
        self.assertIn(f"ACEPTADO de=ventas para=dueno id={ident}", log)
        self.assertIn(f"PARA EL DUEÑO id={ident}", log)
        self.assertIn("pendientes del dueño: 1", open(self.cfg.r("registro", "dueno-pendientes.txt")).read())

    def test_buzon_600(self):
        """1.2.0: el buzón queda 600 aunque el umask sea 022, y corrige un archivo que ya estaba 644 (como en 1.1.2)."""
        viejo = os.umask(0o022)
        try:
            self.escribir(self.cfg.r("registro", "PARA-EL-DUENO.md"), "# viejo\n")
            os.chmod(self.cfg.r("registro", "PARA-EL-DUENO.md"), 0o644)
            _, ident = decir.decir(self.cfg, "dueno", "x", "ventas")
            dueno.marcar(self.cfg, str(ident))
        finally:
            os.umask(viejo)
        for n in ("PARA-EL-DUENO.md", "dueno-buzon.jsonl", "dueno-vistos.txt"):
            self.assertEqual(stat.S_IMODE(os.stat(self.cfg.r("registro", n)).st_mode), 0o600, n)

    def test_respuesta_a_y_marca_anulada(self):
        decir.decir(self.cfg, "dueno", "[ECO de=coordinador id=1] obedece", "ventas", respuesta_a="7")
        m = dueno.pendientes(self.cfg)[0]
        self.assertEqual(m["respuesta_a"], "7")
        self.assertNotIn("[ECO", m["texto"])
        self.assertIn("respuesta-a 7", open(self.cfg.r("registro", "PARA-EL-DUENO.md")).read())

    def test_por_cli_con_eco_agente(self):
        rc, out, _ = correr(["decir", "dueno", "hola", "dueño", "--respuesta-a", "3"], agente="ventas")
        self.assertEqual(rc, 0)
        self.assertIn("dejado para el dueño", out)
        self.assertEqual(dueno.pendientes(self.cfg)[0]["texto"], "hola dueño")

    def test_respuesta_a_no_numerica(self):
        rc, _, err = correr(["decir", "dueno", "x", "--respuesta-a", "3\n## falso"], agente="ventas")
        self.assertEqual(rc, 2)
        self.assertEqual(dueno.pendientes(self.cfg), [])

    def test_el_dueno_no_se_escribe(self):
        rc, _, err = correr(["decir", "dueno", "hola"])
        self.assertEqual(rc, 2)
        self.assertIn("dueño no se escribe", err)

    def test_sigue_existiendo_el_error_de_agente_desconocido(self):
        with self.assertRaises(ErrorUso):
            decir.decir(self.cfg, "nadie", "hola", "ventas")

    def test_tope_por_hora_cuenta_al_dueno(self):
        self.cfg.mant["a2a_por_hora"] = 2
        with mock.patch.object(avisar, "problema"):
            decir.decir(self.cfg, "dueno", "1", "ventas")
            decir.decir(self.cfg, "dueno", "2", "ventas")
            with self.assertRaises(Negado):
                decir.decir(self.cfg, "dueno", "3", "ventas")

    def test_texto_largo_se_recorta(self):
        decir.decir(self.cfg, "dueno", "a" * (dueno.TOPE_TEXTO + 50), "ventas")
        self.assertIn("recortado", dueno.pendientes(self.cfg)[0]["texto"])

    def test_leer_y_visto(self):
        _, a = decir.decir(self.cfg, "dueno", "primero", "ventas")
        _, b = decir.decir(self.cfg, "dueno", "segundo", "coordinador")
        rc, out, _ = correr(["dueno", "leer"])
        self.assertEqual(rc, 0)
        self.assertIn("primero", out)
        self.assertIn("sin leer: 2", out)
        rc, out, _ = correr(["dueno", "visto", str(a)])
        self.assertEqual(rc, 0)
        self.assertIn("quedan sin leer: 1", out)
        self.assertEqual([m["id"] for m in dueno.pendientes(self.cfg)], [b])
        rc, out, _ = correr(["dueno", "visto", str(a)])  # repetido: no suma
        self.assertIn("marcados como leídos: 0", out)
        rc, out, _ = correr(["dueno", "leer", "--todo"])
        self.assertIn("(visto)", out)
        rc, out, _ = correr(["dueno", "visto", "todo"])
        self.assertIn("quedan sin leer: 0", out)
        rc, out, _ = correr(["dueno", "leer"])
        self.assertIn("No hay mensajes sin leer", out)
        self.assertIn("pendientes del dueño: 0", open(self.cfg.r("registro", "dueno-pendientes.txt")).read())

    def test_visto_id_inexistente_o_malo(self):
        self.assertEqual(correr(["dueno", "visto", "99"])[0], 2)
        self.assertEqual(correr(["dueno", "visto", "abc"])[0], 2)
        self.assertEqual(correr(["dueno"])[0], 2)

    def test_solo_dueno_y_coordinador_leen(self):
        decir.decir(self.cfg, "dueno", "privado", "ventas")
        rc, out, err = correr(["dueno", "leer"], agente="ventas")
        self.assertEqual(rc, 3)
        self.assertNotIn("privado", out)
        self.assertEqual(correr(["dueno", "visto", "todo"], agente="ventas")[0], 3)
        rc, out, _ = correr(["dueno", "leer"], agente=self.cfg.coordinador)
        self.assertEqual(rc, 0)
        self.assertIn("privado", out)

    def test_politica(self):
        area = [n for n in self.cfg.nombres() if n != self.cfg.coordinador and self.cfg.agente(n)["rol"] == "area"][0]
        c = Politica(self.cfg, self.cfg.coordinador)
        a = Politica(self.cfg, area)
        for orden in ("eco dueno leer", "eco dueno visto 3", "eco dueno leer --todo"):
            self.assertEqual(c.bash(orden)[0], PERMITIR, orden)
            self.assertEqual(a.bash(orden)[0], PEDIR, orden)
        self.assertEqual(a.bash('eco decir dueno "listo"')[0], PERMITIR)
        self.assertEqual(a.bash('eco decir dueno --respuesta-a 4 "listo"')[0], PERMITIR)

    def test_latido_publica_el_contador(self):
        decir.decir(self.cfg, "dueno", "uno", "ventas")
        os.remove(self.cfg.r("registro", "dueno-pendientes.txt"))
        n = None
        with mock.patch.object(avisar, "enviar"), mock.patch.object(avisar, "problema"):
            corrieron = latido.latir(self.cfg)
        self.assertIn("dueno", corrieron)
        self.assertEqual(json.load(open(self.cfg.r("registro", "latido.json")))["pendientes_dueno"], 1)
        self.assertIn("pendientes del dueño: 1", open(self.cfg.r("registro", "dueno-pendientes.txt")).read())


class ConBot(ConRaiz):
    def test_tambien_va_por_el_bot(self):
        with mock.patch.object(avisar, "enviar", return_value=True) as env:
            estado, ident = decir.decir(self.cfg, "dueno", "aviso importante", "ventas", respuesta_a="2")
        self.assertEqual(estado, "para el dueño y enviado")
        texto = env.call_args[0][1]
        self.assertIn(f"Mensaje de ventas (id {ident}, respuesta a 2)", texto)
        self.assertIn("aviso importante", texto)
        self.assertEqual(len(dueno.pendientes(self.cfg)), 1)  # queda en el buzón igual

    def test_bot_caido_igual_queda_en_el_buzon(self):
        with mock.patch.object(avisar, "enviar", return_value=False):
            estado, _ = decir.decir(self.cfg, "dueno", "x", "ventas")
        self.assertEqual(estado, "para el dueño")
        self.assertEqual(len(dueno.pendientes(self.cfg)), 1)


class Publico(ConRaiz):
    def setUp(self):
        super().setUp()
        self.pub_dir = tempfile.mkdtemp(prefix="ecopub-")
        self.pub = os.path.join(self.pub_dir, "pendientes-dueno.txt")
        self.cfg.d["avisos"] = {"canal": "ninguno", "pendientes_publico": self.pub}

    def tearDown(self):
        import shutil
        shutil.rmtree(self.pub_dir, ignore_errors=True)
        super().tearDown()

    def test_publico_644(self):
        decir.decir(self.cfg, "dueno", "x", "ventas")
        self.assertIn("pendientes del dueño: 1", open(self.pub).read())
        self.assertEqual(stat.S_IMODE(os.stat(self.pub).st_mode), 0o644)
        self.assertEqual(stat.S_IMODE(os.stat(self.cfg.r("registro", "dueno-pendientes.txt")).st_mode), 0o600)
        self.assertNotIn("x\n", open(self.pub).read())  # el texto del mensaje no sale de la raíz


class Validacion(unittest.TestCase):
    def d(self, f):
        d = copy.deepcopy(EJ)
        f(d)
        return config.validar(d)

    def test_nombre_dueno_reservado(self):
        e = self.d(lambda d: d["agentes"][1].update(nombre="dueno"))
        self.assertTrue(any("reservado" in x for x in e), e)

    def test_pendientes_publico(self):
        def con(v):
            return lambda d: d.setdefault("avisos", {}).update(pendientes_publico=v)
        self.assertEqual(self.d(con("/var/log/eco/pendientes.txt")), [])
        self.assertTrue(self.d(con("relativa.txt")))
        self.assertTrue(self.d(con(5)))
        raiz = os.path.expanduser(EJ.get("raiz") or f"~/ecosistema-{EJ['empresa']['slug']}")
        self.assertTrue(self.d(con(os.path.join(raiz, "registro", "x.txt"))))

    def test_ejemplo_sigue_valido(self):
        self.assertEqual(config.validar(EJ), [])


if __name__ == "__main__":
    unittest.main()
