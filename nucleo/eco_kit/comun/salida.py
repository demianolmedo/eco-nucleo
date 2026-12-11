"""Salida y errores comunes."""
import json, sys, time


class Negado(Exception):
    """Una regla de seguridad impide la acción (salida 3)."""


class ErrorUso(Exception):
    """Error de uso o de configuración (salida 2)."""


def quiere_json(argv):
    if "--json" in argv:
        argv.remove("--json")
        return True
    return False


def emitir(datos, texto, como_json=False):
    print(json.dumps(datos, ensure_ascii=False, indent=1) if como_json else texto)


def anotar(ruta, linea):
    """Agrega una línea con fecha a un log; rota a los 5 MB (5 archivos).
    Pedido 10, punto 9: en el modo de un solo usuario, una línea escrita por un proceso que habla en nombre de un agente solo
    porque lo dice ECO_AGENTE lleva al final "[identidad no verificada]" (comun/identidad.py). Detrás del socket del núcleo
    (ECO_IDENTIDAD=verificada y la raíz con nucleo.sock) no la lleva: la identidad la dio el kernel. Sin socket, un
    ECO_IDENTIDAD puesto a mano no alcanza para quitarla."""
    import os
    verificada = os.environ.get("ECO_IDENTIDAD") == "verificada" and \
        os.path.exists(os.environ.get("ECO_SOCKET") or os.path.join(os.environ.get("ECO_RAIZ") or "/nonexistent", "nucleo.sock"))  # sin socket no hay nada verificado
    if os.environ.get("ECO_AGENTE") and not verificada:
        linea = linea.rstrip("\n") + " [identidad no verificada]"
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    try:
        if os.path.getsize(ruta) > 5 * 1024 * 1024:
            for i in range(4, 0, -1):
                if os.path.exists(f"{ruta}.{i}"):
                    os.replace(f"{ruta}.{i}", f"{ruta}.{i + 1}")
            os.replace(ruta, ruta + ".1")
    except OSError:
        pass
    with open(ruta, "a") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + linea.rstrip("\n") + "\n")


def tabla(filas, cabecera):
    anchos = [max(len(str(x)) for x in col) for col in zip(cabecera, *filas)] if filas else [len(c) for c in cabecera]
    fmt = "  ".join("{:<%d}" % a for a in anchos)
    return "\n".join([fmt.format(*cabecera), fmt.format(*["-" * a for a in anchos])] + [fmt.format(*[str(x) for x in f]) for f in filas])
