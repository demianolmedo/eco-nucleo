"""Procesos en Windows: hijos de un proceso (para encontrar el del motor debajo de la sesión) y su orden. Sin `ps`."""
import json, subprocess


def descendientes(pid):
    orden = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"]
    try:
        datos = json.loads(subprocess.run(orden, capture_output=True, text=True, timeout=20).stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    hijos = {}
    for d in datos if isinstance(datos, list) else [datos]:
        hijos.setdefault(d.get("ParentProcessId"), []).append(d.get("ProcessId"))
    res, pend = [], [pid]
    while pend:
        p = pend.pop()
        for h in hijos.get(p, []):
            if h not in res:
                res.append(h)
                pend.append(h)
    return res


def entorno_de(pid, variable):
    """En Windows no se lee el entorno de otro proceso: la comprobación de "la llave del proceso es la suya" queda sin hacer."""
    return None
