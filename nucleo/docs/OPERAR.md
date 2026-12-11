# Cómo se opera el ecosistema (guía del dueño)

`ECO` es `<raíz>/kit/eco`. Las órdenes de esta guía se corren en la Terminal de la Mac donde está instalado.

## Lo de todos los días
- **Hablar con los agentes:** por Telegram, cada uno en su bot. Los pedidos generales, al coordinador.
- **Avisos:** te llegan por el bot de avisos. Uno por problema; si sigue sin resolverse, se repite a la hora, a las 6 horas y después una vez por día. Cuando se arregla, llega "Resuelto".
- **Resumen diario:** una medición de cuánto usó cada agente, y la prueba diaria solo si encontró fallas.

## Cuando un agente pide permiso
Si un agente necesita hacer algo fuera de lo permitido, queda bloqueado y pide permiso. Lo decide tu coordinador, salvo lo más delicado (correr programas, usar la red, pedidos del propio coordinador), que te llega a ti por el bot de avisos. Respondes ahí mismo:
- `aprobar P-12` vale para esa acción exacta, una sola vez.
- `rechazar P-12`.
Ese bot solo entiende esas dos órdenes y solo las tuyas.

## Versiones nuevas
El ecosistema se actualiza solo de noche: verifica la firma de la versión, la prueba y, si algo falla, vuelve a la anterior y te avisa. Solo te pregunta cuando la versión es mayor o amplía permisos: `aprobar V-1.2.0` o `rechazar V-1.2.0`. Mientras decides, todo sigue funcionando.

## Ver cómo está todo
| Para | Orden |
|---|---|
| Ver las sesiones | `ECO sesion estado` |
| Correr las comprobaciones | `ECO probar` |
| Ver pedidos de permiso abiertos | `ECO permiso listar` |
| Ver las tareas programadas | `ECO tarea listar` |
| Revisar el orden del cerebro (1.2.0) | `ECO cerebro revisar` |
| Ver qué falta ingerir de las fuentes (1.2.0) | `ECO cerebro pendientes --tope 20` |
| Mirar a un agente trabajar | `tmux -L eco-<empresa> attach -t eco-<agente>` (para salir sin cerrarlo: Ctrl-b y después d) |

## Cambios
- **Agregar o quitar una persona o un agente, o cambiar un permiso:** se edita `<raíz>/config.json` y después `ECO instalar plan --raiz <raíz>`, se aprueba (`ECO instalar aprobar --raiz <raíz>`) y se aplica (`ECO instalar aplicar --raiz <raíz>`). El plan muestra solo lo que cambia.
- **Cargar o cambiar una credencial:** `ECO credencial poner <agente> modelo` o `... bot`. No se muestra en pantalla. Nunca se la pases a un agente por el chat.
- **Lo propio de la empresa que un agente tiene que saber:** se escribe al final del `CLAUDE.md` de su carpeta (`<raíz>/agentes/<agente>/`). Una actualización no lo toca.

## Lo que conviene saber
- **La Mac tiene que estar encendida y con la sesión iniciada.** Si se apaga o duerme, los agentes se detienen; al volver, se reabren solos y te llega un aviso con el tiempo que estuvieron sin latido.
- **Un agente atiende a las personas de un área y comparte con ellas un mismo contexto.** No es el lugar para algo confidencial entre dos personas: para eso, un agente aparte.
- **Los agentes comparten el cupo de tu cuenta de Claude.** Si se agota, dejan de responder hasta que se renueve, y te llega el aviso.
- **Si otras personas además de ti les escriben a los agentes con tu suscripción,** las condiciones de consumo de Anthropic no lo prevén y pueden limitar la cuenta sin aviso. La alternativa es una clave de API por agente (`"llave_tipo": "api"` en la configuración).
- **El respaldo es local:** protege de errores y borrados, no de perder el disco. Para reponer un archivo: `ECO memoria reponer <ruta>`.
- **Cada permiso que amplías a un agente debilita la separación entre agentes.** En especial permitir programas como `python3`: con uno se puede leer cualquier archivo del usuario.
- **Borrar a una persona:** quítala de `config.json` (plan, aprobar, aplicar) y pídele a su agente que borre su archivo de trato. El historial del respaldo conserva versiones anteriores.

## Deshacer
- El último paso de una instalación o de un cambio: `ECO instalar deshacer --raiz <raíz>`.
- Todo: `ECO desinstalar --raiz <raíz>`. La carpeta no se borra: pasa a `<raíz>.retirado-<fecha>`, con las memorias adentro.
- Qué se hizo y cómo se revierte cada cosa: `<raíz>/VOLVER-ATRAS.md`.
