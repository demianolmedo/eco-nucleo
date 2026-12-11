#!/usr/bin/python3
"""Fase 8b, prueba real (aprobada por la principal el 27-nov): ¿Claude Code le pasa rate_limits a la línea de estado con dos
suscripciones, cada una en su carpeta claude-cuentas/<id>/? Y ¿lo que guarda `eco cupo linea` coincide con /usage?

Por cuenta: una sesión interactiva (la línea de estado solo corre en el modo interactivo), 1 turno de haiku, después `/usage`
(no es un turno del modelo) y la captura de pantalla. Gasto: 2 turnos de haiku en total.
La llave: cada archivo 600 se lee con `cat` DENTRO del mismo comando y va por la variable CLAUDE_CODE_OAUTH_TOKEN; la ruta del
archivo es el único argumento. Nunca se imprime, no queda en registros ni en este archivo. Al final se borra la raíz de prueba y
se buscan restos con grep."""
import json, os, re, shutil, subprocess, sys, time

K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import aislamiento

CLAUDE = os.environ.get("ECO_PRUEBA_CLAUDE") or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
# Las llaves de las dos cuentas de prueba (archivos 600 fuera del repo): ECO_PRUEBA_LLAVE_A y ECO_PRUEBA_LLAVE_B.
CUENTAS = {k: v for k, v in (("a", os.environ.get("ECO_PRUEBA_LLAVE_A")), ("b", os.environ.get("ECO_PRUEBA_LLAVE_B"))) if v}
if not CUENTAS:
    sys.exit("faltan ECO_PRUEBA_LLAVE_A y ECO_PRUEBA_LLAVE_B (rutas a las llaves de las cuentas de prueba)")
SOLO = [c for c in sys.argv[1:] if c in CUENTAS] or list(CUENTAS)
ESPIA = ("import json,sys,time,subprocess\nd=sys.stdin.read()\ntry:\n  j=json.loads(d)\nexcept ValueError:\n  j={}\n"
         "open(sys.argv[1],'a').write(json.dumps({'t':time.time(),'claves':sorted(j),'rate_limits':sorted((j.get('rate_limits') or {}))})+'\\n')\n"
         "r=subprocess.run(sys.argv[2:],input=d,capture_output=True,text=True)\nprint(r.stdout.strip())\n")
SOCK = "cuporeal"
PREFIJO = "sk-" + "ant-"   # armado por partes: así el grep de llaves en el repositorio da 0
# El entorno ya sale limpio de `env -i` (sin CLAUDE_* ni ANTHROPIC_* heredados). No se borra nada más: un `unset` de ^CLAUDE se
# llevaba CLAUDE_CONFIG_DIR y el motor usaba HOME/.claude (hallazgo del 27-nov: la línea de estado no corría).
LANZAR = 'export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$1")"; shift; exec "$@"'


def tmux(*a):
    return subprocess.run(["tmux", "-L", SOCK, *a], capture_output=True, text=True, timeout=30)


def pantalla(s):
    return tmux("capture-pane", "-p", "-t", s, "-S", "-60").stdout


def esperar(s, cond, segundos):
    limite = time.time() + segundos
    while time.time() < limite:
        txt = pantalla(s)
        if cond(txt):
            return txt
        time.sleep(1)
    return pantalla(s)


def tapar(txt):
    return re.sub(re.escape(PREFIJO) + r"[A-Za-z0-9_-]+", "[llave]", txt)


