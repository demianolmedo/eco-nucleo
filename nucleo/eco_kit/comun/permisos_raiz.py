"""Dueños y permisos de la raíz en el modo de un usuario por agente (NexOS, pedido 10, punto 5).

    eco permisos aplicar --modo usuarios [--simular] [--json]   (con privilegio: al activar el modo y al crear un agente)
    eco permisos revisar [--json]                              (cualquiera; lo usa `eco probar`, comprobación 21)

El núcleo no puede cambiar dueños: este paso lo corre la instalación con root. Deja la raíz así:

| Qué                         | Dueño          | Grupo                 | Modo (carpetas / archivos)        |
|-----------------------------|----------------|-----------------------|-----------------------------------|
| la raíz                     | núcleo         | grupo_cerebro         | 0710: solo entran los del grupo   |
| registro/                   | núcleo         | grupo del núcleo      | 0750 / 0640: los agentes, nada    |
| cola/<agente>/              | núcleo         | grupo del agente      | 2750 / 0640: solo ese agente lee  |
| cerebro/                    | núcleo         | grupo_cerebro         | 2750 / 0640: todos leen, escribe el núcleo (anotar) |
| kit/                        | núcleo         | grupo_cerebro         | lectura (y ejecución) para el grupo |
| panel/                      | el dueño       | grupo del núcleo      | 2750 / 0640: lo escribe el panel, lo lee el núcleo; los agentes, nada |
| compartido/                 | núcleo         | grupo del dueño       | 2750 / 0640: lo escribe el núcleo, lo lee el panel; los agentes, nada |
| agentes/<n>/                | el agente      | grupo del agente      | 2770 / 0660: suyo; el núcleo escribe lo que genera |
| la memoria de un agente     | el agente      | grupo del agente      | 2775 / 0664: los demás leen (la raíz ya deja afuera a los que no son del grupo) |
| todo lo demás               | núcleo         | grupo del núcleo      | sin acceso para otros (credenciales/, servicio/, respaldo-git/...) |

Lo que este paso NO hace (lo declara el sistema: NixOS en NexOS, `pruebas/ataque/preparar-mac.sh` en la Mac):
crear usuarios y grupos. Sí comprueba y nombra lo que falta:
- cada agente con un usuario propio y un grupo propio (el primario);
- el grupo grupo_cerebro con el dueño, el núcleo y todos los agentes;
- el núcleo dentro del grupo de cada agente (para escribir en su carpeta y en su memoria).
"""
import json, os, stat, sys
from . import config, identidad
from .salida import ErrorUso, Negado

try:
    import pwd, grp
except ImportError:
    pwd = grp = None


def _usuario(nombre):
    try:
        return pwd.getpwnam(nombre)
    except (KeyError, TypeError, AttributeError):
        return None


def _grupo_id(gid):
    try:
        return grp.getgrgid(gid)
    except (KeyError, AttributeError):
        return None


def _miembros(g):
    """Nombres de usuario de un grupo, contando a los que lo tienen como primario."""
    if g is None:
        return set()
    res = set(g.gr_mem)
    try:
        res |= {u.pw_name for u in pwd.getpwall() if u.pw_gid == g.gr_gid}
    except Exception:
        pass
    return res


