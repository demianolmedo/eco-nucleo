#!/usr/bin/python3
"""Hace de dueño en una instalación de prueba: corre, con una terminal de verdad (pty), lo que solo el dueño puede hacer.
Solo para pruebas con claude-falso: carga credenciales falsas.

Uso: dueno_de_prueba.py aprobar <raíz> "<nombre de la empresa>"
     dueno_de_prueba.py credenciales <raíz>
     dueno_de_prueba.py desinstalar <raíz> "<nombre de la empresa>"
"""
import json, os, pty, pwd, select, sys, time


def en_terminal(orden, respuestas, env, espera=90):
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(orden[0], orden, env)
    salida, pendientes, limite = b"", list(respuestas), time.time() + espera
    while time.time() < limite:
        listo, _, _ = select.select([fd], [], [], 0.3)
        if listo:
            try:
                dato = os.read(fd, 4096)
            except OSError:
                break
            if not dato:
                break
            salida += dato
            if pendientes and salida.rstrip().endswith(b":"):
                os.write(fd, (pendientes.pop(0) + "\n").encode())
    _, estado = os.waitpid(pid, 0)
    return os.WEXITSTATUS(estado), salida.decode(errors="ignore")


def main():
    accion, raiz = sys.argv[1], os.path.abspath(sys.argv[2])
    env = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": pwd.getpwuid(os.getuid()).pw_dir, "TERM": "xterm",
           "ECO_RAIZ": raiz, "ECO_SIN_NOTIFICACIONES": "1"}
    eco = os.path.join(raiz, "kit", "eco")
    if not os.path.exists(eco):
        eco = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "eco")
    if accion == "aprobar":
        c, s = en_terminal([eco, "instalar", "aprobar", "--raiz", raiz], [sys.argv[3]], env)
        print(s.strip().splitlines()[-1])
        return c
    if accion == "credenciales":
        d = json.load(open(os.path.join(raiz, "config.json")))
        if "pruebas" not in d:
            print("esta raíz no es de prueba: no cargo credenciales falsas")
            return 3
        for a in d["agentes"]:
            clases = ["modelo"] + (["bot"] if a.get("canal", "ninguno" if a["rol"] == "auditor" else "telegram") == "telegram" else [])
            for clase in clases:
                c, s = en_terminal([eco, "credencial", "poner", a["nombre"], clase], [f"credencial-falsa-de-prueba-{a['nombre']}-{clase}-0123456789"], env)
                print(f"{a['nombre']} {clase}: {'cargada' if c == 0 else 'FALLÓ'}")
        c, s = en_terminal([eco, "credencial", "poner", "avisos"], ["credencial-falsa-de-prueba-avisos-0123456789"], env)
        print(f"avisos: {'cargada' if c == 0 else 'FALLÓ'}")
        return c
    if accion == "desinstalar":
        c, s = en_terminal([eco, "desinstalar", "--raiz", raiz], [sys.argv[3], "s"], env)
        print(s.strip().splitlines()[-1])
        return c
    print(__doc__)
    return 2


sys.exit(main())