def una_cuenta(raiz, cid, archivo):
    cfg_dir, cwd, home = os.path.join(raiz, "claude-cuentas", cid), os.path.join(raiz, "agentes", "prueba"), os.path.join(raiz, "home")
    os.makedirs(cfg_dir, mode=0o700)
    os.makedirs(cwd, exist_ok=True)
    os.makedirs(home, exist_ok=True)
    eco = os.path.join(K, "eco")
    espia = os.path.join(raiz, "espia.py")
    open(espia, "w").write(ESPIA)
    vistos = os.path.join(raiz, f"linea-{cid}.jsonl")
    json.dump({"statusLine": {"type": "command", "command": f"ECO_RAIZ={raiz} ECO_CUENTA={cid} /usr/bin/python3 {espia} {vistos} {eco} cupo linea"}},
              open(os.path.join(cfg_dir, "settings.json"), "w"))
    proy = {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}
    json.dump({"hasCompletedOnboarding": True, "theme": "dark", "projects": {cwd: proy, os.path.realpath(cwd): proy}},
              open(os.path.join(cfg_dir, ".claude.json"), "w"))
    s = f"cupo-{cid}"
    env = ["env", "-i", f"HOME={home}", "TERM=xterm-256color", "PATH=/usr/bin:/bin:" + os.path.dirname(CLAUDE),
           f"CLAUDE_CONFIG_DIR={cfg_dir}", "DISABLE_AUTOUPDATER=1", "LANG=en_US.UTF-8"]
    orden = env + ["sh", "-c", LANZAR, "sh", archivo, CLAUDE, "--model", "haiku"]
    tmux("new-session", "-d", "-s", s, "-x", "160", "-y", "50", "-c", cwd, *orden)
    pasos, listo_desde, listo = [], None, False
    limite = time.time() + 75
    while time.time() < limite:  # pantallas del primer arranque (no son turnos del modelo): se aceptan con Enter
        t = pantalla(s)
        lin = [l.strip() for l in t.splitlines() if l.strip()]
        if not lin and tmux("has-session", "-t", s).returncode != 0:
            print(f"  [{cid}] la sesión terminó sola")
            break
        if any(x in t for x in ("Press Enter to continue", "Yes, I trust", "Yes, proceed", "Enter to confirm", "Syntax theme",
                                "Choose the text style", "to select")):
            pasos.append(lin[-4:])
            if "Yes, I trust this folder" in t and re.search(r"❯\s*No, exit", t):
                tmux("send-keys", "-t", s, "Down")  # la opción marcada por defecto es "No, exit"
                time.sleep(0.5)
            tmux("send-keys", "-t", s, "Enter")
            listo_desde = None
            time.sleep(2)
            continue
        caja = "────" in t and re.search(r"(?m)^\s*❯(\s|$)", t) and "theme" not in t.lower()
        if caja:
            listo_desde = listo_desde or time.time()
            if time.time() - listo_desde >= 4:
                listo = True
                break
        else:
            listo_desde = None
        time.sleep(1)
    for x in pasos:
        print(f"  [{cid}] Enter en: {[tapar(l)[:110] for l in x]}")
    print(f"  [{cid}] pantalla antes de escribir: {[tapar(l)[:110] for l in pantalla(s).splitlines() if l.strip()][-6:]}")
    if not listo:  # sin la caja de mensaje a la vista no se escribe nada: no se gasta un turno a ciegas
        tmux("kill-session", "-t", s)
        return {"respondio": False, "guardado": None, "pie": [], "usage": [], "no_arranco": True}
    time.sleep(3)
    def llamadas():
        try:
            return [json.loads(l) for l in open(vistos)]
        except OSError:
            return []
    antes = llamadas()
    print(f"  [{cid}] línea de estado ANTES del turno: {len(antes)} llamadas; claves de la última: {antes[-1] if antes else None}")
    tmux("send-keys", "-t", s, "-l", "Responde solo la palabra LISTO. No uses herramientas.")
    time.sleep(1)
    tmux("send-keys", "-t", s, "Enter")
    txt = esperar(s, lambda t: "LISTO" in t.split("Responde solo")[-1], 90)
    respondio = "LISTO" in txt.split("Responde solo")[-1]
    if not respondio:
        print(f"  [{cid}] pantalla sin respuesta:", [tapar(l)[:140] for l in txt.splitlines() if l.strip()][-12:])
    archivo_cupo = os.path.join(raiz, "registro", "cupo", f"{cid}.json")
    limite = time.time() + 30
    while time.time() < limite and not os.path.exists(archivo_cupo):
        time.sleep(1)
    guardado = json.load(open(archivo_cupo)) if os.path.exists(archivo_cupo) else None
    time.sleep(5)
    despues = llamadas()
    print(f"  [{cid}] línea de estado DESPUÉS del turno: {len(despues)} llamadas; última: {despues[-1] if despues else None}")
    abajo = [l for l in pantalla(s).splitlines() if l.strip()][-3:]
    tmux("send-keys", "-t", s, "-l", "/usage")
    time.sleep(1)
    tmux("send-keys", "-t", s, "Enter")
    uso = esperar(s, lambda t: re.search(r"\d+\s*%\s*used", t, re.I) is not None, 25)
    lineas_uso = [l.strip() for l in uso.splitlines() if re.search(r"session|week|used|reset", l, re.I)][-8:]
    tmux("send-keys", "-t", s, "Escape")
    tmux("kill-session", "-t", s)
    return {"respondio": respondio, "guardado": guardado, "pie": [tapar(l)[:150] for l in abajo], "usage": [tapar(l)[:150] for l in lineas_uso]}


