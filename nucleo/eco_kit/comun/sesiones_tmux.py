"""Implementación de comun/sesiones.py con tmux: el único archivo del núcleo que conoce tmux (fase 3).

Viene de eco_kit/mac/tmux.py del kit 1.2.3b. El núcleo usa su propio servidor (`tmux -L <servidor>`), separado de
cualquier otra sesión de tmux del usuario. En la fase 4 la reemplaza el anfitrión de sesiones propio.
"""
import os, shlex, shutil, subprocess

NOMBRE = "tmux"
PRIORIDAD = 1  # fase 4: queda para las pruebas y de respaldo; el anfitrión va primero si está
BIN = shutil.which("tmux") or next((p for p in ("/opt/homebrew/bin/tmux", "/usr/local/bin/tmux") if os.path.exists(p)), "tmux")
BINARIOS = ("tmux",)  # órdenes que un agente nunca corre (las suma la política)
TECLAS = {"enter": "Enter", "esc": "Escape", "ctrl-c": "C-c", "ctrl-d": "C-d", "arriba": "Up", "abajo": "Down", "tab": "Tab"}


def t(cfg, *args):
    env = {k: v for k, v in os.environ.items() if k != "TMUX"}
    return subprocess.run([BIN, "-L", cfg.servidor_sesiones, *args], capture_output=True, text=True, env=env)


def disponible():
    return bool(shutil.which(BIN) or os.path.exists(BIN))


def version():
    try:
        return subprocess.run([BIN, "-V"], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def existe(cfg, sesion):
    return t(cfg, "has-session", "-t", f"={sesion}").returncode == 0


def lista(cfg):
    r = t(cfg, "list-sessions", "-F", "#{session_name}")
    return r.stdout.split() if r.returncode == 0 else []


def nueva(cfg, sesion, orden, ancho=200, alto=50):
    """orden: lista de argumentos. tmux la recibe como una sola línea de shell: cada argumento va citado con shlex.quote."""
    linea = " ".join(shlex.quote(a) for a in orden)
    r = t(cfg, "new-session", "-d", "-s", sesion, "-x", str(ancho), "-y", str(alto), linea)
    return r.returncode == 0, r.stderr.strip()[:200]


def matar(cfg, sesion):
    return t(cfg, "kill-session", "-t", f"={sesion}").returncode == 0


def pid(cfg, sesion):
    r = t(cfg, "list-panes", "-t", f"={sesion}:", "-F", "#{pane_pid}")
    try:
        return int(r.stdout.split()[0])
    except (IndexError, ValueError):
        return None


def capturar(cfg, sesion, colores=False):
    r = t(cfg, "capture-pane", "-p", *(("-e",) if colores else ()), "-t", f"={sesion}:")
    return r.stdout if r.returncode == 0 else ""


def pegar(cfg, sesion, texto):
    """Pega el texto de una vez (pegado con corchetes), sin Enter."""
    buf = f"eco-{os.getpid()}"
    if t(cfg, "set-buffer", "-b", buf, "--", texto).returncode != 0:
        return False
    return t(cfg, "paste-buffer", "-p", "-d", "-b", buf, "-t", f"={sesion}:").returncode == 0


def teclas(cfg, sesion, *nombres):
    return t(cfg, "send-keys", "-t", f"={sesion}:", *(TECLAS[n] for n in nombres)).returncode == 0


def mirando(cfg, sesion):
    r = t(cfg, "list-clients", "-t", f"={sesion}")
    return len(r.stdout.splitlines()) if r.returncode == 0 else 0


def apagar(cfg):
    return t(cfg, "kill-server").returncode == 0


def como_ver(cfg):
    """Texto para el dueño: dónde mirar las sesiones (para PLAN.md y el informe de instalación)."""
    return f"servidor de tmux propio: `tmux -L {cfg.servidor_sesiones}`"
