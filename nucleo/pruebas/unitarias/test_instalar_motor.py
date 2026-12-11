"""Fase 5: instalar el motor sin ejecutar nada antes de verificarlo, y el inicio de sesión con claude-falso.

Dobles: `abrir` sirve el manifest y el binario de mentira; `correr` hace de codesign, spctl y `<binario> install`.
Además, en esta Mac, la firma real: un binario de Apple no pasa el requisito de Anthropic y el Claude Code instalado sí
(solo se lee su firma; nunca se ejecuta ni se modifica)."""
import hashlib, io, json, os, shutil, subprocess, sys, unittest, urllib.error
from base import ConRaiz, K
from eco_kit.motores import instalar

V = instalar.VERSION
BIN = b"\xcf\xfa\xed\xfe binario de prueba, no es Claude Code " * 64


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def red(binario=BIN, caida_en=None, plat="darwin-arm64"):
    """Doble de la red: el manifest de la versión fijada y el binario. `caida_en`: 'manifest' o 'binario'."""
    m = {"version": V, "platforms": {plat: {"binary": "claude", "checksum": hashlib.sha256(binario).hexdigest(), "size": len(binario)}}}
    pedidos = []

    def abrir(url):
        pedidos.append(url)
        assert url.startswith(instalar.BASE + "/"), url
        if url.endswith("/manifest.json"):
            if caida_en == "manifest":
                raise urllib.error.URLError("sin red")
            return Respuesta(json.dumps(m).encode())
        if caida_en == "binario":
            raise urllib.error.URLError("sin red")
        return Respuesta(binario)
    return abrir, pedidos


def corredor(firma_ok=True, spctl_ok=True, install_ok=True):
    llamadas = []

    def correr(orden, **k):
        llamadas.append(list(orden))
        if orden[0] == "codesign":
            ok = firma_ok
        elif orden[0] == "spctl":
            ok = spctl_ok
        elif orden[1:2] == ["install"]:
            assert os.path.exists(orden[0]), "install corre sobre el binario verificado"
            ok = install_ok
        else:
            ok = False
        return subprocess.CompletedProcess(orden, 0 if ok else 1, "", "")
    return correr, llamadas