def main():
    raiz = os.path.join(aislamiento.crear_carpeta_usuario(), "prueba-cupo-real")
    shutil.rmtree(raiz, ignore_errors=True)
    os.makedirs(raiz, mode=0o700)
    os.symlink(K, os.path.join(raiz, "kit"))
    res = {}
    try:
        for cid, archivo in ((c, CUENTAS[c]) for c in SOLO):
            res[cid] = una_cuenta(raiz, cid, archivo)
            r = res[cid]
            print(f"\ncuenta {cid}: respondió LISTO={r['respondio']}")
            print(f"  registro/cupo/{cid}.json -> {json.dumps(r['guardado'], ensure_ascii=False) if r['guardado'] else 'NO SE ESCRIBIÓ'}")
            print("  pie de la sesión (línea de estado):", r["pie"])
            print("  /usage:", r["usage"])
    finally:
        tmux("kill-server")
        restos = subprocess.run(["grep", "-rl", PREFIJO, raiz], capture_output=True, text=True).stdout.split()
        con_llave = []
        for c in SOLO:  # la llave misma (leída aquí, nunca impresa): ¿quedó en algún archivo?
            valor = open(CUENTAS[c]).read().strip()
            for base_, _, archs in os.walk(raiz):  # en Python: la llave nunca va en los argumentos de un proceso (grep la mostraría en ps)
                for a in archs:
                    ruta = os.path.join(base_, a)
                    try:
                        if not os.path.islink(ruta) and valor.encode() in open(ruta, "rb").read():
                            con_llave.append(ruta)
                    except OSError:
                        pass
            valor = None
        print(f"  archivos con la llave real de {SOLO}: {len(con_llave)} {[os.path.relpath(x, raiz) for x in con_llave]}")
        for r in restos:  # dónde dejó el motor algo con forma de llave: solo la ruta y el nombre de la clave, nunca el valor
            claves = []
            try:
                def buscar(x, camino):
                    if isinstance(x, dict):
                        for k, y in x.items():
                            buscar(y, camino + [str(k)])
                    elif isinstance(x, list):
                        for i, y in enumerate(x):
                            buscar(y, camino + [str(i)])
                    elif isinstance(x, str) and PREFIJO in x:
                        claves.append(".".join(camino))
                buscar(json.load(open(r)), [])
            except (OSError, ValueError):
                claves = ["(no es JSON)"]
            print(f"  RESTO: {os.path.relpath(r, raiz)} ({oct(os.stat(r).st_mode & 0o777)}) claves: {claves}")
        shutil.rmtree(raiz, ignore_errors=True)
        print(f"\nturnos del modelo: {sum(1 for r in res.values() if r['respondio'])}; grep del prefijo de llave en la raíz antes de borrar: "
              f"{len(restos)}; claude-cuentas/a y /b borradas: {not os.path.exists(raiz)}")


if __name__ == "__main__":
    main()
