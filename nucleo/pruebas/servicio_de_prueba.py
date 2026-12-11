#!/usr/bin/python3
"""Servicio local de prueba (fase 3): una raíz temporal con claude-falso, un servidor de sesiones propio y la API en
127.0.0.1. Para la ventana (fase 2 y 6) y para pruebas a mano. Sin tokens ni cuentas reales.

Uso:
  ECO_LLAVE_PRUEBA=<llave> python3 nucleo/pruebas/servicio_de_prueba.py [--pedidos N]
  - La llave la elige quien prueba; el núcleo guarda solo su sha256 (no queda en ningún archivo).
  - Imprime una línea JSON: {"puerto": ..., "raiz": ...}. Ctrl-C apaga todo y borra la raíz.
  - ECO_ORIGEN_DEV=http://localhost:5173 suma ese Origin a los permitidos (Vite).
  - Trae la ruta /v1/prueba/decir (solo en este modo) para mandar un mensaje a2a desde afuera.
  - Pedido 5 (modo web): `--interfaz <carpeta>` sirve la interfaz compilada en el mismo puerto; `--puerto N` lo fija;
    ECO_PRUEBA_INFO=<archivo> deja ahí la misma línea JSON (para quien no lee la salida, como el webServer de Playwright).
"""
import copy, json, os, shutil, signal, sys, tempfile, time

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, K)
from eco_kit.comun import config, perfiles, sesiones
from eco_kit.mac import credenciales, sesion
from eco_kit.servicio import servidor, llave_dueno


def armar(raiz, pedidos=0):
    d = json.load(open(os.path.join(K, "config.ejemplo.json")))
    d.update(esquema=2, despiertos_max=2, credenciales_en="archivo", avisos={"canal": "ninguno"},
             pruebas={"claude_bin": os.path.join(K, "pruebas", "claude-falso"), "misma_llave": True, "sin_puente": True})
    d["empresa"]["slug"] = "eco-prueba-app"
    d["agentes"].append({"nombre": "administracion", "rol": "area", "funcion": "Lleva pagos y cobranza", "canal": "ninguno"})
    cfg = config.Cfg(d, raiz)
    for sub in ("cerebro/personas", "credenciales", "registro", "auditoria", "perfiles", "credenciales/canales"):
        os.makedirs(cfg.r(*sub.split("/")), exist_ok=True)
    os.symlink(K, cfg.r("kit"))
    with open(cfg.r("config.json"), "w") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    open(cfg.r("AUTORIZACION.md"), "w").write("Autorización de prueba: raíz temporal del servicio de prueba, sin datos reales.\n")
    for n in cfg.nombres():
        os.makedirs(cfg.carpeta_agente(n), exist_ok=True)
        os.makedirs(cfg.memoria(n), exist_ok=True)
        for pl in ("MEMORY.md", "handoff_latest.md"):
            shutil.copy(os.path.join(K, "plantillas", "memoria", pl), cfg.memoria(n))
        with open(cfg.perfil(n), "w") as f:
            json.dump(perfiles.generar(cfg, n), f)
        credenciales._escribir(cfg.llave_modelo(n), f"llave-falsa-de-prueba-{n}-000000")
    shutil.copy(os.path.join(K, "plantillas", "memoria", "estado_vigente.md"), cfg.r("cerebro"))
    if pedidos:
        ped = {f"P-{i}": {"agente": cfg.nombres()[i % len(cfg.nombres())], "herramienta": "Bash",
                          "entrada": {"command": f"python3 /opt/x-{i}.py", "description": f"Informe de prueba {i}"},
                          "accion": f"python3 /opt/x-{i}.py", "huella": f"{i:016x}", "clase": "dueno",
                          "estado": "abierto" if i > pedidos - 15 else "aprobado una vez", "creado": time.time() - (pedidos - i) * 300,
                          "enviado_a": "dueno"} for i in range(1, pedidos + 1)}
        json.dump({"n": pedidos, "pedidos": ped, "una_vez": {}, "prohibidos": []}, open(cfg.r("registro", "permisos.json"), "w"))
    return cfg


def main():
    llave = os.environ.get("ECO_LLAVE_PRUEBA", "")
    if len(llave) < 16:
        print("falta ECO_LLAVE_PRUEBA (16 caracteres o más)", file=sys.stderr)
        return 2
    pedidos = int(sys.argv[sys.argv.index("--pedidos") + 1]) if "--pedidos" in sys.argv else 0
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="eco-servicio-prueba-"))
    raiz = os.path.join(tmp, "raiz")
    os.environ["ECO_RAIZ"] = raiz
    os.environ["ECO_SIN_NOTIFICACIONES"] = "1"
    os.environ["ECO_PRUEBAS_SIN_AVISOS"] = "1"   # que las sesiones de prueba (claude-falso) tampoco avisen en la pantalla
    cfg = armar(raiz, pedidos)
    llave_dueno.guardar_huella(cfg, llave_dueno.huella_de(llave))
    dev = [os.environ["ECO_ORIGEN_DEV"]] if os.environ.get("ECO_ORIGEN_DEV") else []
    interfaz = sys.argv[sys.argv.index("--interfaz") + 1] if "--interfaz" in sys.argv else None
    puerto = int(sys.argv[sys.argv.index("--puerto") + 1]) if "--puerto" in sys.argv else 0
    srv = servidor.Servidor(raiz, puerto, prueba=True, origenes_extra=dev, interfaz=interfaz)
    info = json.dumps({"puerto": srv.puerto, "raiz": raiz})
    if os.environ.get("ECO_PRUEBA_INFO"):   # antes de atender: quien espera el puerto ya encuentra la raíz
        with open(os.environ["ECO_PRUEBA_INFO"], "w") as f:
            f.write(info)
    srv.arrancar(en_hilo=True)
    sesion.abrir(cfg, cfg.coordinador)
    print(info, flush=True)

    def salir(*_):
        srv.parar()
        sesiones.apagar(cfg)
        shutil.rmtree(tmp, ignore_errors=True)
        sys.exit(0)
    signal.signal(signal.SIGINT, salir)
    signal.signal(signal.SIGTERM, salir)
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main())