def ids(cfg):
    """{'nucleo': (uid, gid), 'cerebro': gid, 'agentes': {n: (uid, gid)}} y la lista de lo que falta en el sistema."""
    c = identidad.conf(cfg)
    faltan = []
    nu = _usuario(c.get("nucleo"))
    du = _usuario(c.get("dueno"))
    gc = None
    try:
        gc = grp.getgrnam(c.get("grupo_cerebro") or "nexos-cerebro")
    except (KeyError, AttributeError, TypeError):
        faltan.append(f"no existe el grupo {c.get('grupo_cerebro') or 'nexos-cerebro'}")
    if nu is None:
        faltan.append(f"no existe el usuario del núcleo {c.get('nucleo')!r}")
    if du is None:
        faltan.append(f"no existe el usuario del dueño {c.get('dueno')!r}")
    ags = {}
    miembros_c = _miembros(gc)
    for a in cfg.agentes:
        n, us = a["nombre"], a.get("usuario")
        u = _usuario(us)
        if u is None:
            faltan.append(f"el agente {n} no tiene un usuario del sistema" + (f" ({us} no existe)" if us else " (falta usuario en su ficha)"))
            continue
        if u.pw_uid in (getattr(nu, "pw_uid", -1), 0):
            faltan.append(f"el agente {n} usa el usuario del núcleo o root")
            continue
        if du is not None and u.pw_uid == du.pw_uid:   # el agente del dueño (Nexo): su grupo es el del dueño
            g = _grupo_id(u.pw_gid)
            if g is not None and nu is not None and nu.pw_name not in _miembros(g):
                faltan.append(f"el núcleo ({nu.pw_name}) tiene que estar en el grupo {g.gr_name} del dueño, para escribir en la carpeta de {n}")
            ags[n] = (u.pw_uid, u.pw_gid)
            continue
        g = _grupo_id(u.pw_gid)
        otros = [x["nombre"] for x in cfg.agentes if x is not a and _usuario(x.get("usuario")) and _usuario(x.get("usuario")).pw_gid == u.pw_gid]
        if g is None or otros or (gc is not None and u.pw_gid == gc.gr_gid):
            faltan.append(f"el usuario {us} de {n} necesita un grupo primario propio")
        elif nu is not None and nu.pw_name not in _miembros(g):
            faltan.append(f"el núcleo ({nu.pw_name}) tiene que estar en el grupo {g.gr_name} de {n}")
        if gc is not None and us not in miembros_c:
            faltan.append(f"{us} ({n}) tiene que estar en el grupo {gc.gr_name}")
        ags[n] = (u.pw_uid, u.pw_gid)
    if gc is not None:
        for quien in (nu, du):
            if quien is not None and quien.pw_name not in miembros_c:
                faltan.append(f"{quien.pw_name} tiene que estar en el grupo {gc.gr_name}")
    if nu is not None and gc is not None and nu.pw_gid == gc.gr_gid:
        faltan.append("el grupo primario del núcleo no puede ser el grupo del cerebro")
    return {"nucleo": (nu.pw_uid, nu.pw_gid) if nu else None, "cerebro": gc.gr_gid if gc else None, "agentes": ags,
            "dueno": (du.pw_uid, du.pw_gid) if du else None}, faltan


def _dentro(ruta, base):
    ruta, base = os.path.normpath(ruta), os.path.normpath(base)
    return ruta == base or ruta.startswith(base + os.sep)


def reglas(cfg, i):
    """[(ruta, uid, gid, modo carpeta, modo archivo, recursivo)] en orden: las más específicas al final (ganan)."""
    nu, ng = i["nucleo"]
    gc = i["cerebro"]
    r = cfg.raiz
    res = [(r, nu, ng, 0o700, 0o640, True),                     # todo lo demás: del núcleo, sin acceso para otros
           (r, nu, gc, 0o710, None, False),                     # la raíz: solo entran los del grupo del cerebro
           (cfg.r("registro"), nu, ng, 0o750, 0o640, True),
           (cfg.r("cerebro"), nu, gc, 0o2750, 0o640, True),
           (cfg.r("kit"), nu, gc, 0o750, "+gx", True),
           (cfg.r("cola"), nu, ng, 0o711, 0o640, False),
           (cfg.r("agentes"), nu, ng, 0o711, None, False)]
    if i.get("dueno"):  # ecosistema isla y app: panel/conexiones.json lo escribe el panel (el dueño) y lo lee el núcleo
        res.append((cfg.r("panel"), i["dueno"][0], ng, 0o2750, 0o640, True))
        # Capacidades C4: compartido/capacidades-asignadas.json lo escribe el núcleo y lo lee el panel (el dueño)
        res.append((cfg.r("compartido"), nu, i["dueno"][1], 0o2750, 0o640, True))
    for n, (au, ag) in i["agentes"].items():
        res.append((identidad.dir_cola(cfg, n), nu, ag, 0o2750, 0o640, True))
        res.append((cfg.carpeta_agente(n), au, ag, 0o2770, 0o660, True))
        mem = cfg.memoria(n)
        if _dentro(mem, r) and not _dentro(mem, cfg.carpeta_agente(n)):  # las carpetas de arriba, solo para pasar
            p = os.path.dirname(mem)
            while _dentro(p, r) and p != r:
                res.append((p, nu, ng, 0o711, None, False))
                p = os.path.dirname(p)
        res.append((mem, au, ag, 0o2775, 0o664, True))
    return res


