#!/usr/bin/python3
"""Fase 4: el anfitrión de sesiones con el motor real (o con claude-falso para ensayar, --falso).

1. Memoria con 1, 4 y 8 agentes despiertos (RSS de cada sesión con sus procesos hijos). Abrir no gasta turnos.
2. Un mensaje a 3 agentes y la respuesta leída de cada uno (3 turnos).
3. Un agente que se duerme (guarda su handoff: 1 turno) y se despierta (el hook le devuelve el handoff), con la memoria.

Con el motor real: haiku, una raíz en /Users/Shared/AgentesNexo-<usuario>/ (aislada), HOME temporal, y la llave leída al
correr desde el archivo 600 del dueño (`pruebas.llave_archivo`): nunca se imprime, no se copia y no va en argumentos.
Uso: python3 nucleo/pruebas/instalacion/prueba_motor_real.py [--falso] [--sin-mensajes] [--sin-dormir]
"""
import json, os, shutil, subprocess, sys, tempfile, time

K = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, K)
os.environ.setdefault("ECO_SESIONES", "anfitrion")
os.environ["ECO_SIN_NOTIFICACIONES"] = "1"
from eco_kit.comun import config, perfiles, sesiones, aislamiento, handoff
from eco_kit.mac import sesion, decir, despiertos, credenciales
from eco_kit.motores import claude as motor_claude

FALSO = "--falso" in sys.argv
LLAVE = os.environ.get("ECO_PRUEBA_LLAVE_A") or sys.exit("falta ECO_PRUEBA_LLAVE_A (ruta a la llave de la cuenta de prueba, 600, fuera del repo)")
NOMBRES = ["coordinador"] + [f"area{i}" for i in range(1, 8)]


def armar():
    base = aislamiento.crear_carpeta_usuario()
    raiz = os.path.join(base, "prueba-f4-falso" if FALSO else "prueba-f4")
    if os.path.exists(raiz):
        shutil.rmtree(raiz)
    home = tempfile.mkdtemp(prefix="eco-f4-home-")
    d = {"esquema": 2, "empresa": {"nombre": "Prueba fase 4", "slug": "prueba-f4" + ("-falso" if FALSO else ""), "zona_horaria": "America/Caracas"},
         "dueno": {"nombre": "Dueño de prueba", "telegram_id": 0}, "coordinador": "coordinador", "avisos": {"canal": "ninguno"},
         "despiertos_max": 8, "credenciales_en": "archivo",
         "agentes": [{"nombre": n, "rol": "coordinador" if n == "coordinador" else "area", "funcion": f"Agente de prueba {n}",
                      "canal": "ninguno", "modelo": "haiku", "nivel": "libre", "limpieza_nocturna": False} for n in NOMBRES],
         "pruebas": {"home": home, "misma_llave": True, "sin_puente": True}}
    if FALSO:
        d["pruebas"]["claude_bin"] = os.path.join(K, "pruebas", "claude-falso")
    else:
        d["pruebas"]["llave_archivo"] = LLAVE
    cfg = config.Cfg(d, raiz)
    for sub in ("cerebro", "credenciales", "registro", "perfiles", "credenciales/canales"):
        os.makedirs(cfg.r(sub), exist_ok=True)
    os.symlink(K, cfg.r("kit"))
    json.dump(d, open(cfg.r("config.json"), "w"), indent=1)
    from eco_kit.instalador import plan
    for paso, ruta, capa, si, modo, txt in plan.contenidos(cfg, K):
        os.makedirs(os.path.dirname(cfg.r(ruta)), exist_ok=True)
        with open(cfg.r(ruta), "w") as f:
            f.write(txt)
    for n in NOMBRES:
        os.makedirs(cfg.carpeta_agente(n), exist_ok=True)
        with open(cfg.perfil(n), "w") as f:
            json.dump(perfiles.generar(cfg, n), f)
        if FALSO:
            credenciales._escribir(cfg.llave_modelo(n), f"llave-falsa-de-prueba-{n}-000000")
    os.environ["ECO_RAIZ"] = raiz
    return cfg, home


def rss_mb(cfg):
    """{agente: MB} de cada sesión abierta: el proceso de la sesión y todos sus hijos."""
    res = {}
    for s in sesiones.lista(cfg):
        p = sesiones.pid(cfg, s)
        if not p:
            continue
        pids = [p] + motor_claude.descendientes(p)
        out = subprocess.run(["ps", "-o", "rss=", "-p", ",".join(map(str, pids))], capture_output=True, text=True).stdout.split()
        res[s[4:]] = sum(int(x) for x in out) / 1024
    return res


