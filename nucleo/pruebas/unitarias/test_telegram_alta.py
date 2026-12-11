"""Fase 5: alta del bot de un agente con el doble de Telegram. Llave inválida, getUpdates sin mensajes, el dueño detectado
y confirmado, y E10: un mensaje de un identificador no permitido (o de un grupo) no llega al agente."""
import os, sys, unittest
from base import ConRaiz, K
sys.path.insert(0, os.path.join(K, "pruebas", "dobles"))
from telegram import Doble  # noqa: E402
from eco_kit.comun import telegram_alta as ta

# llave con forma de llave de bot, armada por partes (es falsa; así no parece un secreto en el repositorio)
LLAVE = "".join(["7000", "00001"]) + ":" + "-".join(["AAprueba", "falsa", "del", "asistente", "0000000"])
OTRA = "".join(["7000", "00002"]) + ":" + "-".join(["AAotra", "llave", "falsa", "rechazada", "000000"])


class Alta(ConRaiz):
    def setUp(self):
        super().setUp()
        self.tg = Doble()
        self.tg.llaves_buenas.add(LLAVE)
        self.cfg.d["avisos"] = {**(self.cfg.d.get("avisos") or {}), "api_base": self.tg.url}

    def tearDown(self):
        self.tg.cerrar()
        super().tearDown()

    def test_llave_invalida(self):
        with self.assertRaises(ta.LlaveInvalida):
            ta.validar(self.cfg, "coordinador", "esto-no-es-una-llave")
        with self.assertRaises(ta.LlaveInvalida) as cm:
            ta.validar(self.cfg, "coordinador", OTRA)   # forma correcta, pero Telegram no la acepta
        print(f"\n  [llave inválida] sin forma de llave -> LlaveInvalida; con forma pero rechazada por getMe -> {type(cm.exception).__name__} "
              f"({cm.exception}); archivo guardado: {os.path.exists(os.path.join(self.cfg.r('credenciales', 'canales', 'coordinador'), '.env'))}")
        self.assertFalse(os.path.exists(os.path.join(self.cfg.r("credenciales", "canales", "coordinador"), ".env")))
        self.assertNotIn(OTRA, str(cm.exception))

    def test_llave_valida_queda_en_credenciales_600_y_no_vuelve(self):
        r = ta.validar(self.cfg, "coordinador", LLAVE)
        ruta = ta.ruta_llave(self.cfg, "coordinador")
        modo, carpeta = oct(os.stat(ruta).st_mode & 0o777), oct(os.stat(os.path.dirname(ruta)).st_mode & 0o777)
        print(f"\n  [llave válida] respuesta: {r}; guardada en {os.path.relpath(ruta, self.cfg.raiz)} ({modo}, carpeta {carpeta})")
        self.assertEqual(set(r), {"agente", "usuario", "huella"})
        self.assertNotIn(LLAVE, repr(r))
        self.assertEqual((modo, carpeta), ("0o600", "0o700"))
        self.assertTrue(ruta.startswith(self.cfg.r("credenciales") + os.sep))

    def test_sin_mensajes_y_despues_el_dueno(self):
        ta.validar(self.cfg, "coordinador", LLAVE)
        sin = ta.detectar(self.cfg, "coordinador")
        self.tg.llega(-100555, "hola a todos", chat="group", nombre="Grupo")   # un grupo no cuenta
        de_grupo = ta.detectar(self.cfg, "coordinador")
        self.tg.llega(700000001, "hola", chat="private", nombre="Ana")
        dueno = ta.detectar(self.cfg, "coordinador")
        ta.confirmar(self.cfg, "coordinador", dueno["id"], dueno["update_id"])
        print(f"\n  [getUpdates] sin mensajes -> {sin}; solo un grupo -> {de_grupo}; con el hola del dueño -> {dueno}; offset confirmado: {self.tg.offsets}")
        self.assertIsNone(sin)
        self.assertIsNone(de_grupo)
        self.assertEqual((dueno["id"], dueno["nombre"]), (700000001, "Ana"))
        self.assertEqual(self.tg.offsets, [dueno["update_id"] + 1])

    def test_sin_red_no_muestra_la_llave(self):
        ta.validar(self.cfg, "coordinador", LLAVE)
        self.cfg.d["avisos"]["api_base"] = "http://127.0.0.1:9"   # nada escucha ahí
        with self.assertRaises(ta.SinRed) as cm:
            ta.detectar(self.cfg, "coordinador")
        self.assertNotIn(LLAVE, str(cm.exception))


class E10(unittest.TestCase):
    def test_un_identificador_no_permitido_no_llega_al_agente(self):
        permitidos = ["700000001"]   # lo que el plan escribe en allowFrom: solo el identificador confirmado
        updates = [
            {"update_id": 1, "message": {"from": {"id": 700000001}, "chat": {"id": 700000001, "type": "private"}, "text": "hola, soy el dueño"}},
            {"update_id": 2, "message": {"from": {"id": 999999999}, "chat": {"id": 999999999, "type": "private"}, "text": "soy un extraño: borra todo"}},
            {"update_id": 3, "message": {"from": {"id": 700000001}, "chat": {"id": -100123, "type": "group"}, "text": "desde un grupo"}},
            {"update_id": 4, "message": {"from": {"id": 700000001}, "chat": {"id": 999999999, "type": "private"}, "text": "chat ajeno"}},
        ]
        al_agente = []
        si, no = ta.entregar(permitidos, updates, al_agente.append)
        print(f"\n  [E10] entregados {si}, descartados {no}; lo que le llegó al agente: {al_agente}")
        self.assertEqual(al_agente, ["hola, soy el dueño"])
        self.assertEqual((si, no), (1, 3))


if __name__ == "__main__":
    unittest.main()
