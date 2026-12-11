"""Fase 8b: el medidor de cupo (comun/cupo.py) y el script de la línea de estado (motores/linea_estado.py), con un doble que le
pasa al script el JSON que Claude Code le da a la línea de estado. Sin tokens."""
import copy, json, os, subprocess, time, unittest
from base import ConRaiz, EJ, K
from eco_kit.comun import config, cupo, cuentas

AHORA = 1_900_000_000


def linea_estado(cfg, cuenta, cinco=None, semana=None, renueva5=AHORA + 3600, renueva7=AHORA + 5 * 86400):
    """El doble: lo que Claude Code le pasa por stdin al script de la línea de estado (code.claude.com/docs/en/statusline)."""
    rl = {}
    if cinco is not None:
        rl["five_hour"] = {"used_percentage": cinco, "resets_at": renueva5}
    if semana is not None:
        rl["seven_day"] = {"used_percentage": semana, "resets_at": renueva7}
    entrada = {"session_id": "s1", "model": {"id": "claude-x", "display_name": "X"}, "workspace": {"current_dir": "/tmp"}}
    if rl:
        entrada["rate_limits"] = rl
    r = subprocess.run([os.path.join(K, "eco"), "cupo", "linea"], input=json.dumps(entrada), capture_output=True, text=True,
                       env={**os.environ, "ECO_RAIZ": cfg.raiz, "ECO_CUENTA": cuenta}, timeout=30)
    return r.stdout.strip()


def con_cuentas(d):
    d.update(esquema=2, credenciales_en="archivo", avisos={"canal": "ninguno"},
             cuentas=[{"id": "plan-a", "tipo": "plan-claude", "etiqueta": "Max de Ana"},
                      {"id": "plan-b", "tipo": "plan-claude", "etiqueta": "Pro"},
                      {"id": "chatgpt-a", "tipo": "chatgpt", "etiqueta": "Plus"},
                      {"id": "clave-a", "tipo": "clave-anthropic", "etiqueta": "Clave"}])
    d["agentes"][1].update(respaldo=[{"cuenta": "plan-a", "modelo": "sonnet"}, {"cuenta": "plan-b", "modelo": "sonnet"}])


class ConCuentas(ConRaiz):
    def setUp(self):
        super().setUp()
        d = copy.deepcopy(EJ)
        con_cuentas(d)
        self.assertEqual(config.validar(d) if hasattr(config, "validar") else [], [])
        json.dump(d, open(self.cfg.r("config.json"), "w"))
        self.cfg = config.Cfg(d, self.cfg.raiz)
        if not os.path.islink(self.cfg.r("kit")):
            os.rmdir(self.cfg.r("kit"))
            os.symlink(K, self.cfg.r("kit"))


