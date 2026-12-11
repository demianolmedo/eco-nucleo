"""Respaldo en git local de memorias, cerebro y configuración; guardia de los índices; reposición.

Un solo repositorio: el directorio git está en <raíz>/respaldo-git y su árbol de trabajo es la raíz, limitado
por reglas de exclusión. Mismo disco, mismo usuario: sirve contra errores y borrados, no contra la pérdida del disco.
"""
import os, re, subprocess, sys
from . import config, avisar
from .salida import ErrorUso, anotar

def _excluir():
    """Reglas del respaldo git: cerebro, configuración y la memoria de cada agente (dónde vive la memoria lo dice el motor)."""
    from ..motores import base as motores
    return "\n".join(["/*", "!/cerebro", "!/config.json", *motores.juntar("EXCLUIR_GIT"), ".DS_Store"]) + "\n"

ENLACE = re.compile(r"[A-Za-z0-9_.\-/]+\.md")


def git(cfg, *args, check=True):
    env = dict(os.environ, GIT_DIR=cfg.r("respaldo-git"), GIT_WORK_TREE=cfg.raiz,
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    r = subprocess.run(["git", "-c", "user.name=eco", "-c", "user.email=eco@localhost", "-c", "core.quotepath=false", *args],
                       cwd=cfg.raiz, env=env, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise ErrorUso(f"git {' '.join(args[:2])}: {r.stderr.strip()[:300]}")
    return r


def iniciar(cfg):
    if not os.path.exists(cfg.r("respaldo-git", "HEAD")):
        git(cfg, "init", "-q")
    with open(cfg.r("respaldo-git", "info", "exclude"), "w") as f:
        f.write(_excluir())
    return commit(cfg, "instalación")


def commit(cfg, mensaje, excluir=()):
    git(cfg, "add", "-A")
    for ruta in excluir:
        git(cfg, "reset", "-q", "--", ruta, check=False)
    if git(cfg, "diff", "--cached", "--quiet", check=False).returncode == 0:
        return False
    git(cfg, "commit", "-q", "-m", mensaje)
    return True


def _en_head(cfg, rel):
    r = git(cfg, "show", f"HEAD:{rel}", check=False)
    return r.stdout if r.returncode == 0 else None


def guardia(cfg, aceptar=None):
    """Revisa cada índice de memoria contra el último commit. Devuelve la lista de problemas (clave, texto)."""
    problemas, retener = [], []
    for n in cfg.nombres():
        ind = os.path.join(cfg.memoria(n), "MEMORY.md")
        rel = os.path.relpath(ind, cfg.raiz)
        clave_p, clave_t = f"memoria-perdida-{n}", f"memoria-tope-{n}"
        if not os.path.exists(ind):
            problemas.append((clave_p, f"Memoria de {n}: falta el índice MEMORY.md. Para reponerlo: eco memoria reponer {rel}"))
            retener.append(rel)
            continue
        ahora = open(ind, errors="ignore").read()
        lineas, kb = ahora.count("\n"), len(ahora.encode()) / 1024
        if lineas > cfg.mant["indice_lineas"] or kb > cfg.mant["indice_kb"]:
            problemas.append((clave_t, f"Memoria de {n}: el índice tiene {lineas} líneas y {kb:.0f} KB. Claude Code solo carga "
                                       f"{cfg.mant['indice_lineas']} líneas o {cfg.mant['indice_kb']} KB: hay que resumirlo."))
        else:
            avisar.bien(cfg, clave_t)
        antes = _en_head(cfg, rel)
        if antes is not None and aceptar != n:
            perdidos = set(ENLACE.findall(antes)) - set(ENLACE.findall(ahora))
            l_antes = antes.count("\n")
            if len(perdidos) >= 5 or (l_antes >= 10 and lineas < l_antes * 0.8):
                problemas.append((clave_p, f"Memoria de {n}: el índice perdió {len(perdidos)} enlaces (de {l_antes} a {lineas} líneas). "
                                           f"Si fue un error: eco memoria reponer {rel}   Si fue a propósito: eco memoria guardia --aceptar {n}"))
                retener.append(rel)
                continue
        avisar.bien(cfg, clave_p)
    hecho = commit(cfg, "guardia" if not aceptar else f"guardia: índice de {aceptar} aceptado", excluir=retener)
    for clave, texto in problemas:
        avisar.problema(cfg, clave, texto)
    anotar(cfg.r("registro", "guardia.log"), f"commit={'sí' if hecho else 'no'} problemas={len(problemas)}")
    return problemas


def reponer(cfg, ruta):
    """Trae del git la última versión guardada de un archivo."""
    rel = os.path.relpath(os.path.abspath(os.path.join(cfg.raiz, ruta)) if not os.path.isabs(ruta) else ruta, cfg.raiz)
    if rel.startswith(".."):
        raise ErrorUso("la ruta tiene que estar dentro de la raíz")
    if git(cfg, "checkout", "HEAD", "--", rel, check=False).returncode == 0:
        return rel
    ult = git(cfg, "rev-list", "-n", "1", "HEAD", "--", rel, check=False).stdout.strip()
    if ult and git(cfg, "checkout", f"{ult}^", "--", rel, check=False).returncode == 0:
        return rel
    raise ErrorUso(f"no hay una versión guardada de {rel}")


def main(argv):
    cfg = config.cargar()
    if argv[:1] == ["guardia"]:
        aceptar = argv[2] if argv[1:2] == ["--aceptar"] and len(argv) > 2 else None
        if aceptar:
            cfg.agente(aceptar)
        p = guardia(cfg, aceptar)
        for _, t in p:
            print("AVISO:", t)
        print(f"guardia: {len(p)} problemas")
        return 1 if p else 0
    if argv[:1] == ["reponer"] and len(argv) == 2:
        print("repuesto:", reponer(cfg, argv[1]))
        return 0
    print("uso: eco memoria guardia [--aceptar <agente>] | eco memoria reponer <ruta>", file=sys.stderr)
    return 2
