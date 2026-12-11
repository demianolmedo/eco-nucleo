"""Lo irreversible (PLAN 5, E15): cinco clases de acciones que SIEMPRE piden aprobación y nunca ofrecen "Siempre".

1. borrar fuera de su carpeta · 2. escribirle a alguien de afuera · 3. instalar · 4. pagar · 5. cambiar datos de un sistema
de la empresa. Este módulo solo CLASIFICA; qué se permite lo decide politica.py. Lo usan la API (marca `irreversible` y
rechaza "siempre") y las pruebas de E15."""
import os, re, shlex

BORRAR = {"rm", "rmdir", "unlink", "shred", "trash", "srm"}
INSTALAR_CMD = {"brew", "npm", "pnpm", "yarn", "pip", "pip3", "pipx", "uv", "gem", "cargo", "apt", "apt-get", "port", "softwareupdate", "installer", "go"}
INSTALAR_SUB = {"install", "add", "i", "upgrade", "update", "tool", "-i"}
ENVIAR_CMD = {"mail", "mailx", "sendmail", "msmtp", "mutt"}
PAGO = re.compile(r"\b(stripe|paypal|mercado\s*pago|checkout|charge|payment|pago|pagar|transfer(encia)?|invoice\s+pay)\b", re.I)
SQL_ESCRIBE = re.compile(r"\b(insert|update|delete|drop|alter|truncate|replace|merge)\b", re.I)
MCP_ESCRIBE = re.compile(r"(send|create|update|delete|write|insert|append|post|reply|pay|charge|transfer|modify|set)", re.I)
MCP_AFUERA = re.compile(r"(gmail|mail|outlook|slack|whatsapp|sms|twilio|email)", re.I)
MCP_EMPRESA = re.compile(r"(sheet|planilla|excel|database|base_?de_?datos|db|sql|crm|erp|airtable|notion|hubspot|salesforce|calendar|calendario|"
                         r"contab|factur|inventario|stock|clientes|pedidos)", re.I)

CLASES = {"borrar": "Borrar fuera de su carpeta", "escribir-afuera": "Escribirle a alguien de afuera", "instalar": "Instalar",
          "pagar": "Pagar", "datos-empresa": "Cambiar datos de un sistema de la empresa"}


def _tokens(orden):
    try:
        lex = shlex.shlex(orden, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return orden.split()


def _segmentos(orden):
    seg = []
    for t in _tokens(orden) + [";"]:
        if t in (";", "&&", "||", "|", "&"):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(t)


def _dentro(ruta, base):
    r, b = os.path.realpath(ruta), os.path.realpath(base)
    return r == b or r.startswith(b + os.sep)


def clase(tool, entrada, carpeta_agente=None):
    """Devuelve la clave de la clase irreversible ("borrar", "escribir-afuera", "instalar", "pagar", "datos-empresa") o None."""
    e = entrada or {}
    if tool == "Bash":
        orden = e.get("command", "")
        if PAGO.search(orden):
            return "pagar"
        for seg in _segmentos(orden):
            base = os.path.basename(seg[0]) if seg else ""
            if base == "sudo" and len(seg) > 1:
                seg, base = seg[1:], os.path.basename(seg[1])
            args = [a for a in seg[1:] if not a.startswith("-")]
            if base in BORRAR:
                if not carpeta_agente or not args or any(not _dentro(os.path.join(carpeta_agente, os.path.expanduser(a)), carpeta_agente) for a in args):
                    return "borrar"
            if base in INSTALAR_CMD and any(a in INSTALAR_SUB for a in seg[1:3]):
                return "instalar"
            if base == "eco" and seg[1:2] == ["instalar"]:
                return "instalar"
            if base in ENVIAR_CMD:
                return "escribir-afuera"
            if base in ("curl", "wget", "http") and any(a in ("-X", "--request", "-d", "--data", "--data-binary", "-F", "--form", "--upload-file", "-T", "POST", "PUT") for a in seg):
                return "escribir-afuera"
            if base in ("psql", "mysql", "sqlite3", "mongosh") and SQL_ESCRIBE.search(" ".join(seg)):
                return "datos-empresa"
        return None
    if tool.startswith("mcp__") and not tool.startswith("mcp__plugin_telegram_telegram__"):
        nombre = tool.lower()
        if PAGO.search(nombre.replace("_", " ")):
            return "pagar"
        if MCP_ESCRIBE.search(nombre):
            if MCP_AFUERA.search(nombre):
                return "escribir-afuera"
            if MCP_EMPRESA.search(nombre):
                return "datos-empresa"
    if tool.startswith("mcp__plugin_telegram_telegram__") and "reply" in tool:
        return None  # responderle al dueño por su bot no es "afuera"
    return None
