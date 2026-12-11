"""Conciencia de la máquina, fase 2 (spec de Fable, criterios 20 a 23): el diario sin modelo como fuente "maquina" del
buscador, el estado vigente automático que solo toca sus líneas "Máquina:", que nada se borre y el renglón [equipo]."""
import datetime, json, os, time
from servicio_base import ConServicio
from test_capacidades import escribir
from test_capacidades_c3 import isla
from eco_kit.comun import buscador, config, estado, maquina, memoria, relevo

DIA = 86400


def ms(dia, hh=12, mm=0):
    return int(datetime.datetime.fromisoformat(f"{dia}T{hh:02d}:{mm:02d}:00").replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)


class Fase2(ConServicio):
    def setUp(self):
        super().setUp()
        escribir(self.cfg, isla())
        self.cfg = config.cargar(self.cfg.raiz)
        os.makedirs(maquina.carpeta(self.cfg), exist_ok=True)

    def bitacora(self, dia, *eventos):
        with open(os.path.join(maquina.carpeta(self.cfg), dia + ".jsonl"), "w") as f:
            for e in eventos:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")

    def pendientes(self, abiertos):
        r = os.path.join(maquina.carpeta(self.cfg), "pendientes.json")
        with open(r, "w") as f:
            json.dump({"version": 1, "abiertos": abiertos}, f)

    # 20: el diario, en la fuente "maquina", después de las notas y solo para coordinador y auditor
    def test_20_diario_sin_modelo_en_el_buscador(self):
        self.bitacora("2026-12-09",
                      {"t": ms("2026-12-09", 10), "tipo": "instalacion", "que": "Se instaló hello", "grav": "novedad", "paquete": "hello"},
                      {"t": ms("2026-12-09", 11), "tipo": "cierre", "que": "Firefox se cerró solo", "grav": "aviso", "n": 2, "resuelto": "volvió a abrir"},
                      {"t": ms("2026-12-09", 12), "tipo": "uso", "que": "uso por hora", "apps": {"firefox": 40, "gimp": 15}},
                      {"t": ms("2026-12-09", 13), "tipo": "usb", "que": "Conectaste un pendrive", "grav": "novedad"},
                      {"t": ms("2026-12-09", 14), "tipo": "suspension", "que": "Se suspendió", "segundos": 5400})
        self.assertEqual(maquina.escribir_diarios(self.cfg, hoy="2026-12-10"), ["2026-12-09"])
        ruta = os.path.join(maquina.carpeta_diarios(self.cfg), "2026-12-09.md")
        with open(ruta) as f:
            texto = f.read()
        self.assertTrue(texto.startswith("---\ntipo: diario-maquina\nfecha: 2026-12-09\n"))
        for s in ("## Instalado y quitado", "Se instaló hello", "## Lo que falló", "Firefox se cerró solo (2 veces). Se arregló: volvió a abrir",
                  "## Apps más usadas", "firefox: 40 min", "## Aparatos enchufados", "Conectaste un pendrive",
                  "## El equipo", "Suspendido 1 veces, 1 h 30 min en total"):
            self.assertIn(s, texto)
        os.makedirs(self.cfg.r("cerebro", "decisiones"), exist_ok=True)
        with open(self.cfg.r("cerebro", "decisiones", "hello.md"), "w") as f:
            f.write("# Paquete hello\n\nDecidimos dejar hello instalado para las pruebas.\n")
        res = buscador.buscar(self.cfg, "hello instalado", timeout_sem=0.01)
        fuentes = [(os.path.basename(r[0]), r[1]) for r in res]
        self.assertIn(("2026-12-09.md", "maquina"), fuentes)
        self.assertLess(fuentes.index(("hello.md", "cerebro")), fuentes.index(("2026-12-09.md", "maquina")))   # después de las notas
        area = next(n for n in self.cfg.nombres() if self.cfg.agente(n)["rol"] not in ("coordinador", "auditor"))
        res = buscador.buscar(self.cfg, "hello instalado", buscador.fuentes_de(self.cfg, area), timeout_sem=0.01)
        self.assertNotIn("maquina", [r[1] for r in res])                                            # un agente de área no lo ve
        self.assertFalse(any(r[0] == ruta for r in res))

    # 21: el estado vigente automático solo toca sus líneas
    def test_21_estado_vigente_solo_sus_lineas(self):
        ruta = self.cfg.r("cerebro", "estado_vigente.md")
        with open(ruta, "w") as f:
            f.write("# Estado vigente\n\n## Asuntos\n- [verde] Correo: anda (2026-12-01)\n- [rojo] Banco: clave vencida (2026-12-05)\n")
        ahora = time.time()
        self.pendientes({"disco-raiz": {"tipo": "disco", "que": "Disco al 91 %", "grav": "aviso", "primera": int((ahora - 300) * 1000),
                                        "ultima": int(ahora * 1000), "veces": 1}})
        self.assertEqual(maquina.sincronizar_estado(self.cfg, ahora), [])                           # 5 minutos: todavía no
        self.assertEqual(maquina.sincronizar_estado(self.cfg, ahora + 360), [("disco-raiz", "amarillo")])
        lineas = estado.leer(self.cfg)
        self.assertIn(("amarillo", f"Máquina: Disco al 91 % ({time.strftime('%Y-%m-%d')})"), lineas)
        self.assertEqual(maquina.sincronizar_estado(self.cfg, ahora + 420), [])                     # sin cambios, no reescribe
        os.remove(os.path.join(maquina.carpeta(self.cfg), "pendientes.json"))
        self.assertEqual(maquina.sincronizar_estado(self.cfg, ahora + 480), [])                     # sin archivo: no da nada por resuelto
        self.pendientes({})
        self.assertEqual(maquina.sincronizar_estado(self.cfg, ahora + 600), [("disco-raiz", "verde")])
        with open(ruta) as f:
            final = f.read().splitlines()
        self.assertIn("- [verde] Correo: anda (2026-12-01)", final)                                 # ninguna otra línea cambió
        self.assertIn("- [rojo] Banco: clave vencida (2026-12-05)", final)
        self.assertEqual([l for l in final if "Máquina" in l], [f"- [verde] Máquina: Disco al 91 %: resuelto ({time.strftime('%Y-%m-%d')})"])

    # 22: nada se borra
    def test_22_los_diarios_no_se_borran_y_van_al_respaldo(self):
        base = datetime.date(2026, 10, 1)
        dias = [(base + datetime.timedelta(days=i)).isoformat() for i in range(40)]
        for d in dias:
            self.bitacora(d, {"t": ms(d), "tipo": "red", "que": "Te conectaste a la red Oficina", "red": "Oficina"})
        self.assertEqual(len(maquina.escribir_diarios(self.cfg, hoy="2026-12-10")), 40)
        for d in dias[:10]:                                                                          # el vigía rota: quedan 30 días
            os.remove(os.path.join(maquina.carpeta(self.cfg), d + ".jsonl"))
        self.assertEqual(maquina.escribir_diarios(self.cfg, hoy="2026-12-10"), [])
        self.assertEqual(len(maquina.dias(self.cfg)), 30)
        self.assertEqual(len(os.listdir(maquina.carpeta_diarios(self.cfg))), 40)
        memoria.iniciar(self.cfg)
        r = memoria.git(self.cfg, "ls-files", "cerebro/sistema/maquina")
        self.assertEqual(len(r.stdout.split()), 40)

    # 23: Nexo ve al equipo
    def test_23_renglon_equipo_para_nexo(self):
        otro = next(n for n in self.cfg.nombres() if n != self.cfg.coordinador)
        visible = self.cfg.agente(otro)["identidad"]["nombre_visible"]
        relevo.anotar_turno(self.cfg, otro, "claude", "comparar precios de pasajes", "listo", canal="app")
        lineas = buscador.pista(self.cfg, "hola, ¿qué novedades hay hoy?", self.cfg.coordinador)
        self.assertTrue(lineas and lineas[0].startswith(f"[equipo] {visible} terminó \"comparar precios de pasajes\" ("), lineas)
        self.assertFalse(any(l.startswith("[equipo]") for l in buscador.pista(self.cfg, "otra pregunta cualquiera aquí", self.cfg.coordinador)))
        relevo.anotar_turno(self.cfg, otro, "claude", "mandar el correo", "", canal="app", estado="pide_permiso", id_="p9")
        self.assertFalse(any(l.startswith("[equipo]") for l in buscador.pista(self.cfg, "pregunta del agente de área", otro)))
        l = buscador.pista(self.cfg, "y ahora qué pasó con eso", self.cfg.coordinador)[0]
        self.assertIn(f"{visible} espera tu respuesta en \"mandar el correo\"", l)

    def test_la_orden_para_los_timers_de_nexos(self):
        import subprocess, sys
        from base import K
        self.bitacora("2026-12-09", {"t": ms("2026-12-09", 10), "tipo": "instalacion", "que": "Se instaló hello", "grav": "novedad"})
        env = dict(os.environ, ECO_RAIZ=self.cfg.raiz, ECO_PYTHON=sys.executable)
        eco = [os.path.join(K, "eco")]
        r = subprocess.run(eco + ["maquina", "diario", "--hoy", "2026-12-10"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "diarios: 2026-12-09"), r.stderr)
        self.pendientes({})
        r = subprocess.run(eco + ["maquina", "estado"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(subprocess.run(eco + ["maquina"], env=env, capture_output=True, text=True, timeout=60).returncode, 2)