def esperar(cond, segundos, paso=1):
    limite = time.time() + segundos
    while time.time() < limite:
        if cond():
            return True
        time.sleep(paso)
    return False


def respuesta(cfg, n, desde):
    """Último texto del asistente en la transcripción del agente, escrito después de `desde`."""
    base = motor_claude.dir_proyecto(cfg, n)
    textos = []
    for arch in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if not arch.endswith(".jsonl") or os.path.getmtime(os.path.join(base, arch)) < desde:
            continue
        for l in open(os.path.join(base, arch), errors="ignore"):
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("type") == "assistant":
                m = d.get("message") or {}
                c = m.get("content") if isinstance(m, dict) else None
                if isinstance(c, list):
                    t = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text").strip()
                elif "text" in d:
                    t = d["text"]
                else:
                    t = ""
                if t:
                    textos.append(t)
    return textos[-1] if textos else None


def main():
    cfg, home = armar()
    turnos = 0
    print(f"motor: {'claude-falso' if FALSO else 'claude real (haiku)'}; sesiones: {sesiones.nombre()} ({sesiones.version()})")
    print(f"raíz: {cfg.raiz}; aislamiento: {aislamiento.revisar(cfg) or 'bien'}")
    try:
        tabla = []
        for i, n in enumerate(NOMBRES, 1):
            ok, det = despiertos.despertar(cfg, n)
            if not ok:
                print(f"{n}: no abrió ({det})")
                return 1
            if not esperar(lambda: sesion.estado(cfg, n) == "libre", 90):
                print(f"{n}: no quedó libre en 90 s; pantalla:\n" + sesiones.capturar(cfg, cfg.sesion(n))[-1500:])
                return 1
            if i in (1, 4, 8):
                time.sleep(5)
                m = rss_mb(cfg)
                tabla.append((i, sum(m.values()), sum(m.values()) / len(m)))
        print("\nMemoria (RSS de cada sesión con sus hijos):")
        print("| despiertos | total MB | por agente MB |")
        for i, t, p in tabla:
            print(f"| {i} | {t:.0f} | {p:.0f} |")

        if "--sin-mensajes" not in sys.argv:
            print("\nMensajes a 3 agentes:")
            for n in ("coordinador", "area1", "area2"):
                texto = f"Responde en una sola línea y sin usar herramientas: LISTO {n.upper()}"
                t0 = time.time()
                estado, ident = decir.decir(cfg, n, texto, "dueno", espera_s=60)
                turnos += 1
                ok = esperar(lambda: (respuesta(cfg, n, t0 - 1) or "").strip() not in ("", "recibido") or FALSO, 120, 2)
                esperar(lambda: sesion.estado(cfg, n) == "libre", 60)
                print(f"  -> {n}: enviado ({estado}, id {ident}): {texto!r}")
                print(f"  <- {n}: {respuesta(cfg, n, t0 - 1)!r}")

        if "--sin-dormir" not in sys.argv:
            n = "area3"
            antes = rss_mb(cfg)
            t0 = time.time()
            ok, det = despiertos.dormir(cfg, n, espera_s=240)
            turnos += 1
            despues = rss_mb(cfg)
            print(f"\nDormir a {n}: {ok} ({det}) en {time.time() - t0:.0f} s; handoff verificado: {not handoff.revisar_uno(cfg, n)}")
            print(f"  sesiones: {len(antes)} -> {len(despues)}; memoria total {sum(antes.values()):.0f} MB -> {sum(despues.values()):.0f} MB "
                  f"(liberó {sum(antes.values()) - sum(despues.values()):.0f} MB)")
            t0 = time.time()
            ok2, det2 = despiertos.despertar(cfg, n)
            esperar(lambda: sesion.estado(cfg, n) == "libre", 90)
            vuelta = rss_mb(cfg)
            print(f"Despertar a {n}: {ok2} ({det2}) en {time.time() - t0:.0f} s; sesiones {len(vuelta)}; memoria total {sum(vuelta.values()):.0f} MB")
            trans = ""
            base = motor_claude.dir_proyecto(cfg, n)
            for a in sorted(os.listdir(base)):
                if a.endswith(".jsonl"):
                    trans += open(os.path.join(base, a), errors="ignore").read()
            print(f"  el hook de arranque le devolvió el handoff: {'Te despertaron' in trans}")
    finally:
        for s in sesiones.lista(cfg):
            sesiones.matar(cfg, s)
        sesiones.apagar(cfg)
        print(f"\nturnos del motor gastados: {0 if FALSO else turnos}")
        shutil.rmtree(cfg.raiz, ignore_errors=True)
        shutil.rmtree(home, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
