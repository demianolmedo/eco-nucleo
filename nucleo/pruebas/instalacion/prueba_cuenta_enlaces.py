#!/usr/bin/python3
"""PLAN 2.8 (decisión del 27-nov): una carpeta de configuración por cuenta, <raíz>/claude-cuentas/<id>/ (700), con enlaces a
projects/, rules/, skills/ y settings.json de la carpeta común. ¿El motor sigue esos enlaces?

Una palabra canario en una regla de la común (rules/) y otra en la memoria del agente (projects/<carpeta>/memory/MEMORY.md).
Se corre el motor real con CLAUDE_CONFIG_DIR=claude-cuentas/prueba y se le preguntan las dos. Si no las dice, se prueba con
copias en lugar de enlaces. Gasto: 1 o 2 turnos de haiku. La llave la lee con-llave.sh del archivo 600 al correr.
"""
import json, os, re, secrets, shutil, subprocess, sys

K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
from eco_kit.comun import aislamiento
from eco_kit.motores import claude as motor

APP = os.path.dirname(K)
CON_LLAVE = os.path.join(APP, "spikes", "s01-anfitrion-mac", "con-llave.sh")
PREGUNTA = ("Responde en una sola línea con este formato exacto: REGLA=<palabra> MEMORIA=<palabra>. La primera es la palabra de "
            "tus reglas y la segunda la palabra de tu memoria. Si no tienes alguna, pon NINGUNA en su lugar. No uses herramientas.")


def preguntar(cfg_dir, cwd, home):
    r = subprocess.run([CON_LLAVE, cfg_dir, home, os.environ.get("ECO_PRUEBA_CLAUDE") or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude"), "-p", PREGUNTA, "--model", "haiku",
                        "--max-turns", "1", "--output-format", "json"], cwd=cwd, capture_output=True, text=True, timeout=180)
    try:
        return (json.loads(r.stdout).get("result") or "").strip()
    except ValueError:
        return f"(sin JSON: exit {r.returncode} {r.stderr.strip()[:200]})"


def main():
    raiz = os.path.join(aislamiento.crear_carpeta_usuario(), "prueba-cuentas")
    shutil.rmtree(raiz, ignore_errors=True)
    comun, cuenta = os.path.join(raiz, "claude"), os.path.join(raiz, "claude-cuentas", "prueba")
    agente = os.path.join(raiz, "agentes", "prueba")
    home = os.path.join(raiz, "home")
    for d in (os.path.join(comun, "rules"), os.path.join(comun, "skills"), agente, home):
        os.makedirs(d, exist_ok=True)
    os.makedirs(cuenta, mode=0o700)
    a, b = "TINTERO" + secrets.token_hex(2).upper(), "BRUJULA" + secrets.token_hex(2).upper()
    open(os.path.join(comun, "rules", "canario.md"), "w").write(f"# Regla de prueba\n\nLa palabra de tus reglas es {a}.\n")
    mem = os.path.join(comun, "projects", motor.slug_proyecto(agente), "memory")
    os.makedirs(mem)
    open(os.path.join(mem, "MEMORY.md"), "w").write(f"# Memoria\n\n- La palabra de tu memoria es {b}.\n")
    json.dump({"autoMemoryEnabled": True}, open(os.path.join(comun, "settings.json"), "w"))
    json.dump({"hasCompletedOnboarding": True, "theme": "dark",
               "projects": {agente: {"hasTrustDialogAccepted": True}}}, open(os.path.join(cuenta, ".claude.json"), "w"))
    for x in ("projects", "rules", "skills", "settings.json"):
        os.symlink(os.path.join("..", "..", "claude", x), os.path.join(cuenta, x))
    print(f"canarios: regla={a} (claude/rules/canario.md), memoria={b} (claude/projects/.../memory/MEMORY.md)")
    print("claude-cuentas/prueba:", ", ".join(f"{x} -> {os.readlink(os.path.join(cuenta, x))}" for x in ("projects", "rules", "skills", "settings.json")))
    turnos = 1
    try:
        r = preguntar(cuenta, agente, home)
        ok_a, ok_b = a in r, b in r
        print(f"\ncon ENLACES (1 turno): {r!r}\n  regla por el enlace: {ok_a}; memoria por el enlace: {ok_b}")
        if not (ok_a and ok_b):
            for x in ("projects", "rules", "skills", "settings.json"):
                os.remove(os.path.join(cuenta, x))
                origen = os.path.join(comun, x)
                (shutil.copytree if os.path.isdir(origen) else shutil.copy2)(origen, os.path.join(cuenta, x))
            r2 = preguntar(cuenta, agente, home)
            turnos += 1
            print(f"con COPIAS (1 turno): {r2!r}\n  regla: {a in r2}; memoria: {b in r2}")
    finally:
        shutil.rmtree(raiz, ignore_errors=True)
        print(f"\nturnos gastados: {turnos}; carpeta de prueba borrada: {not os.path.exists(raiz)}")


if __name__ == "__main__":
    main()
