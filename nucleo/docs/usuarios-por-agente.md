# Un usuario del sistema por agente (NexOS, pedido 10)

Sirve para Linux y para la Mac. **El modo de un solo usuario no cambia y sigue siendo el de por defecto.**

## Para qué

En el modo de un solo usuario, todos los agentes corren con el mismo usuario del sistema que el núcleo. Un agente que ejecuta
código puede:
- borrarse o cambiarse `ECO_AGENTE`;
- escribir como el dueño;
- escribir en `registro/`;
- teclear en la sesión de otro agente.

Una firma no lo arregla, porque el agente puede leer el secreto. En el modo por agente, la identidad la da el kernel.

## Los dos modos

| | Un solo usuario (el de siempre) | Un usuario por agente |
|---|---|---|
| Quién es el agente | `ECO_AGENTE`, que nadie verifica | El kernel: `SO_PEERCRED` en Linux, `getpeereid` en la Mac |
| Registro | Cada línea escrita con `ECO_AGENTE` lleva `[identidad no verificada]` al final | Sin marca |
| `eco probar` (comprobación 21) | Avisa en una línea si hay agentes que ejecutan código | Revisa el socket, los usuarios y los permisos de la raíz |
| Escrituras | Las hace cada proceso | Las hace el núcleo, detrás de su socket |

## Configuración

```json
"usuarios": {"modo": "por_agente", "nucleo": "nexos-eco", "dueno": "ana", "grupo_cerebro": "nexos-cerebro"},
"reserva_usuarios": "nexos-ag-01..12",
"agentes_nuevos_sin_codigo": false
```

- **`usuario` (en cada ficha):** lo pone el núcleo.
  - Crear, duplicar, recuperar, importar y el asistente toman el primer usuario libre de la reserva. El usuario que traía la ficha no se usa, porque puede ser de otro agente.
  - Quitar un agente libera su usuario.
  - Si la reserva se agota, el error lo dice.
  - Al activar el modo, `eco permisos aplicar` les da un usuario a los agentes que no tienen.
- **`codigo` (en cada ficha):** si falta, vale `true`: el agente ejecuta código como siempre (1.2.2b).
  - Con `false`, el agente no tiene herramienta de comandos: solo le pasan órdenes `eco ...` sueltas.
  - Prenderlo es una ampliación con aviso, como en el pedido 7.
  - `agentes_nuevos_sin_codigo` (apagada por defecto) hace que los agentes nuevos nazcan con `codigo: false`. El `codigo` que se pide al crear no cuenta, igual que el nivel (E4).

## Cómo funciona

1. **El núcleo** (`eco nucleo --socket <raíz>/nucleo.sock` o `--launchd`) corre con el usuario del núcleo, dueño de la raíz. Lo arranca systemd o launchd con la primera conexión y se apaga solo después de 10 minutos sin uso. En reposo no queda ningún proceso de eco.
2. **El cliente:** cualquier `eco ...` de otro usuario va al socket. Lo decide `eco.py` antes de cargar el resto del kit, si existe `<raíz>/nucleo.sock` o `ECO_SOCKET`. Esto no es la barrera de seguridad: un agente que se lo saltee se queda sin poder escribir.
3. **Quién llama:** el núcleo le pregunta al kernel el uid del otro lado y lo busca en el campo `usuario` de las fichas.
   - El uid del dueño, root y el propio núcleo son **el lanzador**.
   - Un uid desconocido se rechaza y queda anotado en `registro/nucleo.log`.
   - **El agente del dueño (Nexo en NexOS, que corre con el usuario del dueño):** un solo agente puede tener como `usuario` al del dueño. Desde ese uid, con `ECO_AGENTE` igual a ese agente (el cliente lo manda en la cabecera, como `como`), la orden corre como ese agente, porque tiene menos permisos que el lanzador. Sin `ECO_AGENTE`, o con otro valor, es el lanzador. Así `eco mcp` de Nexo funciona directo, sin un socket aparte. El núcleo tiene que estar en el grupo primario del dueño para escribir en la carpeta y en la memoria de ese agente.
4. **Qué puede pedir un agente:**
   - las órdenes de su rol (las de `politica.ECO_*`, con el catálogo de herramientas de su ficha);
   - las de los hooks (`buscar`, `cupo linea`, `handoff inyectar`, `permiso evaluar`);
   - `mcp`.

   Lo demás se rechaza y se anota: `origen`, `turno`, `decir --cola`, `permisos`, `credencial` y otras.
5. **Cómo corre la orden:** en un proceso aparte, como el núcleo, con `ECO_AGENTE` igual al agente verificado (sin `ECO_AGENTE` si es el lanzador) y `ECO_IDENTIDAD=verificada`.
   - Del entorno del que llama solo pasan `LANG`, `LC_*`, `TZ`, `TERM`, `COLUMNS`, `NO_COLOR`, `ECO_MOTOR_HOOK`, `ECO_CUENTA` y `ECO_LINEA_MUDA`.
   - La entrada, la salida, los errores y el código de salida viajan en tramas, así que también sirve para el MCP.
6. **`eco mcp`:** queda como cliente fino. Corre con el usuario del agente y le pasa todo al núcleo.
7. **Las colas:** salen de `registro/` a `<raíz>/cola/<agente>/` (archivos 640). En este modo siempre se entrega por la cola: el núcleo no teclea en sesiones de otros usuarios.
8. **El hook de mensaje** (`desde_prompt`) corre como el agente, así que en este modo solo puede **borrar** la marca del dueño. La marca la pone el lanzador (`eco origen marcar` o `eco turno empezar --dueno`), o en la Mac un puente que corra con el usuario del dueño y verifique el `telegram_id`.

