# Protocolo del anfitrión de sesiones (`eco-anfitrion`, fase 4)

Reemplaza al servidor de tmux que usaba el kit. El núcleo habla con él desde `nucleo/eco_kit/comun/sesiones_anfitrion.py`, detrás de la misma interfaz de la fase 3 (`comun/sesiones.py`).

## Conducto
- **Mac:** socket Unix `/tmp/agentesnexo-<uid>/<16 hex>.sock`. Los 16 hex son el sha256 de la ruta real de la raíz. Va en `/tmp` porque la ruta de un socket tiene un tope de 104 bytes.
  - La carpeta tiene que ser del usuario y estar en 700: si no, el anfitrión no arranca.
  - El socket queda en 600.
  - Cada conexión se comprueba con `getpeereid`: si el uid no es el del usuario, se cierra sin responder.
- **Windows:** tubería con nombre `\\.\pipe\agentesnexo-<usuario>-<16 hex>`.
  - El descriptor de seguridad da acceso solo al SID del usuario.
  - Lleva `PIPE_REJECT_REMOTE_CLIENTS`.
- **Red:** el anfitrión no abre ningún puerto (E1).

## Forma
- Una línea JSON por pedido y una por respuesta, en UTF-8. Una línea de más de 1 MB se rechaza.
- Una conexión puede mandar varios pedidos seguidos. Hay hasta 32 conexiones a la vez.
- Todo pedido lleva `"pedido": <orden>`. Un campo que no es de la orden hace fallar el pedido.
- Toda respuesta lleva `"ok": true|false` y, si falla, `"error"`. El error nunca repite lo recibido.

| Pedido | Campos | Respuesta |
|---|---|---|
| `nueva` | `nombre` (a-z, 0-9, `-`, `_`; hasta 64), `orden` (lista de argumentos, 1 a 64), `entorno` ({VARIABLE: valor}), `cwd`, `ancho` (200), `alto` (50) | `{ok, pid}` |
| `existe` | `nombre` | `{ok, existe}` |
| `matar` | `nombre` | `{ok, existe}`; `existe` dice si había una sesión que matar |
| `capturar` | `nombre`, `colores` (bool) | `{ok, texto}`: la pantalla, una línea por fila. Con colores, cada cambio de atributos va como `ESC[0m` más el SGR nuevo, igual que `capture-pane -e` |
| `pegar` | `nombre`, `texto` | `{ok}`: pega de una vez, con corchetes si el programa los pidió (modo 2004), y sin Enter |
| `teclas` | `nombre`, `teclas`: `enter`, `esc`, `ctrl-c`, `ctrl-d`, `tab`, `arriba` o `abajo` | `{ok}` |
| `lista` | — | `{ok, sesiones: [nombres]}` |
| `pid` | `nombre` | `{ok, pid}`: el pid del proceso de la sesión (el núcleo busca debajo el proceso del motor). Es una orden nueva respecto de PLAN 2.9; equivale a `#{pane_pid}` de tmux |
| `salud` | — | `{ok, version, protocolo, sesiones, pid}` |
| `apagar` | — | `{ok}`. Cierra todas las sesiones y termina |

## Reglas
- **Registro.** El anfitrión **nunca** registra el `entorno` de una sesión ni lo que se le pega o teclea. Su registro (stderr, que el núcleo deja en `<raíz>/registro/anfitrion.log`) solo dice qué sesión se abrió (con pid), cuál terminó o se cerró, y los errores. Por el entorno y el teclado pasan llaves.
- **Entorno.** `nueva` arranca el proceso con el entorno que se le pasa y nada más (`env_clear`). El cliente nunca le pasa `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` ni `CODEX_API_KEY`; la llave del modelo la lee el propio proceso del motor (`eco sesion dentro`).
- **Carpeta de trabajo.** `cwd` siempre fijo. Si no viene, se usa la carpeta del anfitrión: S1 mostró que `portable-pty` arranca en HOME si no se le da.
- **Si el anfitrión muere, mueren sus sesiones**: se cierran las seudoterminales. El latido del núcleo lo vuelve a levantar (el cliente lo arranca si no responde) y reabre a los agentes que deben estar despiertos.
- **Topes (E14):** 64 sesiones, 32 conexiones y líneas de 1 MB.

## Ejemplo
```
{"pedido":"nueva","nombre":"eco-ventas","orden":["/Users/<usuario>/raiz/kit/eco","sesion","dentro","ventas"],"entorno":{"PATH":"/usr/bin:/bin","HOME":"/Users/<usuario>"},"cwd":"/Users/<usuario>/raiz"}
{"ok":true,"pid":4242}
{"pedido":"capturar","nombre":"eco-ventas"}
{"ok":true,"texto":"...\n"}
```

## Cierre por su cuenta
- **Sin sesiones:** si pasan 10 minutos sin ninguna sesión, el anfitrión borra su conducto y termina. El núcleo lo vuelve a levantar con la próxima `nueva`; `existe`, `lista` y las demás órdenes no lo levantan.
- **Sin conducto:** si le borran el conducto (por ejemplo, porque se retiró la raíz), cierra sus sesiones y termina. Lo revisa cada 15 segundos.
