#!/usr/bin/env python3
"""Pedido 1 de NexOS, "hecho cuando": en una máquina Linux SIN Claude Code, `eco buscar`, `eco cerebro revisar` y el MCP "eco"
funcionan. Arma una raíz de prueba en $TMPDIR (fuera de la casa: ver aislamiento), con el kit enlazado, dos notas en el cerebro
y la configuración de ejemplo; corre las tres cosas con el lanzador `eco` (el mismo que usan los hooks) e imprime la salida.
No toca systemd, ~/.config ni credenciales: credenciales_en "archivo", avisos "ninguno", sin motor.
Uso: python3 pruebas/instalacion/prueba_linux.py"""
import copy, json, os, platform, shutil, subprocess, sys, tempfile
K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config
from eco_kit import plataforma

fallas = []


def ver(que, ok, detalle=""):
    print(("BIEN  " if ok else "FALLA ") + que + (f"  [{detalle}]" if detalle else ""))
    if not ok:
        fallas.append(que)


def main():
    print(f"máquina: {platform.system()} {platform.release()} | python {platform.python_version()} | plataforma.nombre() = {plataforma.nombre()}")
    print(f"claude en el PATH: {shutil.which('claude')}")
    ver("Claude Code no está en el PATH", shutil.which("claude") is None)
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="eco-linux-"))
    raiz = os.path.join(tmp, "raiz")
    try:
        d = json.load(open(os.path.join(K, "config.ejemplo.json")))
        d.update(esquema=2, credenciales_en="archivo", avisos={"canal": "ninguno"}, mcp_modo="directo")
        d["agentes"][1].update(herramientas=["memoria-empresa", "tareas"], nivel="libre")
        cfg = config.Cfg(copy.deepcopy(d), raiz)
        for sub in ("cerebro/personas", "cerebro/3-recursos", "credenciales", "registro", "auditoria", "perfiles"):
            os.makedirs(cfg.r(*sub.split("/")))
        json.dump(d, open(cfg.r("config.json"), "w"))
        os.symlink(K, cfg.r("kit"))
        for n in cfg.nombres():
            os.makedirs(cfg.memoria(n))
            for pl in ("MEMORY.md", "handoff_latest.md"):
                shutil.copy(os.path.join(K, "plantillas", "memoria", pl), cfg.memoria(n))
        shutil.copy(os.path.join(K, "plantillas", "memoria", "estado_vigente.md"), cfg.r("cerebro"))
        with open(cfg.r("cerebro", "personas", "acme.md"), "w") as f:
            f.write("---\ntitle: Acme\nsummary: Cliente mayorista\ntags: [clientes]\n---\n\nAcme paga a 30 días. Ver [[condiciones]].\n")
        with open(cfg.r("cerebro", "3-recursos", "condiciones.md"), "w") as f:
            f.write("---\ntitle: Condiciones\nsummary: Plazos de pago\ntags: [clientes]\n---\n\nPlazo estándar: 30 días. [[acme]]\n")
        env = {**os.environ, "ECO_RAIZ": raiz, "ECO_SIN_NOTIFICACIONES": "1"}
        eco = os.path.join(K, "eco")

        r = subprocess.run([eco, "buscar", "Acme paga"], capture_output=True, text=True, env=env, timeout=120)
        print("\n$ eco buscar \"Acme paga\"  -> código", r.returncode)
        print((r.stdout + r.stderr).strip()[:1200])
        ver("eco buscar encuentra la nota de Acme", r.returncode == 0 and "acme" in r.stdout.lower())

        r = subprocess.run([eco, "cerebro", "revisar"], capture_output=True, text=True, env=env, timeout=120)
        print("\n$ eco cerebro revisar  -> código", r.returncode)
        print((r.stdout + r.stderr).strip()[:1200])
        ver("eco cerebro revisar corre y resume", "cerebro:" in r.stdout and "notas" in r.stdout)

        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                              "clientInfo": {"name": "prueba-linux", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "anotar", "arguments": {"titulo": "Prueba Linux", "texto": "Anotado desde NixOS"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "buscar_en_el_cerebro", "arguments": {"consulta": "Acme"}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "estado", "arguments": {}}}]
        r = subprocess.run([eco, "mcp"], input="".join(json.dumps(m) + "\n" for m in msgs), capture_output=True, text=True,
                           env={**env, "ECO_AGENTE": "ventas"}, timeout=120)
        resp = {x["id"]: x for x in (json.loads(l) for l in r.stdout.splitlines() if l.strip())}
        print("\n$ eco mcp (ECO_AGENTE=ventas)  -> código", r.returncode, r.stderr.strip()[:300])
        ini = resp.get(1, {}).get("result", {})
        print("  initialize ->", json.dumps({k: ini.get(k) for k in ("protocolVersion", "serverInfo")}, ensure_ascii=False))
        nombres = [t["name"] for t in resp.get(2, {}).get("result", {}).get("tools", [])]
        print("  tools/list ->", nombres)
        for i, que in ((3, "anotar"), (4, "buscar_en_el_cerebro"), (5, "estado")):
            res = resp.get(i, {}).get("result") or resp.get(i, {}).get("error") or {}
            texto = (res.get("content") or [{}])[0].get("text", json.dumps(res))[:300].replace("\n", " | ")
            print(f"  tools/call {que} -> isError={res.get('isError')}: {texto}")
        ver("MCP: initialize responde como eco", ini.get("serverInfo", {}).get("name") == "eco")
        ver("MCP: tools/list trae las 13 herramientas", len(nombres) == 13, f"{len(nombres)}")
        ver("MCP: anotar escribe en la memoria del agente", resp.get(3, {}).get("result", {}).get("isError") is False
            and os.path.exists(os.path.join(cfg.memoria("ventas"), "prueba-linux.md")))
        ver("MCP: buscar_en_el_cerebro encuentra Acme", "acme" in json.dumps(resp.get(4, {})).lower()
            and resp.get(4, {}).get("result", {}).get("isError") is False)
        ver("MCP: estado responde", resp.get(5, {}).get("result", {}).get("isError") is False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'TODO BIEN' if not fallas else 'FALLAS: ' + ', '.join(fallas)}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