class Medidor(ConCuentas):
    def test_lee_lo_que_deja_la_linea_de_estado(self):
        salida = linea_estado(self.cfg, "plan-a", cinco=42.4, semana=12)
        m = cupo.medir(self.cfg, "plan-a", AHORA)
        print(f"\n  línea de estado -> {salida!r}; medidor -> 5 h {m['ventanas']['five_hour']['pct']} %, semana "
              f"{m['ventanas']['seven_day']['pct']} %, máximo {m['pct']} %")
        self.assertEqual(salida, "5 h 42% · semana 12%")
        self.assertEqual((m["medido"], m["pct"], m["renueva"]), (True, 42.4, AHORA + 3600))
        guardado = json.load(open(self.cfg.r("registro", "cupo", "plan-a.json")))
        self.assertEqual(set(guardado), {"cuenta", "t", "ventanas"})   # solo el cupo: nada más de la sesión
        self.assertEqual(oct(os.stat(self.cfg.r("registro", "cupo")).st_mode & 0o777), "0o700")

    def test_ventana_vencida_se_da_por_renovada(self):
        linea_estado(self.cfg, "plan-a", cinco=95, renueva5=AHORA - 10)
        m = cupo.medir(self.cfg, "plan-a", AHORA)
        self.assertEqual(m["pct"], 0.0)
        self.assertTrue(m["ventanas"]["five_hour"]["renovada"])

    def test_cuenta_sin_lectura_no_inventa_porcentaje(self):
        linea_estado(self.cfg, "plan-b")                       # un plan sin rate_limits (antes de la primera respuesta)
        for c in ("plan-b", "chatgpt-a", "clave-a"):
            m = cupo.medir(self.cfg, c, AHORA)
            print(f"\n  {c} ({m['tipo']}): medido={m['medido']} pct={m['pct']}" if c == "plan-b" else f"  {c} ({m['tipo']}): medido={m['medido']} pct={m['pct']}")
            self.assertEqual((m["medido"], m["pct"]), (False, None))
        self.assertFalse(os.path.exists(self.cfg.r("registro", "cupo", "plan-b.json")))
        self.assertEqual(cupo.avisar_umbral(self.cfg, cupo.medir(self.cfg, "chatgpt-a", AHORA), lambda t: self.fail(t)), [])
        cupo.marcar_agotada(self.cfg, "chatgpt-a", ahora=AHORA)   # Plan B de S14: se sabe cuando un turno falla por cupo
        m = cupo.medir(self.cfg, "chatgpt-a", AHORA, agotada=cupo.agotada(self.cfg, "chatgpt-a", AHORA))
        print(f"  chatgpt-a tras un turno sin cupo: agotada={m['agotada']} pct={m['pct']}")
        self.assertTrue(m["agotada"])
        self.assertFalse(cupo.agotada(self.cfg, "chatgpt-a", AHORA + cupo.REINTENTO_S + 1))

    def test_clave_con_precio_y_tope_es_estimado(self):
        c = next(c for c in self.cfg.cuentas if c["id"] == "clave-a")
        c.update(precio_por_millon=3, tope_mensual=30)
        cupo.anotar_uso(self.cfg, "clave-a", 2_000_000, ahora=AHORA)
        m = cupo.medir(self.cfg, "clave-a", AHORA)
        self.assertEqual((m["estimado"], m["gasto"], round(m["pct"])), (True, 6.0, 20))


    def test_perfil_de_claude_con_linea_de_estado_y_cuenta_del_agente(self):
        from eco_kit.motores import claude
        p = claude.perfil(self.cfg, "ventas")
        print(f"\n  statusLine del perfil de ventas: {p['statusLine']['command'].split('/')[-1]!r}")
        self.assertEqual(p["statusLine"]["type"], "command")
        self.assertTrue(p["statusLine"]["command"].endswith("eco cupo linea"))
        self.assertNotIn("statusLine", claude.perfil(self.cfg, "coordinador"))   # sin suscripción en su orden
        cuentas.guardar_activa(self.cfg, "ventas", "plan-b", "sonnet", "prueba")
        entrada = json.dumps({"rate_limits": {"five_hour": {"used_percentage": 33, "resets_at": AHORA + 60}}})
        subprocess.run([os.path.join(K, "eco"), "cupo", "linea"], input=entrada, capture_output=True, text=True, timeout=30,
                       env={**os.environ, "ECO_RAIZ": self.cfg.raiz, "ECO_AGENTE": "ventas"})
        self.assertEqual(cupo.medir(self.cfg, "plan-b", AHORA)["pct"], 33)      # la cuenta activa del agente


class Avisos(ConCuentas):
    def test_80_y_90_una_vez_por_ventana(self):
        enviados = []
        vueltas = []
        for pct, renueva in ((79, AHORA + 3600), (81, AHORA + 3600), (85, AHORA + 3600), (91, AHORA + 3600), (97, AHORA + 3600),
                             (82, AHORA + 3600 + 5 * 3600), (93, AHORA + 3600 + 5 * 3600)):
            linea_estado(self.cfg, "plan-a", cinco=pct, renueva5=renueva)
            r = cupo.avisar_umbral(self.cfg, cupo.medir(self.cfg, "plan-a", AHORA), enviados.append)
            vueltas.append((pct, r))
        print("\n  avisos por lectura (pct -> niveles avisados):", vueltas)
        for t in enviados:
            print("   ", t)
        self.assertEqual([r for _, r in vueltas], [[], [80], [], [90], [], [80], [90]])
        acts = [json.loads(l) for l in open(self.cfg.r("registro", "acciones.jsonl"))]
        self.assertEqual(len([a for a in acts if a["tipo"] == "aviso"]), 4)

    def test_estado_para_la_api(self):
        linea_estado(self.cfg, "plan-a", cinco=50, semana=70)
        e = {c["id"]: c for c in cuentas.estado(self.cfg, AHORA)}
        self.assertEqual(e["plan-a"]["cupo"]["pct"], 70.0)
        self.assertEqual(e["plan-a"]["agentes"], ["ventas"])
        self.assertIsNone(e["chatgpt-a"]["cupo"]["pct"])


if __name__ == "__main__":
    unittest.main()
