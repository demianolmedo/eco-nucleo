#!/usr/bin/python3
"""Code Mode, paso 4: cuánto pesan las definiciones de tools/list en cada modo y cuántas llamadas necesita cada escenario.
Sin motor ni tokens: la parte con Codex real (paso 5) es aparte y solo con el gasto aprobado.
Tokens estimados con 3,25 caracteres por token (punto medio del rango de 3 a 3,5 del encargo)."""
import copy, json, os, sys, tempfile
K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, K)
from eco_kit.comun import config
from eco_kit.mcp import herramientas, plan

d = json.load(open(os.path.join(K, "config.ejemplo.json")))
d.update(esquema=2, credenciales_en="archivo")
raiz = tempfile.mkdtemp()
filas = []
for modo in ("directo", "plan"):
    d["mcp_modo"] = modo
    cfg = config.Cfg(copy.deepcopy(d), raiz)
    t = json.dumps(herramientas.lista(cfg, "coordinador"), ensure_ascii=False)
    filas.append((modo, len(herramientas.lista(cfg, "coordinador")), len(t.encode()), round(len(t) / 3.25)))
print("| modo | herramientas | bytes de tools/list | tokens estimados |\n|---|---|---|---|")
for f in filas:
    print(f"| {f[0]} | {f[1]} | {f[2]} | {f[3]} |")
# Llamadas por escenario. En `plan`, un paso no puede decidir según un resultado: si el agente tiene que leer lo que
# volvió para redactar lo siguiente, hace falta otra llamada; y no puede haber dos pasos que piden aprobación en un plan.
escenarios = [
    ("1. buscar en el cerebro y responder", ["cerebro.buscar", "canal.responder"], 2, "la respuesta depende de lo encontrado: el modelo lo lee"),
    ("2. avisar lo mismo a tres agentes", ["equipo.decir"] * 3, 1, "tres pasos en un plan"),
    ("3. mis tareas, anotar un resumen y responder", ["tareas.mias", "cerebro.anotar", "canal.responder"], 2, "el resumen depende de las tareas"),
    ("4. delegar una tarea y avisar al agente", ["tareas.delegar", "equipo.decir"], 1, "dos pasos en un plan"),
    ("5. proponer un agente y pedir permiso", ["agente.proponer", "permiso.pedir"], 2, "dos pasos que piden aprobación no van en un plan"),
]
print("\n| escenario | llamadas en directo | llamadas en plan | por qué |\n|---|---|---|---|")
for nombre, pasos, en_plan, porque in escenarios:
    print(f"| {nombre} | {len(pasos)} | {en_plan} | {porque} |")
print(f"\ntotal: directo {sum(len(p) for _, p, _, _ in escenarios)} llamadas; plan {sum(x for _, _, x, _ in escenarios)} llamadas")
print("Con Codex real: sin verificar (medición pendiente; el modo por defecto queda en `directo`).")
