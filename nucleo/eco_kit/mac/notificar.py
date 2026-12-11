"""Notificación local de macOS: respaldo cuando un aviso no se pudo entregar por Telegram.
Con ECO_SIN_NOTIFICACIONES (pruebas, servicio de prueba, prueba diaria) no muestra nada: las pruebas nunca deben sacar un
aviso en la pantalla del dueño (9-dic-2026)."""
import os, subprocess


def notificar(titulo, texto):
    if os.environ.get("ECO_SIN_NOTIFICACIONES"):
        return
    limpio = lambda s: s.replace("\\", " ").replace('"', "'").replace("\n", " ")[:200]
    subprocess.run(["osascript", "-e", f'display notification "{limpio(texto)}" with title "{limpio(titulo)}"'], capture_output=True, timeout=10)
