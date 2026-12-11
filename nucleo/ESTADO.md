# Estado del kit (versión 1.2.0, 17-nov-2026; la 1.0.0 es del 15-nov)

Destino: Mac, sesiones vivas en tmux, de 1 a 6 agentes. Diseño: borrador 3, revisado con el método EGM.

## Qué está probado y cómo

| Pieza | Estado | Con qué se probó |
|---|---|---|
| Configuración y validación (los 8 casos inválidos) | Probada | Pruebas unitarias |
| Política de permisos por rol y lint de perfiles | Probada | Pruebas unitarias |
| Memoria: git local, guardia, reposición, handoff, estado vigente, fichas, buscador | Probada | Pruebas unitarias |
| Avisos: repetición, "resuelto", respaldo en archivo, lectura de `aprobar` y `rechazar` | Probada | Pruebas unitarias y doble de Telegram |
| Sesiones, llaves, mensajes entre agentes, cola, tope por hora, tareas fijas | Probada | `claude-falso` en un servidor de tmux de prueba |
| Circuito de permisos: una vez, siempre, rechazo, reservado al dueño, escala, vencimiento | Probada | `claude-falso`; el hook, además, contra Claude Code real (etapa 0) |
| Latido, vigías, limpieza nocturna, medición, prueba diaria | Probada | Instalación de punta a punta con una tarea de arranque de prueba |
| Instalador: plan, aprobación en terminal, aplicar, deshacer, cambio de configuración, desinstalar | Probada | Instalación de punta a punta: 39 pasos, 0 fallas |
| Actualización automática: firma, canario, vuelta atrás | Probada | Tres paquetes de prueba: firma alterada (descartado), uno que rompe (revertido) y uno bueno (aplicado) |
| `INSTALAR.md` seguido por un agente sin contexto | Probada | Un agente nuevo instaló desde el paquete distribuido; sus dudas se incorporaron al documento |
| Empaquetador con escaneo | Probada | Rechaza una credencial sembrada y una palabra vetada |

Cómo repetirlo: `python3 -m unittest discover -s pruebas/unitarias` (50 pruebas) y `python3 pruebas/instalacion/prueba_punta_a_punta.py` (unos 8 minutos). Ninguna gasta tokens.

## Lo nuevo de 1.2.0 (ver CAMBIOS.md)
Probado con `pruebas/unitarias/test_v120.py` (24 pruebas, con un Ollama falso) y las 80 anteriores sin cambios. La prueba
con sesiones reales y el Ollama real se hace en la primera instalación que la use (`eco probar --instalacion`). Falta medir
con datos reales el tiempo del hook de punteros con miles de trozos (el cálculo de similitud es Python puro).

## Lo nuevo de 1.1.0 (ver CAMBIOS.md)
Probado con `pruebas/unitarias/test_v110.py` (19 pruebas) y con la de punta a punta sin cambios (compatibilidad).
Falta probar con Claude Code real: que tome las skills de `<carpeta>/.claude/skills` y el `.mcp.json` con
`enableAllProjectMcpServers`, y el arranque en modo sistema (LaunchDaemon con UserName) en la primera instalación real.

## Qué se comprobó contra Claude Code real
Ver `ETAPA-0.md`: modo `dontAsk`, carpeta de configuración común con la llave por entorno, mensajes nativos entre sesiones, señales de libre y ocupado, hook `SessionStart` después de `/clear` y hook `PreToolUse`.

## Qué falta probar antes de entregar a un cliente

| Qué | Por qué falta | Cómo se cierra |
|---|---|---|
| Dos bots de Telegram en la misma carpeta de configuración (`TELEGRAM_STATE_DIR`), el paso que instala el plugin y el vigía de canal con bots reales | Faltan dos bots de prueba | Etapa 8b del diseño |
| Una instalación completa con sesiones reales de Claude Code (comprobaciones 6, 12, 13 y 14b con modelo) y la medición real de tokens y de memoria | Se hizo solo la etapa 0, con dos sesiones sueltas | Etapa 8a: la misma prueba de punta a punta, sin `claude-falso`, con la llave de prueba |
| Cómo se ve en pantalla "sin cupo" y un cuadro de permiso | No se pudieron provocar | Capturarlos cuando ocurran y ajustar los patrones de `claude_estado.py` (hoy son tentativos) |
| Arranque con clave de API (`llave_tipo: api`) | No hay clave de prueba | Opcional |
| Dos llaves distintas de una misma cuenta a la vez | Hay una sola llave de prueba | Con la cuenta del primer cliente |
| El sandbox de Claude Code para negar lecturas a lo que lanza Bash | No se probó | Si funciona, se activa en los tres perfiles |
| Banco de 20 preguntas para medir el buscador | No se armó | Con el cerebro organizado del primer piloto (1.2.0) |

## Pendientes que no son de código
- **Clave de firma de AgentesNexo:** `claves-publicas/firmantes` está vacío. Sin ella, las instalaciones no aplican actualizaciones automáticas (la comprobación 20 lo dice). Hay que generar la clave, decidir quién guarda la privada y publicar el canal de versiones.
- **`LICENCIA.md`** es un borrador.
- **Condiciones de Anthropic:** el kit usa por defecto la suscripción del dueño (decisión de AgentesNexo del 15-nov-2026). Cuando otras personas además del dueño les escriben a los agentes, el plan muestra un aviso informativo.
- **Autorización escrita** del dueño de cada empresa antes de instalar.

## Diferencias con el documento de diseño (borrador 3)
1. **Cola mínima en `eco decir`:** si el destinatario está ocupado, el mensaje queda en cola y lo entrega el latido. Un agente no puede esperar media hora dentro de una orden.
2. **El perfil de cada agente vive en `<raíz>/perfiles/`,** no en su carpeta, para que no pueda editarlo.
3. **El hook de permisos es la autoridad:** decide cada acción (permitir, prohibir o pedir). La etapa 0 mostró que el modo `dontAsk` deja pasar por su cuenta algunas órdenes de solo lectura.
4. **Servidor de tmux propio** (`tmux -L eco-<empresa>`), separado de cualquier otra sesión del usuario.
5. **El auditor puede escribir también en su propia memoria** (necesita su handoff), además de `auditoria/`.
6. **`eco instalar iniciar`** crea la raíz con la configuración y la autorización antes del plan; el diseño no tenía ese paso con nombre.
7. **La limpieza nocturna usa el hook `SessionStart`** para devolver el handoff, en vez de teclear el pedido.
8. **Los trabajos diarios empiezan al día siguiente de instalar,** para que el primer latido sea corto.
9. **La comprobación 15 (solo lectura)** verifica sola las fuentes `sqlite` y `carpeta`; las de `postgres` y `mysql` quedan "sin comprobar", como punto abierto que el dueño revisa.

## Lo que había antes
`anterior-v0.1/` (solo en el árbol de desarrollo): la versión del 14-nov-2026, hecha a mano para un servidor Linux. No se distribuye.