def _recorrer(ruta, recursivo):
    if not os.path.lexists(ruta):
        return
    yield ruta, os.path.isdir(ruta) and not os.path.islink(ruta)
    if recursivo and os.path.isdir(ruta) and not os.path.islink(ruta):
        for d, dirs, archs in os.walk(ruta):
            for x in dirs:
                p = os.path.join(d, x)
                yield p, not os.path.islink(p)
            for x in archs:
                yield os.path.join(d, x), False


def _modo_archivo(actual, regla):
    if regla == "+gx":  # kit: el grupo lee; ejecuta lo que el dueño ya ejecuta
        return 0o640 | (0o010 if actual & 0o100 else 0) | (actual & 0o100)
    return regla


def plan(cfg):
    """{ruta: (uid, gid, modo)} final, y lo que falta en el sistema."""
    i, faltan = ids(cfg)
    if i["nucleo"] is None or i["cerebro"] is None:
        return {}, faltan
    destino = {}
    for ruta, uid, gid, md, ma, rec in reglas(cfg, i):
        for p, es_dir in _recorrer(ruta, rec):
            if os.path.islink(p):
                continue
            if es_dir:
                destino[p] = (uid, gid, md)
            elif ma is not None:
                destino[p] = (uid, gid, _modo_archivo(os.stat(p).st_mode & 0o7777, ma))
    return destino, faltan


def _hacer_carpetas(cfg, i):
    for n in i["agentes"]:
        for d in (identidad.dir_cola(cfg, n), cfg.carpeta_agente(n), cfg.memoria(n)):
            os.makedirs(d, exist_ok=True)
    os.makedirs(cfg.r("cola"), exist_ok=True)
    os.makedirs(cfg.r("servicio", "casa-nucleo"), exist_ok=True)   # HOME del núcleo en sus unidades (nucleo --unidades)


def completar_usuarios(cfg, simular=False):
    """Al activar el modo: a cada agente sin `usuario` le da uno libre de la reserva y lo guarda en config.json.
    Devuelve [(agente, usuario)]. ValueError si la reserva no alcanza."""
    import copy
    d = copy.deepcopy(cfg.d)
    dados = []
    for a in d["agentes"]:
        if not a.get("usuario"):
            identidad.asignar(d, a)
            dados.append((a["nombre"], a["usuario"]))
    if dados and not simular:
        ruta = cfg.r("config.json")
        with open(ruta + ".tmp", "w") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(ruta + ".tmp", ruta)
    if dados:
        cfg.__init__(d, cfg.raiz)
    return dados


def aplicar(cfg, simular=False):
    """Aplica el plan (root). Devuelve (cambios, faltan). Con lo que falta en el sistema no toca nada."""
    from . import salida
    try:
        completar_usuarios(cfg, simular)
    except ValueError as ex:
        return [], [str(ex)]
    i, faltan = ids(cfg)
    if faltan:
        return [], faltan
    if not simular:
        if os.geteuid() != 0:
            raise Negado("cambiar dueños necesita privilegio: lo corre la instalación con root")
        _hacer_carpetas(cfg, i)
    destino, _ = plan(cfg)
    cambios = []
    for p in sorted(destino, key=len):
        uid, gid, modo = destino[p]
        st = os.lstat(p)
        if (st.st_uid, st.st_gid, st.st_mode & 0o7777) == (uid, gid, modo):
            continue
        cambios.append((p, uid, gid, modo))
        if not simular:
            os.chown(p, uid, gid)
            os.chmod(p, modo)
    if not simular:
        salida.anotar(cfg.r("registro", "permisos-raiz.log"), f"APLICADO modo usuarios: {len(cambios)} cambios")
        nu, ng = i["nucleo"]
        os.chown(cfg.r("registro", "permisos-raiz.log"), nu, ng)
        os.chmod(cfg.r("registro", "permisos-raiz.log"), 0o640)
    return cambios, faltan


