"""Antigravity CLI (`agy`), de Google. Pedido 2 de NexOS: por ahora solo GENERA su configuración (GENERADOR, no MOTOR: la app
no lo ofrece como motor de un agente y la política no suma sus piezas; abrir, entregar y el estado fino llegan cuando
haga falta correrlo desde el núcleo).

Lo que lee `agy`, según la documentación oficial (leída el 9-dic-2026; CLI 1.5.16 del 24-nov-2026 en api/releases.json):
- https://antigravity.google/docs/rules.md y docs/customization-discovery.md: reglas en el archivo del estándar agents.md
  (INSTRUCCIONES, abajo) o en `GEMINI.md`, y en
  `.agents/rules/*.md` de la carpeta donde arranca `agy` y de cada carpeta superior hasta la raíz del repositorio (si no hay
  repositorio, solo esa carpeta); además las personales de `~/.gemini/`. Se ACUMULAN: no se reemplazan.
- docs/mcp.md: servidores MCP en `<carpeta>/.agents/mcp_config.json` (o el personal `~/.gemini/config/mcp_config.json`),
  {"mcpServers": {"<nombre>": {"command", "args", "env"}}}.
- docs/skills.md: skills en `<carpeta>/.agents/skills/<nombre>/SKILL.md` (o las personales en ~/.gemini/config/skills).
  La spec de NexOS decía ~/.agents/skills: esa carpeta no aparece en la documentación de Antigravity.

Decisión: todo va en la carpeta del agente (su archivo de instrucciones y agentes/<n>/.agents/), nunca en ~/.gemini del
usuario. Así cada agente lleva su propia identidad en el MCP (ECO_AGENTE) y no se pisa la configuración personal. El archivo
de instrucciones es el del estándar agents.md, que otros motores también leen: el texto sale de base.instrucciones_un_archivo
(rol, ficha, cuerpo y reglas comunes), así que es el mismo para todos los que lo comparten. No se escribe GEMINI.md: agy lo
sumaría y las reglas quedarían dos veces.
Sin verificar con `agy` corriendo: qué devuelve su estado de sesión (la credencial vive en el llavero del sistema, compartida
con la app de Antigravity; el núcleo nunca la lee) y el formato de sus hooks (docs/hooks): el hook de permisos queda pendiente.
"""
import json, os, shutil, subprocess, tempfile
from .. import plataforma
from .base import Motor

NOMBRE = "antigravity"
BINARIOS = ("agy",)
INSTRUCCIONES = "AGENTS.md"   # el del estándar agents.md (docs/rules.md); lo leen varios motores
DIR_AGENTE = ".agents"
HEREDADOS = (INSTRUCCIONES, "GEMINI.md", ".agents", ".agent", "_agents", "_agent")  # lo que agy carga de las carpetas superiores


def _pruebas(cfg):
    return (cfg.d.get("pruebas") or {}) if cfg is not None else {}


def binario(cfg=None):
    return _pruebas(cfg).get("agy_bin") or plataforma.buscar("agy") or "agy"


def archivos(cfg, n, kit):
    """[(ruta relativa a la raíz, texto)]: el archivo de instrucciones, .agents/mcp_config.json con el MCP "eco" y las skills."""
    from . import base
    a = cfg.agente(n)
    res = [(f"agentes/{n}/{INSTRUCCIONES}", base.instrucciones_un_archivo(cfg, a, *base.partes_instrucciones(cfg, a), kit))]
    res.append((f"agentes/{n}/{DIR_AGENTE}/mcp_config.json",
                json.dumps({"mcpServers": {"eco": base.mcp_eco(cfg, n)}}, indent=1, ensure_ascii=False) + "\n"))
    res += [(f"agentes/{n}/{DIR_AGENTE}/skills/{sk}/SKILL.md", txt) for sk, txt in base.comun(kit)["skills"]]
    return res


class Antigravity(Motor):
    NOMBRE = NOMBRE

    def detectar(self, cfg=None):
        """Corre `agy --version` con una casa temporal y vacía: nunca con la configuración del usuario (~/.gemini)."""
        b = binario(cfg)
        if not (os.path.isfile(b) or shutil.which(b)):
            return {"instalado": False, "version": None, "ruta": None, "firma_ok": None}
        casa = tempfile.mkdtemp(prefix="eco-agy-")
        try:
            r = subprocess.run([b, "--version"], capture_output=True, text=True, timeout=20,
                               env={"PATH": plataforma.path_programas(), "HOME": casa, "XDG_CONFIG_HOME": os.path.join(casa, ".config")})
            v = (r.stdout.strip() or r.stderr.strip()).splitlines()[-1][:80] if r.returncode == 0 and (r.stdout or r.stderr) else None
        except (OSError, subprocess.SubprocessError, IndexError):
            v = None
        finally:
            shutil.rmtree(casa, ignore_errors=True)
        return {"instalado": bool(v), "version": v, "ruta": shutil.which(b) or b if v else None, "firma_ok": None}

    def sesion_estado(self, cfg, cuenta=None):
        """La sesión de agy está en el llavero del sistema (docs/install.md: "Local silent keyring sign-in") y el núcleo no la
        lee. Con la clave de Gemini por entorno (GEMINI_API_KEY en `pruebas.entorno` o en el del proceso) es "clave"; si no,
        "sin-sesion" hasta poder comprobarlo con agy corriendo [sin verificar]."""
        if os.environ.get("GEMINI_API_KEY") or (_pruebas(cfg).get("entorno") or {}).get("GEMINI_API_KEY"):
            return "clave"
        return "sin-sesion"

    def generar(self, cfg, agente):
        from . import base
        if not base.ofrecido(cfg, NOMBRE):      # NexOS sin la conexión del panel: no se genera nada (la imagen pública no lo trae)
            raise base.MotorNoDisponible("Antigravity no está en este equipo")
        return {"rutas": base.generar_todos(cfg, agente, motores=[NOMBRE])[NOMBRE],
                "instrucciones": os.path.join(cfg.carpeta_agente(agente), INSTRUCCIONES)}

    def capacidades(self):
        return {"canal_oficial": False, "hooks": True, "mcp": True, "sesion_viva": False}


GENERADOR = Antigravity()