class Instalar(ConRaiz):
    def _descargas(self):
        d = instalar.carpeta_descargas(self.cfg)
        return sorted(os.listdir(d))

    def test_firma_valida_verifica_antes_de_ejecutar_y_borra_la_descarga(self):
        abrir, pedidos = red()
        correr, llamadas = corredor()
        r = instalar.instalar(self.cfg, abrir=abrir, correr=correr, plat="darwin-arm64")
        orden = [c[0] if c[0] in ("codesign", "spctl") else "install" for c in llamadas]
        print(f"\n  [firma válida] etapa {r['etapa']}; orden de lo que corrió: {orden}; descargas que quedan: {self._descargas()}")
        self.assertEqual(r["etapa"], "listo")
        self.assertEqual(orden, ["codesign", "codesign", "spctl", "install"])   # nada se ejecuta antes de verificar
        self.assertIn(f"-R={instalar.REQUISITO_MAC}", llamadas[1])
        self.assertEqual(llamadas[-1][1:], ["install", V])
        self.assertEqual(self._descargas(), [])
        self.assertEqual(oct(os.stat(instalar.carpeta_descargas(self.cfg)).st_mode & 0o777), "0o700")
        self.assertTrue(all(u.startswith("https://downloads.claude.ai/claude-code-releases/") for u in pedidos))

    def test_firma_invalida_rechazada_no_se_ejecuta_y_se_borra(self):
        abrir, _ = red()
        correr, llamadas = corredor(firma_ok=False)
        r = instalar.instalar(self.cfg, abrir=abrir, correr=correr, plat="darwin-arm64")
        print(f"\n  [firma inválida] etapa {r['etapa']}, error {r['error']} ({r['detalle']}); ¿corrió install?: {any(c[1:2] == ['install'] for c in llamadas)}; "
              f"descargas que quedan: {self._descargas()}")
        self.assertEqual((r["etapa"], r["error"]), ("error", "firma"))
        self.assertFalse(any(c[1:2] == ["install"] for c in llamadas))
        self.assertEqual(self._descargas(), [])

    def test_gatekeeper_que_no_acepta_tambien_rechaza(self):
        abrir, _ = red()
        correr, llamadas = corredor(spctl_ok=False)
        r = instalar.instalar(self.cfg, abrir=abrir, correr=correr, plat="darwin-arm64")
        self.assertEqual((r["etapa"], r["error"]), ("error", "firma"))
        self.assertFalse(any(c[1:2] == ["install"] for c in llamadas))

    def test_sha256_distinto_del_manifest_rechazado(self):
        abrir, _ = red()
        # el binario servido no es el del manifest: alguien lo cambió en el camino
        def abrir_cambiado(url):
            r = abrir(url)
            return r if url.endswith("manifest.json") else Respuesta(BIN[:-1] + b"X")
        correr, llamadas = corredor()
        r = instalar.instalar(self.cfg, abrir=abrir_cambiado, correr=correr, plat="darwin-arm64")
        print(f"\n  [sha256 distinto] etapa {r['etapa']}, error {r['error']} ({r['detalle']}); comandos corridos: {len(llamadas)}")
        self.assertEqual((r["etapa"], r["error"], llamadas), ("error", "firma", []))

    def test_red_caida_error_con_reintento_y_nada_a_medias(self):
        correr, llamadas = corredor()
        abrir, _ = red(caida_en="binario")
        r1 = instalar.instalar(self.cfg, abrir=abrir, correr=correr, plat="darwin-arm64")
        quedan = self._descargas()
        abrir_m, _ = red(caida_en="manifest")
        r0 = instalar.instalar(self.cfg, abrir=abrir_m, correr=correr, plat="darwin-arm64")
        abrir2, _ = red()
        r2 = instalar.instalar(self.cfg, abrir=abrir2, correr=correr, plat="darwin-arm64")   # Reintentar
        print(f"\n  [red caída] al bajar el binario: {r1['etapa']} {r1['error']}, descargas a medias: {quedan}, comandos: {len(llamadas) - 4}; "
              f"al bajar el manifest: {r0['etapa']} {r0['error']}; reintento: {r2['etapa']}")
        self.assertEqual((r1["etapa"], r1["error"], quedan), ("error", "sin-internet", []))
        self.assertEqual((r0["etapa"], r0["error"]), ("error", "sin-internet"))
        self.assertEqual(r2["etapa"], "listo")
        self.assertEqual(sum(1 for c in llamadas if c[1:2] == ["install"]), 1)   # solo el reintento instaló

    def test_descarga_incompleta_es_sin_internet(self):
        abrir, _ = red()
        def corta(url):
            r = abrir(url)
            return r if url.endswith("manifest.json") else Respuesta(BIN[: len(BIN) // 2])
        correr, llamadas = corredor()
        r = instalar.instalar(self.cfg, abrir=corta, correr=correr, plat="darwin-arm64")
        self.assertEqual((r["etapa"], r["error"], llamadas, self._descargas()), ("error", "sin-internet", [], []))

    def test_origen_fijo_y_manifest_de_otra_version(self):
        with self.assertRaises(instalar.ErrorInstalar):
            instalar._abrir_https("https://otro-host.example/claude")
        def abrir(url):
            return Respuesta(json.dumps({"version": "9.9.9", "platforms": {}}).encode())
        with self.assertRaises(instalar.ErrorInstalar) as cm:
            instalar.manifest(V, abrir)
        self.assertEqual(cm.exception.tipo, "instalacion")

    def test_firma_windows(self):
        def ps(salida):
            return lambda o, **k: subprocess.CompletedProcess(o, 0, json.dumps(salida), "")
        ok = instalar.firma_win("C:\\x\\claude.exe", ps({"estado": "Valid", "sujeto": 'CN="Anthropic, PBC", O="Anthropic, PBC", L=San Francisco, C=US'}))
        sin = instalar.firma_win("C:\\x\\claude.exe", ps({"estado": "NotSigned", "sujeto": ""}))
        otro = instalar.firma_win("C:\\x\\claude.exe", ps({"estado": "Valid", "sujeto": "CN=Otra Empresa, O=Otra Empresa"}))
        print(f"\n  [Windows] Valid + Anthropic, PBC -> {ok[0]}; NotSigned -> {sin[0]}; Valid de otro firmante -> {otro[0]}")
        self.assertEqual((ok[0], sin[0], otro[0]), (True, False, False))


@unittest.skipUnless(sys.platform == "darwin", "codesign solo existe en Mac")
class FirmaRealMac(unittest.TestCase):
    def test_binario_de_otro_firmante_no_pasa(self):
        ok, det = instalar.firma_mac("/bin/ls")   # firmado por Apple, no por Anthropic
        print(f"\n  [firma real] /bin/ls (Apple) -> {ok} ({det})")
        self.assertFalse(ok)

    def test_binario_alterado_no_pasa(self):
        import tempfile
        real = os.path.realpath(shutil.which("claude") or "/nonexistent")
        if not os.path.exists(real):
            self.skipTest("no hay Claude Code instalado para copiar")
        d = tempfile.mkdtemp()
        try:
            copia = os.path.join(d, "claude")
            shutil.copy(real, copia)
            ok_copia, _ = instalar.firma_mac(copia)
            with open(copia, "r+b") as f:
                f.seek(100000)
                f.write(b"X")
            ok_alterada, det = instalar.firma_mac(copia)
            print(f"\n  [firma real] copia intacta del Claude Code instalado -> {ok_copia}; con 1 byte cambiado -> {ok_alterada} ({det})")
            self.assertTrue(ok_copia)
            self.assertFalse(ok_alterada)
        finally:
            shutil.rmtree(d)


class Sesion(ConRaiz):
    extra = {"pruebas": {"claude_bin": os.path.join(K, "pruebas", "claude-falso")}}

    def test_login_en_la_carpeta_de_la_cuenta_con_el_codigo_pegado(self):
        e0 = instalar.iniciar_sesion(self.cfg)
        e1 = instalar.pegar_codigo(self.cfg, "codigo-de-prueba-123")
        cuenta = self.cfg.r("claude-cuentas", "principal")
        print(f"\n  [sesión] al abrir: {e0}; con el código pegado: {e1}; carpeta de la cuenta {oct(os.stat(cuenta).st_mode & 0o777)}; "
              f"sesión en la carpeta común: {os.path.exists(self.cfg.r('claude', 'falso-auth.json'))}")
        self.assertEqual((e0["sesion"], e0["esperando"]), ("sin-sesion", True))
        self.assertEqual((e1["sesion"], e1["esperando"], e1["error"]), ("suscripcion", False, False))
        self.assertEqual(oct(os.stat(cuenta).st_mode & 0o777), "0o700")
        self.assertFalse(os.path.exists(self.cfg.r("claude", "falso-auth.json")))   # la carpeta común no tiene sesión

    def test_codigo_malo_no_inicia_sesion(self):
        instalar.iniciar_sesion(self.cfg)
        e = instalar.pegar_codigo(self.cfg, "malo-123456")
        self.assertEqual((e["sesion"], e["error"]), ("sin-sesion", True))
        with self.assertRaises(ValueError):
            instalar.pegar_codigo(self.cfg, "con espacios y ; raros")

    def test_el_navegador_vuelve_solo(self):
        os.environ["FALSO_LOGIN_SOLO"] = "1"
        try:
            instalar.iniciar_sesion(self.cfg)
            import time
            for _ in range(40):
                if instalar.estado_sesion(self.cfg)["sesion"] != "sin-sesion":
                    break
                time.sleep(0.1)
            self.assertEqual(instalar.estado_sesion(self.cfg)["sesion"], "suscripcion")
        finally:
            os.environ.pop("FALSO_LOGIN_SOLO", None)


if __name__ == "__main__":
    unittest.main()
