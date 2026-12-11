"""Fichas de personas del cerebro, generadas desde la configuración (solo lectura para los agentes)."""
import os


def texto(cfg, p):
    jefe = next((x["nombre"] for x in cfg.personas if x["id"] == p.get("reporta_a")), None)
    campos = [("Área", p.get("area")), ("Cargo", p.get("cargo")), ("Reporta a", jefe), ("Agente que la atiende", p.get("agente"))]
    cuerpo = "\n".join(f"- **{k}:** {v}" for k, v in campos if v)
    return (f"---\nname: persona-{p['id']}\ndescription: \"Ficha de {p['nombre']}\"\ntype: persona\n---\n\n# {p['nombre']}\n\n{cuerpo}\n\n"
            "Ficha generada desde la configuración. Para cambiarla se cambia la configuración, no este archivo.\n")


def generar(cfg):
    """Devuelve {ruta relativa a la raíz: contenido} de todas las fichas."""
    return {os.path.join("cerebro", "personas", f"{p['id']}.md"): texto(cfg, p) for p in cfg.personas}
