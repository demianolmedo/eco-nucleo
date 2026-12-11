# Kit Ecosistema de Empresa

Deja en una Mac un grupo de agentes de Claude Code que trabajan juntos para una empresa: cada uno en su sesión viva, con su rol, su llave del modelo, su bot de Telegram (o ninguno), su memoria y un cerebro común, más el mantenimiento que los vigila.

## Qué trae
- De 1 a 8 agentes: un coordinador, agentes por área y, si se quiere, un auditor.
- Mensajes entre agentes con registro; la respuesta vuelve al que preguntó.
- Memoria por agente y cerebro común ordenado (carpetas PARA, tags de dominio, personas y entidades enlazadas), con respaldo en git local, guardia, buscador por palabras y, si hay Ollama local, por significado. El cerebro se alimenta solo (ingesta y síntesis semanal) y se consulta solo (punteros antes de cada mensaje).
- Handoffs, tareas fijas, limpieza nocturna, medición y prueba diaria.
- Un circuito de permisos: lo que un agente no tiene permitido se bloquea, se registra y se le pide al coordinador o al dueño.
- Actualización automática de versiones firmadas, con prueba y vuelta atrás.
- Un instalador que primero muestra el plan, espera la aprobación del dueño y anota cómo deshacer cada cambio.

## Requisitos
macOS, Claude Code 2.1.323 o superior, tmux, git, Python 3.9 o superior (viene con las herramientas de línea de comandos de Apple) y bun (para los bots de Telegram). `./eco instalar medir` lo comprueba.

La cuenta de Claude es del dueño de la empresa: está a su nombre y la paga él. Alcanza una cuenta por empresa, con una llave distinta por agente. AgentesNexo no pone cuentas, no paga el uso y no ve ni guarda credenciales.

## Cómo se instala
1. El dueño abre una terminal en la carpeta del paquete y corre `./eco instalar sesion`. Eso le muestra la orden para abrir la sesión de Claude Code que instala, con permisos limitados al instalador.
2. En esa sesión escribe: `Lee INSTALAR.md e instala el kit`.
3. El dueño hace en su propia terminal las tres cosas que un agente no puede: aprobar el plan, cargar las credenciales y, si un día hace falta, desinstalar.

## Dónde está cada cosa
| Archivo | Para quién |
|---|---|
| `INSTALAR.md` | El agente que instala |
| `docs/OPERAR.md` | El dueño, para el día a día |
| `docs/AUTORIZACION.plantilla.md` | El texto de autorización que guarda el instalador |
| `ESTADO.md` | Qué está probado y qué falta |
| `ETAPA-0.md` | Qué se comprobó contra Claude Code real |
| `config.ejemplo.json`, `config.esquema.json` | La configuración por empresa |
| `CAMBIOS.md` | Qué cambió en cada versión |

## Cómo se prueba el propio kit
```
python3 -m unittest discover -s pruebas/unitarias
python3 pruebas/instalacion/prueba_punta_a_punta.py
```
Las dos corren sin gastar tokens: usan `pruebas/claude-falso` y un doble de Telegram.