**`registro/ocupado`** (el índice en tandas espera mientras hay un pedido en curso): `eco turno empezar` lo marca y `eco turno terminar` lo borra cuando no queda ningún turno abierto. Para lo que el lanzador atiende fuera de un turno (por ejemplo, su propio motor): `eco turno ocupado` y `eco turno libre`. Las dos son órdenes del lanzador y van por el socket.

## Permisos de la raíz

`eco permisos aplicar --modo usuarios` se corre con root al activar el modo y después de crear un agente; el lanzador lo hace cuando recibe el evento `agente.creado`. `--simular` muestra los cambios sin hacerlos, y `eco permisos revisar` los comprueba.

| Qué | Dueño | Grupo | Modo (carpetas / archivos) |
|---|---|---|---|
| La raíz | El núcleo | `grupo_cerebro` | 0710: solo entran los del grupo |
| `registro/` | El núcleo | El del núcleo | 0750 / 0640: los agentes, nada; el dueño no escribe |
| `cola/<agente>/` | El núcleo | El del agente | 2750 / 0640: solo ese agente lee |
| `cerebro/` | El núcleo | `grupo_cerebro` | 2750 / 0640: todos leen; escribe el núcleo (`anotar`) |
| `kit/` | El núcleo | `grupo_cerebro` | Lectura y ejecución para el grupo |
| `agentes/<n>/` | El agente | El del agente | 2770 / 0660: suyo; el núcleo escribe lo que genera |
| La memoria de un agente | El agente | El del agente | 2775 / 0664: los demás leen |
| Todo lo demás (`credenciales/`, `servicio/`, `respaldo-git/`...) | El núcleo | El del núcleo | Sin acceso para otros |

**Lo que declara el sistema.** El comando no crea usuarios ni grupos; los comprueba y nombra lo que falta. En NexOS se declaran en Nix:
- el usuario del núcleo y el del dueño;
- los usuarios de la reserva, cada uno con su grupo primario propio;
- `grupo_cerebro`, con el dueño, el núcleo y todos los agentes;
- el núcleo, dentro del grupo de cada agente.

Ejemplo para NixOS:

```nix
users.groups.nexos-cerebro = {};
users.users.nexos-eco = { isSystemUser = true; group = "nexos-eco"; extraGroups = [ "nexos-cerebro" ] ++ map (i: "nexos-ag-${i}") ids; };
users.groups.nexos-eco = {};
# por cada i en ids ("01".."12"):
users.users."nexos-ag-${i}" = { isSystemUser = true; group = "nexos-ag-${i}"; extraGroups = [ "nexos-cerebro" ]; };
users.groups."nexos-ag-${i}" = {};
users.users.ana.extraGroups = [ "nexos-cerebro" ];
```

## Unidades

`eco nucleo --unidades systemd|launchd` escribe las unidades para esta raíz:
- **systemd:**
  - `eco-nucleo-<slug>.socket`: `SocketUser` es el núcleo, `SocketGroup` es `grupo_cerebro` y `SocketMode` es 0660;
  - el `.service` del núcleo, con `User=<núcleo>`, `UMask=0027` y `ProtectHome=read-only`;
  - el latido (`.service` y `.timer`), también con el usuario del núcleo.
- **launchd:** dos LaunchDaemons con `UserName`: el del núcleo, con `Sockets` e `inetdCompatibility` (`Wait`: el socket llega escuchando por la entrada estándar), y el del latido. Van en `/Library/LaunchDaemons`, con root.

El mantenimiento (respaldo en git, la tarea diaria, la semanal, el informe y el índice) corre dentro del latido, como el núcleo y con `HOME=<raíz>/servicio/casa-nucleo`, sin depender de la casa del dueño. Si un latido viejo del dueño todavía corre, su orden pasa por el socket como lanzador y también se ejecuta como el núcleo.

## Lo que le toca al lanzador (no es del núcleo)

- Correr el motor de cada agente con su usuario (`nexos-agente@` en NexOS, con `User=` y `UMask=0022`), con `ECO_RAIZ` y la carpeta del agente como directorio de trabajo.
- Cada motor necesita su carpeta de configuración y de sesión propia de ese usuario. En la raíz, la de Claude es compartida (`.claude-*`). Cómo se le entrega la sesión de Codex o de Antigravity a otro usuario quedó sin verificar (sección 8 de la especificación).
- Entregar las colas (`eco decir --cola` y `--entregado`) y marcar el pedido del dueño.
- Correr `eco permisos aplicar --modo usuarios` con privilegio después de `agente.creado`.
- **En la Mac**, ese lanzador es un ayudante de la app con root (un daemon de launchd). Es una pieza aparte, para más adelante, y la decide el dueño de la instalación.

## Pruebas

- **Con un solo usuario** (en cualquier máquina): `pruebas/unitarias/test_usuarios_por_agente.py`. El uid de la prueba se anota como un agente, como el dueño o como nadie, y se comprueba que el núcleo decide por el uid.
- **De ataque, con usuarios de verdad** (criterios 43 a 53): `sudo pruebas/ataque/correr.sh`. Se cierran en Linux, en la laptop con NexOS. Ver `pruebas/ataque/LEEME.md`.
- **Sin probar en la Mac:** la batería de ataque, `getpeereid` con otro usuario, el socket que abre launchd (`--launchd`, en modo inetd), los LaunchDaemons de `--unidades launchd` y `eco permisos aplicar` con root. Quedan pendientes para una Mac aparte, antes de entregar a un cliente.
