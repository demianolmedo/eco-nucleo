"""El bus de eventos de verdad (sin simularlo): el "Ver" de la isla con la app abierta llega a un suscriptor, y todo
tipo que publica el núcleo está en eventos.TIPOS (si no, Bus.publicar tira ValueError; con app.ir_a, el error se lo
tragaba el vigía y la isla no navegaba nunca)."""
import json, os, re, time, unittest
from servicio_base import ConServicio
from eco_kit.servicio import eventos

KIT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "eco_kit")


class Auditoria(unittest.TestCase):
    def test_todo_publicar_del_nucleo_esta_en_tipos(self):
        directos, externos, raros = set(), set(), []
        for base, _, archivos in os.walk(KIT):
            for a in archivos:
                if not a.endswith(".py"):
                    continue
                ruta = os.path.join(base, a)
                with open(ruta, encoding="utf-8") as f:
                    texto = f.read()
                for m in re.finditer(r"\bbus\.publicar\(\s*([^,]+),", texto):
                    arg = m.group(1).strip()
                    if re.fullmatch(r'"[a-z0-9_.]+"', arg):
                        directos.add(arg.strip('"'))
                    else:
                        raros.append(f"{os.path.relpath(ruta, KIT)}: {arg}")
                if a == "equipo.py" and "mcp" in base:             # el MCP (otro proceso): registro/eventos-externos.jsonl
                    for m in re.finditer(r'\bpublicar\(\s*cfg,\s*"([a-z0-9_.]+)"', texto):
                        externos.add(m.group(1))
        self.assertIn("app.ir_a", directos)
        self.assertIn("motor.instalar", directos)
        self.assertEqual(sorted(directos - set(eventos.TIPOS)), [])
        self.assertEqual(sorted(externos - set(eventos.EXTERNOS)), [])
        self.assertTrue(set(eventos.EXTERNOS) <= set(eventos.TIPOS))
        # el único publicar con tipo variable es el reenvío de los externos, que filtra por EXTERNOS antes
        self.assertEqual([r for r in raros if "eventos.py" not in r], [])
        with open(os.path.join(KIT, "servicio", "eventos.py"), encoding="utf-8") as f:
            self.assertIn('d.get("tipo") in EXTERNOS', f.read())


class IrAPorElBus(ConServicio):
    def test_el_archivo_del_panel_llega_al_suscriptor(self):
        sub = self.srv.bus.suscribir()
        self.addCleanup(self.srv.bus.soltar, sub)
        os.makedirs(self.cfg.r("panel"), exist_ok=True)
        r = self.cfg.r("panel", "app-ir-a.json")
        with open(r, "w") as f:
            json.dump({"version": 1, "ruta": "/conversaciones/ventas-12", "pedido": "2026-12-10T22:00:00Z"}, f)
        os.chmod(r, 0o640)
        fin, vistos = time.time() + 8, []
        while time.time() < fin and not any(e["tipo"] == "app.ir_a" for e in vistos):
            vistos += self.srv.bus.tomar(sub, espera=1)[0]
        self.assertIn({"ruta": "/conversaciones/ventas-12"}, [e["datos"] for e in vistos if e["tipo"] == "app.ir_a"])


    def test_un_error_no_se_traga_en_silencio(self):
        def roto(tipo, datos):
            raise ValueError("evento desconocido: app.ir_a")
        self.srv.bus.publicar = roto
        os.makedirs(self.cfg.r("panel"), exist_ok=True)
        r = self.cfg.r("panel", "app-ir-a.json")
        with open(r, "w") as f:
            json.dump({"version": 1, "ruta": "/nexo/equipo", "pedido": "2026-12-10T22:00:00Z"}, f)
        os.chmod(r, 0o640)
        log, fin = self.cfg.r("registro", "servicio.log"), time.time() + 8
        def lineas():
            try:
                with open(log) as f:
                    return [l for l in f if "IR_A no se pudo" in l]
            except OSError:
                return []
        while time.time() < fin and not lineas():
            time.sleep(0.2)
        self.assertIn("evento desconocido", "".join(lineas()))
        time.sleep(4.5)
        self.assertEqual(len(lineas()), 1)                 # una vez por error, no cada 2 segundos


if __name__ == "__main__":
    unittest.main()
