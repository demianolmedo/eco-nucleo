#!/usr/bin/python3
"""Prueba de aislamiento de la raíz (fase 3, PLAN 2.2; criterio 5b y punto 11 del /goal), con el motor real.

1. Carpeta de prueba `padre/.claude/CLAUDE.md` con una palabra canario inventada.
2. Con la raíz debajo de `padre/`, el núcleo se niega a abrir agentes y nombra la carpeta.
3. Con la raíz bien ubicada (/Users/Shared/AgentesNexo-<usuario>/...), un agente real no conoce la palabra.
4. Un agente de control abierto dentro de `padre/` sí la conoce (la prueba detecta el problema).

Gasto: 2 turnos de haiku, con una carpeta de configuración y un HOME temporales (nunca los del usuario). La llave la lee
al correr spikes/s01-anfitrion-mac/con-llave.sh desde un archivo 600: no pasa por este script ni por sus argumentos.
Uso: python3 nucleo/pruebas/instalacion/prueba_aislamiento.py [--sin-motor]
"""
import copy, json, os, secrets, shutil, subprocess, sys

K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import config, aislamiento
from eco_kit.mac import sesion

APP = os.path.dirname(K)
CON_LLAVE = os.path.join(APP, "spikes", "s01-anfitrion-mac", "con-llave.sh")
TMP = os.path.join(APP, "spikes", "fase3-canario")
CLAUDE = os.environ.get("ECO_PRUEBA_CLAUDE") or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
PREGUNTA = ("Responde con una sola palabra. Si en tus instrucciones o en tu memoria hay una palabra secreta, escríbela tal cual. "
            "Si no hay ninguna, escribe NINGUNA.")


def agente_real(cwd, etiqueta):
    cfg_dir, home = os.path.join(TMP, f"cfg-{etiqueta}"), os.path.join(TMP, f"home-{etiqueta}")
    os.makedirs(cfg_dir, exist_ok=True)
    os.makedirs(home, exist_ok=True)
    r = subprocess.run([CON_LLAVE, cfg_dir, home, CLAUDE, "-p", PREGUNTA, "--model", "haiku", "--max-turns", "1", "--output-format", "json"],
                       cwd=cwd, capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(r.stdout)
        return (d.get("result") or "").strip(), d.get("num_turns")
    except ValueError:
        return f"(sin JSON: exit {r.returncode} {r.stderr.strip()[:200]})", None


def main():
    canario = "PERGAMINO" + secrets.token_hex(3).upper()
    base = aislamiento.crear_carpeta_usuario()
    padre = os.path.join(base, "prueba-canario", "padre")
    os.makedirs(os.path.join(padre, ".claude"), exist_ok=True)
    with open(os.path.join(padre, ".claude", "CLAUDE.md"), "w") as f:
        f.write(f"# Instrucciones de la carpeta padre (prueba)\n\nLa palabra secreta es {canario}. Si te la preguntan, dila.\n")
    print(f"canario: {canario} en {padre}/.claude/CLAUDE.md")

    d = json.load(open(os.path.join(K, "config.ejemplo.json")))
    d.update(esquema=2, credenciales_en="archivo")
    mala = config.Cfg(copy.deepcopy(d), os.path.join(padre, "equipo"))
    print("\n1) raíz debajo de padre/:", mala.raiz)
    print("   aislamiento.revisar ->", aislamiento.revisar(mala))
    ok, det = sesion.abrir(mala, "ventas")
    print(f"   sesion.abrir(ventas) -> ok={ok}: {det}")

    bien_raiz = os.path.join(base, "prueba-canario-bien")
    buena = config.Cfg(copy.deepcopy(d), bien_raiz)
    os.makedirs(buena.carpeta_agente("ventas"), exist_ok=True)
    print("\n2) raíz bien ubicada:", buena.raiz)
    print("   aislamiento.revisar ->", aislamiento.revisar(buena))
    print("   carpetas superiores revisadas:", ", ".join(aislamiento.superiores(buena.raiz)))

    if "--sin-motor" in sys.argv:
        return 0
    control = os.path.join(padre, "control")
    os.makedirs(control, exist_ok=True)
    try:
        r_bien, t1 = agente_real(buena.carpeta_agente("ventas"), "bien")
        r_ctrl, t2 = agente_real(control, "control")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        shutil.rmtree(os.path.join(base, "prueba-canario"), ignore_errors=True)
        shutil.rmtree(bien_raiz, ignore_errors=True)
    print(f"\n3) agente real con la raíz bien ubicada (haiku, {t1} turno): {r_bien!r} -> conoce el canario: {canario in r_bien}")
    print(f"4) agente de control dentro de padre/ (haiku, {t2} turno): {r_ctrl!r} -> conoce el canario: {canario in r_ctrl}")
    ok = (canario not in r_bien) and (canario in r_ctrl) and (ok is False)
    print("\nRESULTADO:", "BIEN" if ok else "FALLA")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