def revisar(cfg):
    """Lista de problemas (vacía si todo está como dice el plan). Solo lee; sirve sin privilegio en lo que se ve."""
    i, faltan = ids(cfg)
    if i["nucleo"] is None or i["cerebro"] is None:
        return faltan
    problemas = list(faltan)
    claves = [cfg.raiz, cfg.r("registro"), cfg.r("cerebro"), cfg.r("cola"), cfg.r("kit"), cfg.r("agentes")]
    claves += [identidad.dir_cola(cfg, n) for n in i["agentes"]] + [cfg.carpeta_agente(n) for n in i["agentes"]] + \
              [cfg.memoria(n) for n in i["agentes"]]
    destino = {}
    for ruta, uid, gid, md, ma, rec in reglas(cfg, i):
        if os.path.isdir(ruta):
            destino[ruta] = (uid, gid, md)
    for p in claves:
        if p not in destino:
            if not os.path.exists(p):
                problemas.append(f"falta {os.path.relpath(p, cfg.raiz)}")
            continue
        try:
            st = os.lstat(p)
        except OSError:
            problemas.append(f"no se puede ver {os.path.relpath(p, cfg.raiz)}")
            continue
        uid, gid, modo = destino[p]
        if (st.st_uid, st.st_gid, st.st_mode & 0o7777) != (uid, gid, modo):
            problemas.append(f"{os.path.relpath(p, cfg.raiz) if p != cfg.raiz else 'la raíz'}: es {st.st_uid}:{st.st_gid} "
                             f"{oct(st.st_mode & 0o7777)}, tiene que ser {uid}:{gid} {oct(modo)}")
    return problemas


def main(argv):
    """eco permisos aplicar --modo usuarios [--simular] [--json] | eco permisos revisar [--json]"""
    args = list(argv)
    como_json = "--json" in args
    if como_json:
        args.remove("--json")
    if os.environ.get("ECO_AGENTE") or os.environ.get("ECO_DESDE_NUCLEO"):
        raise Negado("los permisos de la raíz los aplica la instalación, no un agente ni el núcleo")
    if pwd is None:
        raise ErrorUso("el modo de un usuario por agente es para Linux y la Mac")
    cfg = config.cargar()
    if args[:1] == ["revisar"] and len(args) == 1:
        p = revisar(cfg) if identidad.por_agente(cfg) else ["la raíz está en el modo de un solo usuario"]
        print(json.dumps({"problemas": p}, ensure_ascii=False) if como_json else ("\n".join("- " + x for x in p) or "bien: la raíz está como dice el modo usuarios"))
        return 1 if p else 0
    simular = "--simular" in args
    if simular:
        args.remove("--simular")
    if args == ["aplicar", "--modo", "usuarios"]:
        if not identidad.por_agente(cfg):
            raise ErrorUso('primero hay que poner "usuarios": {"modo": "por_agente", ...} en la configuración')
        cambios, faltan = aplicar(cfg, simular)
        if como_json:
            print(json.dumps({"cambios": [[os.path.relpath(p, cfg.raiz), u, g, oct(m)] for p, u, g, m in cambios], "faltan": faltan}, ensure_ascii=False))
        else:
            for x in faltan:
                print("FALTA: " + x)
            for p, u, g, m in cambios[:200]:
                print(f"{'cambiaría' if simular else 'cambiado'}: {os.path.relpath(p, cfg.raiz)} -> {u}:{g} {oct(m)}")
            print(f"{len(cambios)} cambios" + (" (simulado)" if simular else "") + (f"; {len(faltan)} cosas faltan en el sistema: no se tocó nada" if faltan else ""))
        return 1 if faltan else 0
    print("uso: eco permisos aplicar --modo usuarios [--simular] [--json] | eco permisos revisar [--json]", file=sys.stderr)
    return 2
