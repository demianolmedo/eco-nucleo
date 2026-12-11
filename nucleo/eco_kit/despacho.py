"""Despacho de subcomandos. Códigos de salida: 0 bien; 1 hay fallas; 2 uso o configuración; 3 negado por seguridad."""
import importlib, os, sys

TABLA = {
    "instalar": "eco_kit.instalador.principal",
    "desinstalar": "eco_kit.instalador.desinstalar",
    "actualizar": "eco_kit.instalador.actualizar",
    "credencial": "eco_kit.mac.credenciales",
    "sesion": "eco_kit.mac.sesion",
    "decir": "eco_kit.mac.decir",
    "dueno": "eco_kit.comun.dueno",
    "tarea": "eco_kit.mac.tareas",
    "permiso": "eco_kit.mac.permisos",
    "latido": "eco_kit.mac.latido",
    "estado": "eco_kit.comun.estado",
    "memoria": "eco_kit.comun.memoria",
    "handoff": "eco_kit.comun.handoff",
    "buscar": "eco_kit.comun.buscador",
    "cerebro": "eco_kit.comun.cerebro",
    "avisar": "eco_kit.comun.avisar",
    "medir": "eco_kit.comun.medir",
    "probar": "eco_kit.mac.probar",
    "servicio": "eco_kit.servicio.servidor",   # fase 3: API local para la ventana
    "cupo": "eco_kit.comun.cupo",
    "equipo": "eco_kit.comun.paquete_equipo",  # fase 9: exportar e importar equipo (sin credenciales)              # fase 8b: medidor de cupo y `eco cupo linea` (el script de la línea de estado)
    "mcp": "eco_kit.mcp.servidor",             # fase 8: servidor MCP "eco" por stdio (lo lanza el motor)
    "herramientas": "eco_kit.comun.herramientas",
    "agente": "eco_kit.mac.propuestas",       # fase 7: eco agente proponer (solo el coordinador)
    "skill": "eco_kit.mac.propuestas",        # fase 7: eco skill proponer / verificar
    "supervisor": "eco_kit.comun.supervisor",
    "turno": "eco_kit.comun.apedido",           # NexOS pedido 6: el lanzador marca los turnos de los agentes a pedido   # fase 7: vigía de agentes quietos con trabajo pendiente
    "origen": "eco_kit.comun.origen",           # NexOS, pedido 7: el lanzador marca si el turno es un pedido del dueño
    "relevo": "eco_kit.comun.relevo",
    "maquina": "eco_kit.comun.maquina",         # NexOS, conciencia de la máquina: `eco maquina estado|diario` (timers de systemd)
    "nucleo": "eco_kit.comun.nucleo",           # NexOS, pedido 10: el núcleo detrás de un socket (un usuario por agente)
    "permisos": "eco_kit.comun.permisos_raiz",  # NexOS, pedido 10: dueños y permisos de la raíz (con privilegio)           # NexOS, pedido 3: el hilo entre motores (anotar turnos y armar el relevo)
}


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "ayuda"):
        print("uso: eco <subcomando> [argumentos]\nsubcomandos: " + ", ".join(sorted(TABLA)))
        return 0 if argv else 2
    sub = argv[0]
    if sub not in TABLA:
        print(f"eco: subcomando desconocido: {sub}", file=sys.stderr)
        return 2
    from eco_kit.comun.salida import Negado, ErrorUso
    from eco_kit.comun import avisar
    from eco_kit import plataforma
    from eco_kit.mac import notificar
    if plataforma.ES_LINUX:  # pedido 1 de NexOS: notify-send (en Mac y Windows, como estaba)
        notificar = plataforma.modulo("notificar")
    if not os.environ.get("ECO_SIN_NOTIFICACIONES"):
        avisar.notificador_local = notificar.notificar
    from eco_kit.mac import decir as _decir
    avisar.a2a = _decir.decir  # 1.2.3b: a2a de los avisos con canal coordinador (comun no importa mac)
    from eco_kit.comun import buscador
    from eco_kit.mac import permisos
    buscador.aprobacion_chat = permisos.desde_chat  # 1.2.1
    try:
        return importlib.import_module(TABLA[sub]).main(argv[1:]) or 0
    except Negado as e:
        print(f"NEGADO: {e}", file=sys.stderr)
        return 3
    except ErrorUso as e:
        print(f"eco {sub}: {e}", file=sys.stderr)
        return 2
