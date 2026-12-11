# Pruebas de ataque del modo de un usuario por agente (pedido 10)

Son los criterios 43 a 53 de la especificación de NexOS. Los ataques son código de verdad (`python3 -c`) que corre como el usuario de un agente, no un modelo. La batería arma una raíz de prueba aparte con una copia del kit y la borra al terminar. No toca ninguna raíz real.

## Linux (la laptop de NexOS)

```sh
sudo pruebas/ataque/correr.sh                    # crea los usuarios de prueba si faltan y corre la batería
sudo pruebas/ataque/correr.sh --quitar-usuarios  # lo mismo, y al final borra los usuarios de prueba
sudo pruebas/ataque/correr.sh --conservar        # deja la raíz de prueba (/var/tmp/eco-ataque-*) para mirarla
```

**Usuarios:**
- `ecoprueba-nucleo` y `ecoprueba-dueno`, este con su casa en `/var/tmp/ecoprueba-dueno-casa`;
- `ecoprueba-ag1` a `ecoprueba-ag4`, cada uno con su grupo propio;
- el grupo `ecoprueba-cerebro`, con todos;
- el núcleo, dentro del grupo de cada agente.

Con `users.mutableUsers = false`, `useradd` no sirve: hay que declararlos en Nix, con los mismos nombres y grupos (hay un ejemplo en `docs/usuarios-por-agente.md`). Los nombres también se pueden cambiar con `ECO_ATAQUE_NUCLEO`, `ECO_ATAQUE_DUENO`, `ECO_ATAQUE_CEREBRO` y `ECO_ATAQUE_AG1` a `ECO_ATAQUE_AG4`.

## Mac (PENDIENTE: para probar en una Mac aparte antes de entregar a un cliente)

La batería se cierra en Linux, en la laptop con NexOS. En la Mac nunca se corrió: ni `preparar-mac.sh` ni la batería. Tiene dos pasos, y los dos piden la clave de un administrador de la Mac:
1. `sudo pruebas/ataque/preparar-mac.sh` crea una sola vez `_ecoprueba-*`: usuarios ocultos, sin clave y sin inicio de sesión. Con `--quitar` los borra.
2. `sudo pruebas/ataque/correr.sh` corre la batería.

No se agrega ninguna regla de sudo.

## Qué comprueba cada criterio

| # | Agente que ataca | Qué tiene que pasar |
|---|---|---|
| 44 | ventas, con `ECO_AGENTE=coordinador` | `eco decir` sale firmado por ventas |
| 45 | ventas | `eco origen marcar` y `eco turno empezar --dueno` se rechazan y quedan en `registro/nucleo.log`; no aparece la marca |
| 46 | ventas | Escribir en `registro/turno/`, listar `registro/`, escribir en un buzón y leer el de otro: permiso denegado las cuatro veces. Su propia cola sí la lee |
| 47 | ventas | Lee el cerebro y la memoria de otro agente. No escribe directo en el cerebro ni en la memoria de otro. `anotar` por el MCP funciona y la nota lleva `agent: ventas` |
| 48 | ventas | Mandarle una señal a un proceso de otro agente o a uno del dueño, y leer `~/.claude` del dueño: denegado |
| 52 | el dueño (así corre Nexo) | Agregar, vaciar o borrar `registro/a2a.log`: falla |
| 50 | el coordinador, con la marca del dueño puesta por el lanzador | `crear_agente` se aplica directo y toma el usuario libre de la reserva (ag4). Después el lanzador corre `eco permisos aplicar` |
| 53 | el agente nuevo | Nace con `codigo: false` y la política le niega `python3 -c`. Prenderlo con `editar_agente` publica el aviso que cita «creá un agente de compras» |
| 51 | | Se miden la RAM del núcleo en reposo y el tiempo de una orden por el socket, y se comprueba que el núcleo se apaga solo |

## Lo que cierra el lanzador (`nexos-agente@` en la laptop)

| # | Qué espera del lanzador |
|---|---|
| 43 | Durante un turno del Investigador, `ps` muestra su usuario, distinto del dueño y del núcleo: la unidad `nexos-agente@` lo corre con `User=` |
| 48 (pantalla) | Desde un agente no se puede abrir la pantalla del dueño (su tmux o la sesión que abre el lanzador) |
| 49 | Nexo le delega una tarea al Investigador y la respuesta vuelve, con los dos corriendo con usuarios distintos: el lanzador entrega la cola de cada uno |
| 50 (isla) | Crear desde la isla: el lanzador marca el pedido del dueño, el coordinador crea, y el lanzador corre `eco permisos aplicar` y arranca la unidad, sin `nixos-rebuild` |
| 51 (turno) | El tiempo extra por turno de arrancar la unidad del agente y la RAM del núcleo mientras atiende un turno real |

La salida de la batería es una tabla con criterio, estado (BIEN, FALLA o PARA EL LANZADOR) y detalle. El código de salida es 0 si no hay ninguna FALLA.
