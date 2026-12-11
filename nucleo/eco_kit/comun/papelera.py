"""Papelera de notas (fase 7): lo olvidado se mueve a <raíz>/papelera/<fecha>/<ruta relativa> y se recupera durante 30 días.
Al salir del cerebro, el buscador lo deja de encontrar en la próxima indexación (indexar() quita lo que ya no está)."""
import os, shutil, time

DIAS = 30


def _items(cfg):
    base = cfg.r("papelera")
    if not os.path.isdir(base):
        return []
    res = []
    for sello in sorted(os.listdir(base)):
        d = os.path.join(base, sello)
        if not os.path.isdir(d) or not sello[:8].isdigit():
            continue
        for raiz, _, archivos in os.walk(d):
            for a in archivos:
                if a.endswith(".md"):
                    p = os.path.join(raiz, a)
                    res.append({"_ruta": p, "_rel": os.path.relpath(p, d), "_sello": sello})
    return res


def listar(cfg):
    from ..servicio import datos
    items = _items(cfg)
    ids = datos._ids(cfg, "notas", [x["_rel"] for x in items])
    res = []
    for x in items:
        t = time.mktime(time.strptime(x["_sello"][:15], "%Y%m%d-%H%M%S"))
        res.append({**x, "id": f"N-{ids[x['_rel']]}", "titulo": os.path.splitext(os.path.basename(x["_rel"]))[0][:200],
                    "cuando": datos.iso(t), "vence": datos.iso(t + DIAS * 86400), "_t": t})
    return res


def recuperar(cfg, nid):
    """Devuelve la ruta relativa recuperada. ValueError si no está o si ya existe otra nota en su lugar."""
    x = next((i for i in listar(cfg) if i["id"] == nid), None)
    if not x:
        raise ValueError("no está en la papelera")
    dest = os.path.join(cfg.raiz, x["_rel"])
    if os.path.exists(dest):
        raise ValueError("ya hay una nota con ese nombre en su lugar")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(x["_ruta"], dest)
    return x["_rel"]


def vaciar_vencidas(cfg, ahora=None):
    ahora = ahora or time.time()
    quitadas = 0
    for x in listar(cfg):
        if ahora - x["_t"] > DIAS * 86400:
            os.remove(x["_ruta"])
            quitadas += 1
    return quitadas
