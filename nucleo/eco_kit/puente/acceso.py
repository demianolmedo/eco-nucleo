"""Quién puede escribirle al bot de un agente (E10): solo los identificadores numéricos de su lista de permitidos."""


def admitido(cfg, agente, user_id):
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return False
    return uid > 0 and str(uid) in {str(x) for x in cfg.permitidos_bot(agente)}


def persona(cfg, agente, user_id):
    """El id de persona de la configuración (para el remitente del mensaje a2a); si no está, 'persona'."""
    if cfg.dueno.get("telegram_id") and str(cfg.dueno["telegram_id"]) == str(user_id):
        return "dueno"
    return next((p["id"] for p in cfg.personas_de(agente) if str(p.get("telegram_id")) == str(user_id)), "persona")
