# Historial de cambios

## Núcleo de la app AgentesNexo (fase 3, desde el 27-nov-2026)
Base: copia del kit 1.2.3b (`biblioteca-compartida/kit-ecosistema-empresa-1.2.3b/`, sin `anterior-*` ni
`.antes-*`). El kit de origen no se modificó. Todo lo de abajo es solo de esta copia.

### NexOS: ajustes de los motores a pedido y cancelar un cambio trabado (10-dic-2026)
- Quitar un motor mira si algún agente piensa con él (no si existe su conexión, que el panel publica siempre).
- Las rutas de login aceptan el id que ve la app (`<origen>-<id>`); antes la app no podía iniciar sesión en una conexión del panel.
- El enlace del login acepta hasta 2048 caracteres de camino.
- M4: `POST /v1/solicitudes/{id}/cancelar` y la solicitud tipo `cancelar` (sin ejecutor: la cumple el panel); en la app, "Cancelar" en el aviso del avance.
- Pruebas: `test_motores_a_pedido.py` (+2 y una rehecha); en la app, `motores-a-pedido.spec.ts` (+1).

### NexOS: motores a pedido y login sin terminal (10-dic-2026)
- **Motores a pedido:** Claude Code y Codex como capacidad tipo "motor", por la puerta única y solo a pedido de la persona; el asistente y Cuentas los bajan con la tarjeta de la isla y el avance.
- **Login sin terminal:** el panel corre el login de su conexión; el núcleo se lo pide por el socket verificado, con una solicitud `sesion` que pasa por la isla. El código pegado solo pasa (no se guarda); la sesión vence a los 10 minutos.
- **La app:** "Motores" (Bajar) e "Iniciar sesión" en Cuentas, con el enlace, el código de un solo uso y el campo para pegar el código; el asistente muestra el enlace del login.
- Pruebas: `test_motores_a_pedido.py` (6) y `panel_falso.py` (las preguntas de sesión); en la app, `motores-a-pedido.spec.ts` (3).

### NexOS: Antigravity solo si el panel lo trae (10-dic-2026)
- En NexOS, sin una conexión de Antigravity en `panel/conexiones.json`, el núcleo no lo ofrece ni genera su configuración, y la app no lo muestra (Cuentas y la tabla de proveedores). La app de escritorio sigue igual. Pruebas: `test_auditoria_final.py` (+2), `cuentas.spec.ts` (+2).

### NexOS: arreglos de la auditoría final (10-dic-2026)
- **A1:** todas las solicitudes publican `datos` (el plan, con su texto) para que el panel escriba la tarjeta desde ahí y compruebe la huella.
- **A2:** los turnos que contestan con la bitácora (`"maquina": true`) van a la fuente "maquina" (no al buscador común); los renglones de contexto no se guardan en el pedido; "Borrar lo anotado" quita también lo contestado con eso.
- **A4:** dar un permiso a un agente (una vez o siempre) y crear, reanudar o reasignar una tarea van por la isla; la bitácora se lee solo con la sesión de la app. Lo que sigue con la llave, justificado en API.md.
- **M3:** el servicio no se apaga con una solicitud esperando o una orden en curso.
- **M1:** el interruptor "Nombres de archivos" (por la isla) y lo que le llega al motor de la nube (`panel/maquina/al-motor.json`), en "Este equipo".
- **Timers de NexOS:** `eco maquina estado` y `eco maquina diario`, para que el estado vigente y el diario corran sin el latido de la Mac.
- Pruebas: `test_auditoria_final.py` (6), `test_maquina.py` (+1), `test_maquina_fase2.py` (+1).

### NexOS: conciencia de la máquina fase 2 y "No ofrecer más" (10-dic-2026)
- **Fase 2 (spec de Fable, criterios 20 a 23):** el diario sin modelo en `cerebro/sistema/maquina/` (tarea diaria del latido; nunca se borra), la fuente "maquina" del buscador (después de las notas, solo coordinador y auditor), el estado vigente automático que solo toca sus líneas "Máquina:" y el renglón `[equipo]` en la pista del coordinador.
- **"No ofrecer más":** la tercera respuesta de la tarjeta de una propuesta de instalar (`"respuesta": "no_ofrecer"` por el socket); el núcleo la recuerda y Nexo o un agente no la vuelven a proponer. `POST /v1/capacidades/{id}/ofrecer` lo deshace; en la app, "No se ofrece" y "Volver a ofrecer" en Para instalar.
- Pruebas: `test_maquina_fase2.py` (4, un criterio cada una) y `test_capacidades_c3.py` (+2); en la app, `capacidades.spec.ts` (+1).

### NexOS: permiso por herramienta y quitar una skill propia (10-dic-2026)
- Lo que solo existía en la ventana Capacidades del panel (ya retirada) pasa a la app, por la puerta única: el permiso de cada herramienta de un conector ("importante", "siempre" o "apagada", acción `permiso`) y "Quitar" en una skill propia (`por_fuera` con `se_quita`). Las dos con el sí de la isla.
- **La app:** las herramientas de un conector con su nivel, dentro de su renglón, y "Ver" en las capacidades generales (abre su renglón con prender, apagar, quitar y las herramientas).
- Pruebas: `test_capacidades_c3.py` (+2); en la app, `capacidades.spec.ts` (+1).

### NexOS: la bitácora del vigía en milisegundos (10-dic-2026)
- "Lo que anotó" no cargaba en la laptop (ValueError: year out of range): el vigía escribe t, w, hasta, primera y ultima en milisegundos epoch y el núcleo los tomaba como segundos. Ahora se pasan a segundos al leer, y un renglón con un tiempo imposible se salta en vez de tumbar la lista. Prueba con una muestra como la escribe el vigía (`test_maquina`, +1).

### NexOS: el bus ya acepta app.ir_a y motor.instalar (10-dic-2026)
- **"Ver" con la app abierta:** `eventos.TIPOS` no tenía `app.ir_a`; `Bus.publicar` tiraba ValueError y el vigía de capacidades se lo tragaba, así que la app no navegaba nunca. La prueba anterior reemplazaba `bus.publicar` y no lo veía.
- **Instalar el motor desde el asistente:** tampoco estaba `motor.instalar`; el primer aviso ("descargando") cortaba la instalación real (las pruebas usan la simulada).
- **Nunca en silencio:** un error del "Ver" deja una línea `IR_A no se pudo: ...` en `registro/servicio.log`, una vez por error.
- Pruebas: `test_eventos_tipos.py` (3): el archivo del panel llega a un suscriptor del bus real, todo `bus.publicar("<tipo>")` del núcleo (y lo que publica el MCP) está en TIPOS, y el error queda en el registro.

### NexOS: lo que Nexo sabe del equipo, "actualizar" y la conversación puntual (10-dic-2026)
- **Conciencia de la máquina, fase 1** (app-maqueta; spec del dueño): `comun/maquina.py` lee la bitácora y los pendientes del vigía; `GET /v1/maquina` y `GET|PUT /v1/maquina/ajustes`, `POST /v1/maquina/borrar`. Apagar la vista o borrar lo anotado solo con el sí de la isla (tipos `vigia` y `vigia_borrar`). Las novedades de los otros agentes van a `compartido/equipo-novedades.json`.
- **"Actualizar"** en `POST /v1/capacidades/solicitudes`: cerraba el hueco de la puerta única (la isla actualizaba un conector con una tarjeta propia). La huella cubre la versión nueva.
- **Una conversación puntual:** `/conversaciones/<agente>-<n>` en `panel/app-ir-a.json`, en el pase del modo web y en la app (`#/conversaciones/<id>`).
- **La app:** la pestaña "Este equipo" en la ficha del coordinador (con la isla).
- Pruebas: `test_maquina.py` (6), `test_capacidades_c3.py` (+1), `test_historial.IrA` (ampliada); en la app, `maquina.spec.ts` (9 por navegador) y `conversaciones.spec.ts` (+1).

### NexOS: relevo sin lo directo, canal "agente" y el "Ver" de la isla (10-dic-2026)
- **Relevo:** los turnos con motor "directo" (sin motor: "subí el volumen") no cuentan como cambio de motor ni van al bloque de relevo; si contaran, cada orden directa le sumaba un relevo entero al pedido siguiente al motor Local.
- **Canal "agente"** para lo que se piden entre agentes. **`panel/app-ir-a.json`** y el evento `app.ir_a`: el "Ver" de la isla con la app abierta lleva a esa sección.
- Pruebas: `test_relevo.Directo` y `test_historial.IrA`.

### NexOS: Conversaciones, el historial completo (10-dic-2026)
- **Todo pedido queda anotado** (app-maqueta; decisión del dueño: la isla muestra las últimas 5 y "Ver todo" abre la app). `eco relevo turno` suma canal, estado, id, error e inicio (opcionales); un pedido sin respuesta no entra al relevo ni al buscador. `comun/historial.py` junta una fila por pedido con su historia; `GET /v1/conversaciones` y `GET /v1/conversaciones/{id}`.
- **La app:** la sección Conversaciones (regla de listados, filtros por canal, estado, agente y fecha, la conversación abierta con su historia) y el atajo `#/nexo/<pestaña>` a la ficha del coordinador.
- Pruebas: `test_historial.py` (2) y `test_relevo.py` (+1); en la app, `conversaciones.spec.ts` (8 por navegador y el atajo).

### NexOS: Capacidades C3 completa, instalar y quitar desde Agentes (10-dic-2026)
- **Una sola puerta** (app-maqueta, spec 4d y lo acordado con el panel): `POST /v1/capacidades/solicitudes` (instalar, quitar, prender, apagar; un programa entero o una parte), `datos` para que el panel recalcule la huella, la orden (`compartido/capacidades-ordenes.json`) con el sí verificado y el avance (`panel/capacidades-ejecucion.json`) hasta lista, fallo o no_empezo. El registro anota la puerta y quién lo pidió; un conector pedido por un agente nace para Nexo y para él (I4).
- **La app:** la tarjeta de instalar en Agentes (qué es, a qué accede, el peso solo si está medido y "Lo van a usar", que se puede cambiar), Quitar, Quitar el programa, Prender y Apagar, y el avance en el aviso de la isla (en cola, bajando con el porcentaje real, armando, aplicando). "Todos, también los nuevos" explícito: darla uno por uno a todos no la pasa sola a todos.
- Pruebas: `test_capacidades_c3.py` (5) y `test_verificacion.py` (+1); en la app, `capacidades.spec.ts` (+2) y `capacidades-asignar.spec.ts` (rehecha la de "Dar a…").

### NexOS: verificación por retorno con la isla, fase C3 (10-dic-2026)
- **La llave sola no aprueba** (app-maqueta, decisión de seguridad de Fable). `comun/verificacion.py`: solicitudes con huella, pregunta por el socket del panel, comprobación del MainPID de nexos-panel.service con systemd, el sí de una vez y de menos de 2 minutos. Pasan por ahí aprobar un plan, deshacer, dar y quitar capacidades y aceptar una skill de afuera.
- **Proponer no cambia nada:** antes, proponer ya escribía config.json (un cambio valía sin aprobarse). Ahora lo propuesto queda en config.propuesta.json y se aplica, idéntico, con el sí; descartar no deja nada cambiado. Las asignaciones pasan a registro/capacidades-para.json.
- **La app:** "Confírmalo en la isla" con Cancelar mientras se espera; en Capacidades los cambios se juntan ("Aplicar 3 cambios") en una sola solicitud.
- Pruebas: `test_verificacion.py` (12: los criterios 1 a 5 de Fable, los tres de la principal, Deshacer, el primer plan del asistente, los cambios juntos y el MCP), `panel_falso.py`; en la app, `capacidades-asignar.spec.ts` (+1 y rehechas).

### NexOS: Capacidades, fase I1 (10-dic-2026)
- **El registro sigue al sistema** (app-maqueta, spec 4d). `instalada_por`, `aprobo`, `desde` y `huella` en `panel/capacidades.json`; `compartido/capacidades-registro.json` con `conciliar`; una skill de afuera no la usa nadie hasta que el dueño la acepta (y otra vez si cambia); `POST /v1/capacidades/{id}/aceptar` y `POST /v1/capacidades/refrescar`.
- **La app:** "Agregada por fuera", "Pide tu OK" o "Cambió: pide tu OK" con "Aceptar" (con la pregunta); la ficha no deja dar una skill sin aceptar; al abrir Capacidades le pide al panel que vuelva a mirar.
- Pruebas: `test_capacidades_i1.py` (7); en la app, `capacidades-asignar.spec.ts` (+2).

### NexOS: Capacidades por programa y el modelo local "preparando" (10-dic-2026)
- **Por programa** (app-maqueta). `comun/capacidades.py`: campos opcionales `programa`, `control_pantalla`, `rol: "control_apps"` y el nivel `sistema` en la versión 1; lo opcional mal formado se deja afuera sin descartar la entrada; agrupado por programa (o por id y nombre); `formas` con solo lo comprobado; `GET /v1/capacidades/programas`; `POST /v1/capacidades/{id}/instalar`, que deja `compartido/capacidades-pedidos.json` para la tarjeta de la isla (no instala). `v.listar` filtra y cuenta campos lista.
- **La app:** Capacidades en tres grupos (Programas, Generales y Para instalar); cada programa abre un cajón con "Qué pueden hacer los agentes", "Tiene" (estado, "La usan" y "Dar a…") y "Puede tener" (con "Instalar") o "Nada conocido"; filtro "Puede sumar algo".
- **`panel/conexiones.json`:** el estado `preparando` con `avance` (0-100) opcional, para el modelo local que se baja en el primer arranque. Cuenta como sin conexión. Cuentas dice "Preparando el modelo local… 42 %".
- Pruebas: `test_capacidades_programas.py` (12) y `test_ecosistema_isla.py` (+1); en la app, `capacidades-programas.test.ts` (4), `capacidades.spec.ts` (rehecha), `capacidades-asignar.spec.ts` (+1) y `ecosistema-isla.spec.ts` (+1).

### NexOS: Capacidades, fases C2 y C4 (10-dic-2026)
- **A quién se le da cada una** (app-maqueta). `capacidades_para` en la configuración; regla de fábrica (skills y apps para todos, un conector solo para el coordinador, lo fijo para todos); `PUT /v1/capacidades/{id}/agentes` con un plan que aprueba el dueño y la auditoría en `registro/capacidades-cambios.jsonl` y Actividad; `GET /v1/agentes/{n}/capacidades` y `GET /v1/capacidades/{id}/agentes`; `compartido/capacidades-asignadas.json` para el panel (latido y cada cambio). El MCP solo lee.
- **Detalles de la C1 vistos en la laptop:** nombre legible cuando el panel manda el id; "usa comandos" y "nombra direcciones de internet" como avisos aparte; una apagada no la usa nadie.
- **La app:** "Dar a…" en la sección Capacidades (interruptor por agente, quitar con confirmación, "Para todos") y, con isla, la pestaña Capacidades de la ficha (reemplaza a Herramientas: las de la isla con su interruptor y las de fábrica de siempre). Sin isla, la ficha sigue con Herramientas.
- Pruebas: `test_capacidades_asignar.py` (7); en la app, `ecosistema-isla.test.ts` (+3) y `pruebas/capacidades-asignar.spec.ts` (3 por navegador).

### NexOS: Capacidades, fase C1 (10-dic-2026)
- **Solo lectura** (app-maqueta). `comun/capacidades.py` lee y valida `panel/capacidades.json` v1 (entrada por entrada; enlace u o+w, ignorado; otra versión, no se lee; más de 15 minutos sin tocarse, "sin datos") y le suma las herramientas de fábrica. `GET /v1/capacidades` paginado, la herramienta `capacidades` del MCP y `isla` en `GET /v1/estado`.
- **La app:** sección Capacidades (solo con isla), sin acciones, con "Por ahora se administra desde la isla", "Sin datos de la isla" y "la isla es más nueva"; TablaPaginada con filtros por tipo, estado y nivel. La app de escritorio no la muestra.
- Pruebas: `test_capacidades.py` (9); en la app, `ecosistema-isla.test.ts` (+4) y `pruebas/capacidades.spec.ts` (10 por navegador).

### NexOS: la isla y la app como un solo ecosistema, fases 1 y 2 del núcleo (10-dic-2026)
- **Fase 1, estado real a pedido** (app-maqueta). `comun/apedido.estado`: sin turno, un agente es `listo` (antes `dormido`); `pide-permiso` si algo suyo espera el OK del dueño (pedido abierto del núcleo o tarjeta de la isla); `sin-conexion` si el panel informa que la conexión elegida no anda. `GET /v1/equipo` suma `modo` y `resumen` solo a pedido. `ver_equipo` del MCP trae lo mismo. Los eventos `agente.estado` salen del mismo cálculo.
- **Fase 2, conexiones a la vista** (app-maqueta). `comun/conexiones.py` lee y valida `panel/conexiones.json` (lo escribe el panel; formato versión 1 en API.md 12). `GET /v1/cuentas` las suma con `origen` y `solo_lectura`; `GET /v1/conexiones` las pagina; la herramienta `ver_conexiones` del MCP las da sin claves. `permisos_raiz` suma la regla de `panel/`.
- **La app:** Equipo, a pedido, dice "6 agentes: 1 esperando tu OK, 1 trabajando, 4 listos" en lugar de los despiertos; Cuentas muestra "Conexiones de este equipo" en una lista con paginación, buscador, filtros, orden y estados, sin menú de quitar ni de iniciar sesión ni avisos de cupo. Sin modo a pedido ni archivo del panel, nada cambia.
- Pruebas: `test_ecosistema_isla.py` (10), `test_apedido` con "listo", `test_mcp`, `test_mcp_estado_handoff` y `test_plan` con 24 herramientas; en la app, `src/pruebas/ecosistema-isla.test.ts` (6) y `pruebas/ecosistema-isla.spec.ts` (6).

### NexOS: el núcleo como fuente única del ecosistema (9-dic-2026, pedidos de la sección 10e de la spec de NexOS)
- **Pedido 4, `estado` y `handoff` en el MCP "eco"** (app-maqueta). Cuatro operaciones nuevas en `mcp/operaciones.py`; el modo directo pasa de 9 a 13 herramientas y el modo corto (plan) las nombra en `ejecutar`:
  - `estado.leer` (`estado`): los asuntos del estado vigente.
  - `estado.reemplazar` (`estado_reemplazar`): `comun/estado.reemplazar` cambia la línea del asunto (sin tildes ni mayúsculas) o la agrega, con la fecha, y publica el bloque al índice de cada agente. Si el asunto nombra más de una línea, no toca nada. Rechaza textos con forma de credencial. Pasa por la política como escritura en `cerebro/estado_vigente.md`: según el rol y el nivel, se hace o pide permiso.
  - `handoff.leer` (`handoff`): el propio; el coordinador puede leer el de otro agente.
  - `handoff.guardar` (`handoff_guardar`): reescribe el handoff entero solo si pasa el mismo control que `eco handoff revisar` (`handoff.revisar_texto`, nueva): 10 KB, las 6 secciones, `description:` y sin credenciales.
  - Van separadas en leer y cambiar para que un agente de nivel "lee" pueda leer y no cambiar. Pruebas: `test_mcp_estado_handoff.py` (8), y `test_mcp` y `test_plan` con el catálogo nuevo.
- **Pedido 3, el hilo entre motores** (app-maqueta). `comun/relevo.py`:
  - `anotar_turno(cfg, agente, motor, pedido, respuesta, pasos)`: guarda el turno en `registro/turnos/<agente>.jsonl` (600) con su número y el motor que lo atendió, y el texto en `conversaciones/` si están activas.
  - `armar(cfg, agente, motor, visto=None, punteros=None, resumir=None)`: el bloque de relevo de la sección 4.2 (aviso, handoff reciente, últimos 6 turnos textuales con 400 caracteres por parte, estado vigente y hasta 4 punteros). Devuelve None si el hilo está vacío o si no cambió el motor. Al motor que vuelve le da solo los turnos que no vio, y el handoff solo si cambió desde su último turno. El resumen de lo anterior a los 6 turnos lo hace `resumir` (el modelo local), solo si se pasa; si falla, van solo los turnos.
  - Orden `eco relevo armar <agente> <motor> [--visto N]` y `eco relevo turno <agente> <motor>` (JSON por stdin), para el panel. Los agentes no la tienen en su lista de órdenes.
  - Pruebas: `test_relevo.py` (8): hilo vacío, sin cambio de motor, motor nuevo, motor que vuelve, topes, handoff viejo, resumen que falla y la orden.
- Suite: 351 OK (1 salteada).
- **Nota de Opus al integrar en NexOS** (app-maqueta): el relevo traía el handoff de la plantilla ("Agente instalado") como si fuera reciente, unas 80 fichas de ruido en cada cambio de motor. Ahora `relevo.es_de_plantilla` lo salta: cuando es igual a `plantillas/memoria/handoff_latest.md`, o cuando trae su descripción si no se puede leer la plantilla. Prueba: `test_el_handoff_de_plantilla_no_va`. Suite 375 OK.
- **Nota de NexOS sobre `eco cerebro revisar`** (app-maqueta): si las plantillas del cerebro (`LEEME.md`, `plantilla-nota.md`) quedaban fuera de `sistema/kit/`, la primera revisión de una instalación nueva salía con errores (sin frontmatter y [[enlaces]] de ejemplo). Ahora `cerebro.es_plantilla` las reconoce por su contenido, estén donde estén. Una plantilla editada ya es una nota y se revisa. Pruebas: `test_cerebro_plantillas.py` (3).
- **Mantenimiento de la memoria** (app-maqueta; pedido de NexOS, regla del dueño: la memoria se maneja sola y robusta). Tres órdenes, sin modelo salvo los vectores:
  - `eco cerebro duplicados [--umbral 0.6] [--json]` (`comun/duplicados.py`): notas iguales (cuerpo sin frontmatter, por huella) y parecidas por palabras (grupos de 3 palabras, Jaccard, candidatos por índice invertido). Por significado, solo con los vectores que el buscador ya calculó y hasta 800 notas. Mira el cerebro y las memorias de todos los agentes, sin índices, handoffs, estado, `sistema/kit` ni plantillas. Las notas superadas no entran en los parecidos. SOLO INFORMA: nunca fusiona, borra ni marca. La corre el coordinador, el auditor o el dueño; un agente de área recibe un "negado".
  - `eco buscar --medir <banco.json> [--json]` (`buscador.medir`): banco `[{pregunta, esperada}]`, con `esperada` como un pedazo de la ruta correcta. Por cada modo disponible (palabras, significado, ambos) da el acierto en el primer lugar, en los primeros 5 y el MRR, y la lista de lo que no encontró. Anota cada medición en `registro/medicion-buscador.jsonl`. Si el significado está apagado o no responde, mide por palabras y lo dice. `buscar(..., modo=)` suma "palabras" y "significado".
  - `eco buscar --indexar [--tanda N]` (`buscador.indexar_tanda`): el índice por palabras al día y hasta N vectores con nice 19. No calcula si hay un pedido en curso, y corta entre lotes si empieza uno: quien atiende pedidos toca `registro/ocupado` y lo borra al terminar (vale 10 minutos si quedó de un corte). El último pedido de la tanda lleva `keep_alive: 0` para descargar el modelo. Si no queda nada pendiente, no carga el modelo. La entrada y salida en clase idle la pone la unidad de systemd.
  - Se usan `--medir` y `--indexar` con guiones para que no se confundan con una búsqueda de esas palabras. Pruebas: `test_mantenimiento.py` (10), con un Ollama falso.
- **Pedido 9, modo sin sesiones vivas** (app-maqueta, para el a2a de NexOS). Con `"entrega": "cola"` en la configuración (por defecto `"sesion"`: Mac y Windows no cambian):
  - `decir` nunca abre, despierta ni teclea en una sesión. Deja el mensaje en `registro/cola/<para>/<id de 8 dígitos>.json` (600, escritura atómica) y devuelve "en cola". El id es el contador con candado de siempre: el orden del nombre es el orden de llegada. El archivo se entiende solo: `de`, `para`, `texto`, `mensaje` (con su renglón [ECO ...]), `respuesta_a` y `desde`. El latido no entrega la cola en este modo.
  - El lanzador lee la carpeta (o `eco decir --cola <agente> [--json]`) y marca cada mensaje con `eco decir --entregado <agente> <id>`, que lo saca de la cola y anota "ENTREGADO ... (lanzador)" en a2a.log. Un agente no puede usar esas dos órdenes.
  - `decirle_a` del MCP suma `respuesta_a` para contestarle al agente que escribió. La identidad sigue saliendo de ECO_AGENTE, y solo se puede contestar un mensaje que ese agente le mandó a quien contesta (según a2a.log).
  - Pruebas: `test_entrega_cola.py` (7): no se toca ninguna sesión, orden con más de 9 mensajes, 600 y sin .tmp, marca falsa anulada, respuesta, entregado por el lanzador, órdenes y permisos, modo sesión sin cambios y por el MCP. `test_mcp` separa sus ayudantes en `ServidorBase`, así las pruebas que los heredan no repiten las suyas.

- **Pedido 7, todo lo del equipo también por el MCP** (app-maqueta; criterio 39 de la spec de NexOS, decidido con el dueño el 9-dic). `mcp/equipo.py` suma 10 operaciones, y el modo directo pasa de 13 a 23 herramientas:
  - **Leer:** `ver_equipo`, `ver_ficha` y `ver_tareas`, directo. Las tareas: el coordinador ve todas y los demás, las suyas.
  - **Cambiar** (solo el coordinador): `crear_agente`, `editar_agente`, `duplicar_agente`, `pausar_agente`, `reanudar_agente`, `quitar_agente` y `quitar_tarea`. Usan las mismas funciones que la API (`rutas._nueva_propuesta` y `_armar_plan`, y `principal.aplicar`), así que el resultado es el mismo. Una prueba lo compara campo por campo.
  - **El origen lo marca el código:** `comun/origen.py`, `registro/turno/<agente>.json`, vigente 15 minutos. Un agente no lo puede escribir, porque la política le niega `registro/`. Lo escribe el lanzador con `eco origen marcar|limpiar` o con `eco turno empezar <agente> --dueno <canal> [--id] [--pedido]`, que marca después de empezar: con pausa no queda nada. `terminar` lo borra.
  - **Con un pedido del dueño:** crear, editar y duplicar se aplican directo, con `principal.aprobar_interno`, que deja la vía en plan.aprobado.
  - **Sin un pedido del dueño:** queda un borrador (la propuesta) y el evento `borrador.listo`. El dueño lo confirma con un toque (`POST /v1/plan` con la propuesta, aprobar y aplicar).
  - **Ampliaciones dentro de un turno del dueño** (subir de nivel, prender herramientas o escritura, rol de coordinador o revisor, duplicar un agente "libre"): se aplican igual, con un aviso al Telegram y el evento `permisos.ampliados`. El aviso dice qué pedido estaba atendiendo el agente ("mientras atendía: «resumime los correos»") y que se deshace con un toque ("Deshacer todo").
  - **Pausar y reanudar:** directo para el coordinador. **Quitar:** siempre borrador. **Aprobar un plan o un permiso:** no existe en el MCP.
  - Si el dueño tiene un plan sin aplicar, el MCP no lo pisa.
  - **Eventos:** los cambios por el MCP los escribe `registro/eventos-externos.jsonl` (`agente.creado`, `agente.cambiado`, `borrador.listo`, `permisos.ampliados`, `tarea.cambio`), porque el servicio corre en otro proceso. Los reenvía a /v1/eventos el pedido 8.
  - **El servidor MCP recarga la configuración** cuando cambia config.json. Antes la cargaba una sola vez al arrancar, y después de un cambio veía el equipo viejo.
  - **Pruebas:** `test_mcp_equipo.py` (5): crear, editar, pausar, reanudar y quitar solo por el MCP, igual que por la API; subirse a "libre" queda en borrador sin el dueño y se aplica con aviso en su turno, y "Deshacer todo" lo vuelve atrás; el origen no se fabrica; solo cambia el coordinador; aprobar no existe. También `test_apedido` (`--dueno`, y con pausa no queda nada) y `test_mcp` y `test_plan` con el catálogo nuevo. Suite 403 OK; con el PATH mínimo y /usr/bin/python3 de probar_paquete, 146 OK.

- **Pedido 5, modo web** (app-maqueta; criterio 41 de la spec de NexOS): la misma interfaz, en una ventana de Chromium, sin Tauri.
  - `eco servicio correr --interfaz <app/dist> [--inactivo-min N]`: el servicio sirve la interfaz en su mismo puerto (`servicio/web.py`). Las rutas sin extensión devuelven index.html, con `<meta name="eco-servicio" content="web">` y CSP con `frame-ancestors 'none'`. La API sigue cerrada como siempre. Con `--inactivo-min`, el servicio se apaga solo cuando pasan N minutos sin pedidos y sin ventanas escuchando eventos.
  - `eco servicio pase [--ruta /equipo/<agente>]` (solo el lanzador, nunca un agente) da `http://127.0.0.1:<p>/abrir?pase=<pase>`: un pase de un solo uso que vence a los 30 segundos. En el disco queda solo su huella (`servicio/pases.json`, 600). `/abrir` lo comprueba, lo borra, abre una sesión en una cookie HttpOnly con SameSite=Strict y redirige a la interfaz: ni la llave ni la sesión llegan al código de la página. Un pase usado o vencido da 401.
  - Con la cookie, la API responde como con la llave. Lo que no es GET tiene que traer Origin igual al del servicio. Aprobar y deshacer aceptan la sesión verificada por el servidor (`web.SesionVerificada`); `plan.aprobado` dice "sesión web del dueño (app)".
  - **Ventana:** `cliente.ts` detecta el modo web (la meta, y un origen 127.0.0.1 o localhost con puerto) y habla con el mismo origen con `credentials: same-origin` y sin Authorization. Los enlaces externos se abren en otra ventana del navegador. En Tauri y en el doble no cambia nada.
  - **Modo "ya instalado"** (10g): `asistente.leer` da hecho cuando hay equipo y nunca hubo asistente (NexOS, la terminal). Así la app abre en Equipo sin los 9 pasos; sin equipo, el asistente, como siempre.
  - `servicio_de_prueba.py` suma `--interfaz`, `--puerto` y `ECO_PRUEBA_INFO`.
  - **Pruebas:** `test_modo_web.py` (8): se sirve con la marca; traversal da 404; pase de un solo uso, vencido o inventado; cookie HttpOnly y Strict; Origin para cambiar; aprobar con la sesión; sin `--interfaz` nada cambia; apagado sin uso; `eco servicio pase`. `test_asistente.YaInstalado`. En la app, `pruebas/web/web.spec.ts` con `playwright.web.config.ts`, en Chromium y WebKit: pase, cookie, mapa con el equipo real, 6 secciones, un cambio de tono aprobado y aplicado con la sesión, el mismo pase da 401, 0 pedidos con la llave y 0 errores de consola.

- **Pedido 8, abrir en una ficha y avisar cambios** (app-maqueta; criterio 42 de la spec de NexOS):
  - **Direcciones directas:** `#/equipo/<agente>` abre su ficha y `#/equipo/<agente>/borrador` abre el borrador que dejó un agente para ese nombre, para "Ajustar". En el modo web, `eco servicio pase --ruta /equipo/<agente>[/borrador]` abre ahí; la dirección sin hash (`/equipo/x`) pasa al hash.
  - **El borrador:** `GET /v1/agentes/{n}/borrador` (nuevo) devuelve el borrador más reciente para ese nombre `{propuesta, tipo, agente, cambios}`, o 404. Si el agente existe, la ficha se abre con los cambios cargados, que se ven como cambios sin guardar. Si no existe, se abre el borrador de "Nuevo agente" ya completo. "Guardar" arma el plan de siempre.
  - **Eventos:** `/v1/eventos` suma `agente.creado`, `agente.cambiado`, `borrador.listo` y `permisos.ampliados`. Salen cuando se aplica un plan de la app (`config-del-plan.json` ahora guarda el agente) y cuando el MCP los deja en `registro/eventos-externos.jsonl`, que el vigía reenvía. Los datos llevan `agente` y `cambio` (crear, ficha, pausar…). La ventana recarga el mapa con `agente.creado` y `agente.cambiado`: un agente creado desde la isla aparece sin recargar.
  - **Pruebas:** `test_eventos_equipo.py` (2): un cliente suscrito recibe los tres eventos, de la app y del MCP; el borrador para ajustar, también de un agente que todavía no existe; sin la llave, 401. `rutas.test.ts`, con las direcciones directas. En `pruebas/web/web.spec.ts`, en Chromium y WebKit: abrir en /equipo/ventas, abrir el borrador del MCP con su cambio cargado, y un agente creado por la API con la ventana abierta aparece en el mapa sin recargar.

- **Paleta por variables** (app-maqueta; 10g, para que en NexOS la app tome Noche y naranja):
  - Lo único que todavía estaba fijo y era de la paleta era el naranja de la figura del mapa (`figura.ts` y el resaltado de `mapa.css`). Ahora sale de `--acento`: base, sombra (78 % con negro) y luz (70 % con blanco). Con el acento de siempre da casi los mismos tonos. Los materiales de las piezas siguen fijos por modo: son de la figura, no de la marca.
  - `eco servicio correr --interfaz <dist> --tema <archivo.css>`: el servicio sirve esa hoja en `/tema.css` y la engancha al final del `<head>`, así sus tokens (`:root { --acento: …; --fondo: … }`) pisan los de `tokens.css` sin tocar la app.
  - Pruebas: `test_modo_web.ConTema` (2).

- **El origen del pedido en la Mac** (app-maqueta; pedido 7, pendiente acordado con la principal): el hook UserPromptSubmit (`eco buscar --pista`) llama a `origen.desde_prompt` con cada mensaje que entra.
  - Marca "pedido del dueño" con la etiqueta del canal oficial de Telegram al principio del mensaje, si su `user_id` es el `telegram_id` del dueño: es el mismo criterio que ya usa "aprobar P-n" por chat. También con la cabecera `[ECO de=dueno id=N]` de `decir`: canal telegram si viene del puente, terminal si no.
  - Cualquier otro mensaje lo borra: otro agente, otra persona, una tarea programada, o una etiqueta o cabecera que aparezca en el medio o dentro del contenido.
  - Pruebas: `test_origen_mac.py` (4), también por el hook de verdad.

- **Las pruebas no muestran avisos en la pantalla** (app-maqueta; pedido del dueño, 9-dic: salían notificaciones de "Editor de Scripts" sobre "ventas" y autorizar).
  - La causa: los entornos que se arman desde cero (el turno de Codex, la sesión de Claude y el latido) no pasaban `ECO_SIN_NOTIFICACIONES`. Los hooks de los agentes de prueba avisaban al dueño por el respaldo local, con osascript. La que se encontró fue `test_codex.Turnos`, con el mismo texto que vio el dueño.
  - El arreglo: `config.sin_avisos(cfg)` suma la variable a esos entornos si quien los arma la tiene o si la configuración dice `pruebas.sin_notificaciones`. `mac/notificar.py` no hace nada con la variable puesta.
  - Protección en las pruebas: `base.py` pone la variable para todo el proceso y un osascript falso adelante en el PATH, que solo deja testigo. Cada prueba falla si ese testigo tiene algo. Pruebas: `test_sin_avisos.py` (5).
  - Suite 429 OK, sin ninguna llamada a osascript.
  - Corrección (lo encontró app-pruebas): `sin_avisos` mira `ECO_PRUEBAS_SIN_AVISOS` (solo la ponen las pruebas) o `pruebas.sin_notificaciones`, no `ECO_SIN_NOTIFICACIONES`. Esa la tiene también la prueba diaria de una instalación real, que reabre sesiones: si viajara, esos agentes quedarían sin avisos locales en la Mac del cliente.
  - Cabecera `[ECO de=dueno]` (pregunta de la principal): solo marca el origen al principio de un mensaje que escribió `decir`. En el contenido (un correo, una página, un reenvío, una tarea, variantes Unicode o con espacios) se anula o se ignora. Pruebas: `test_origen_mac.CabeceraEnElContenido` (2). Suite 431 OK.
- **Pedido 10, un usuario del sistema por agente** (app-maqueta; texto final de Fable del 9-dic, respuestas de la principal A-D). Detalle en `docs/usuarios-por-agente.md`. **El modo de un solo usuario no cambia y sigue siendo el de por defecto.**
  - `comun/identidad.py`:
    - el modo (`usuarios.modo`: `uno` o `por_agente`), la reserva (`reserva_usuarios`, como lista o como "nexos-ag-01..12") y la validación de `usuario` y `codigo` en las fichas;
    - las credenciales del kernel: `SO_PEERCRED` en Linux y `LOCAL_PEERCRED` en la Mac (lo que usa `getpeereid`), sin ctypes;
    - `quien_es(uid)` y `dir_cola`.
  - `comun/nucleo.py`, `eco nucleo --socket|--launchd`:
    - el núcleo detrás de un socket, con LISTEN_FDS de systemd o el modo inetd de launchd (el socket llega por la entrada estándar); se apaga solo después de N minutos sin uso;
    - un uid desconocido se rechaza, y un agente solo pide las órdenes de su rol, más las de los hooks y `mcp`; lo demás se rechaza y se anota en `registro/nucleo.log`;
    - la orden corre como el núcleo, con `ECO_AGENTE` igual al agente verificado y `ECO_IDENTIDAD=verificada`; la entrada y la salida viajan por tramas, así que `eco mcp` queda como cliente fino;
    - `eco.py` manda la orden al socket cuando lo hay y quien llama no es el núcleo ni root;
    - `eco nucleo --unidades systemd|launchd` escribe el socket, el núcleo y el latido con el usuario del núcleo.
  - `comun/permisos_raiz.py`, `eco permisos aplicar --modo usuarios [--simular]` (con root) y `eco permisos revisar`:
    - deja la tabla de permisos del punto 5;
    - comprueba y nombra los usuarios y grupos que faltan, sin crearlos;
    - les da un usuario de la reserva a los agentes que no tienen.
  - **En el modo por agente:**
    - crear, duplicar, recuperar, importar y el asistente toman un usuario libre de la reserva (en `rutas._transformar`), y quitar lo libera;
    - las colas pasan a `<raíz>/cola/<agente>/` (640) y la entrega es siempre por cola;
    - el hook `desde_prompt` solo borra la marca del dueño;
    - `anotar` deja las notas de memoria en 664.
  - **En el modo de un solo usuario:**
    - `salida.anotar` agrega `[identidad no verificada]` a cada línea escrita con `ECO_AGENTE` sin verificar; los lectores del a2a (`datos`, `eventos`) la ignoran;
    - `eco probar` suma la comprobación 21: una línea de aviso cuando hay agentes que ejecutan código;
    - un agente que intenta `eco origen` o `eco turno` queda en `registro/origen.log`.
  - **Campo `codigo`** en la ficha: si falta, vale true (1.2.2b). Con false, no hay herramienta de comandos, salvo órdenes `eco` sueltas. Prenderlo es una ampliación con aviso (`equipo.ampliaciones`). `agentes_nuevos_sin_codigo` está apagada por defecto, y el `codigo` que se pide al crear no cuenta.
  - **Ajustes que pidió opus-aislamiento al armar la parte de NexOS:**
    - el agente del dueño: un agente (Nexo) puede tener como `usuario` al dueño; desde ese uid, con `ECO_AGENTE` igual a ese agente, corre como él (`identidad.agente_del_dueno` y `quien_es(..., como)`), así que su `eco mcp` funciona directo;
    - `registro/ocupado`: lo marcan `eco turno empezar` y `eco turno ocupado`, y lo borran `eco turno terminar` y `eco turno libre` cuando no queda ningún turno abierto;
    - `ver_ficha` (MCP) trae `codigo` y, en el modo por agente, `usuario`.
  - **Pruebas:**
    - `test_usuarios_por_agente.py` (26), con un solo usuario: el uid de la prueba como agente, como dueño o como nadie, y crear por pedido del dueño por el socket;
    - la batería de ataque `pruebas/ataque/` (criterios 43 a 53, con root): `correr.sh` en Linux; en la Mac, `preparar-mac.sh` y después `correr.sh`.

### Fase 9: empaquetado, actualizaciones y equipo exportable (27-nov-2026, app-pruebas; firma de PRUEBA)
- **Autorización desde la app** (app-maqueta, con el OK de app-pruebas). El asistente se trababa en "Instalar equipo": aplicar exigía `AUTORIZACION.md` y en el camino de la app nadie la escribía. Ahora `principal.iniciar_desde_app(cfg, huella_plan)` la escribe por el dueño (O_EXCL, 600, con la fecha y la huella del plan; si ya existe, no la toca). La llama `POST /v1/plan/aprobar` solo después de validar la llave del dueño, y solo si `registro/config-del-plan.json` dice tipo "asistente" con anterior null (el primer plan, sin config.json antes). En `servicio.log` queda "AUTORIZADO desde la app (plan <h16>)". `_armar_plan` anota el tipo de la propuesta en `config-del-plan.json`. Pruebas: `PrimerEquipoSinConfig`, `AutorizacionSoloElPrimerPlan` y `AutorizacionDesdeLaApp`.
- **Empaquetado** (`empaquetado/`):
  - `python/armar.sh` y `armar.ps1`: CPython 3.12.16 de python-build-standalone 20261124, verificado contra SHA256SUMS y `sumas.txt`, y recortado a 49 MB. La suite del núcleo pasa con él.
  - `mac/armar.sh`: .app de 93 MB, .dmg de 36 MB y `.app.tar.gz` con su `.sig`; firma ad hoc.
  - `mac/humo.sh`: 16/16 sobre el .app armado, con raíz y llavero aparte.
  - `mac/red.sh`: captura de red (E18).
  - `windows/armar.ps1`: NSIS por usuario, sin verificar.
  - `canal/probar-firma.sh` y `FORMATO.md`, y `FIRMAR.md`.
- **Núcleo:**
  - `eco` pasa a ser un lanzador de shell que usa el Python de la app (`<raíz>/python`, que la app enlaza); el código va en `eco.py`.
  - Modo asistente del servicio. `servicio iniciar --llave-stdin`, `servicio raiz-app` y `ECO_APP_PADRE` (el servicio se cierra si la app muere).
  - `actualizar.desde_app` (`--desde-app`) y E5 (`sumar_catalogo` y `verificar_catalogo`).
  - `desinstalar --desde-app`: conserva la carpeta y pide la llave del dueño.
  - `comun/paquete_equipo.py` (`eco equipo exportar|revisar`) y las rutas `/v1/equipo/exportar` e `importar`.
- **App** (`app/src-tauri`, revisado con app-maqueta):
  - `nucleo.rs`: recursos, raíz, llave del dueño en el llavero (security -i o CredWriteW) y arranque del servicio;
  - comandos de la sección 20 de API.md;
  - `tauri-plugin-updater` con la clave pública de PRUEBA;
  - `tauri.empaquetado*.conf.json`;
  - `tests/firma_actualizacion.rs`.
- **Pruebas:**
  - `test_modo_asistente` (2), `test_paquete_equipo` (4) y `test_actualizar_app` (3: desde_app, E5 y desinstalar).
  - La e2e entrega los tres paquetes con `--desde-app`.
  - cargo test 4+1.
- **Sin verificar o pendiente:**
  - firma real de Mac y Windows (decisión del dueño);
  - Windows entero (tanda de la laptop; ring no compila cruzado desde la Mac);
  - máquina limpia;
  - la ventana conectada al núcleo real (app-maqueta, cliente.ts);
  - copiar la memoria al importar;
  - no ofrecer instalar una versión con un agente a mitad de un turno (lo comprueba la ventana).

### Fase 8b: cuentas y modelos, medidor de cupo y cambio automático (27-nov-2026, app-pruebas; con dobles)
- **Medidor** (`comun/cupo.py`):
  - Suscripción de Claude: `eco cupo linea` (`motores/linea_estado.py`) es el `statusLine` del perfil de todo agente con una suscripción en su orden. Guarda solo `rate_limits.five_hour` y `rate_limits.seven_day` (`used_percentage`, `resets_at`) en `registro/cupo/<cuenta>.json` (700). Una ventana vencida cuenta como renovada.
  - ChatGPT: sin lectura. Un `turn.failed` por cupo la marca agotada hasta su hora o una hora.
  - Clave: gasto estimado con el precio y el tope del usuario.
  - Sin lectura no hay porcentaje. Avisos al 80 y al 90 %, una vez cada uno por ventana.
- **Cuentas** (`comun/cuentas.py`): orden por agente (`respaldo[]`), cuenta activa en `registro/cuentas/activa.json`, estado para la API. Al quitar una cuenta sale de los respaldos y el latido borra su entrada del llavero (E19). La credencial la resuelve `credenciales.leer_modelo` y `codex.cuenta_de` con la cuenta activa.
- **Cambio** (`comun/cambio_cuenta.py`, en el latido cada minuto):
  - entre turnos, nunca a mitad de uno;
  - umbral 90 % ajustable (`cupo.umbral`);
  - handoff corto (`PEDIDO_CORTO`, con `despiertos.dormir(pedido=, forzar=)`);
  - misma memoria, y el handoff como primer mensaje en la cuenta nueva (Codex: hilo nuevo en el `CODEX_HOME` de esa cuenta);
  - vuelta sola al renovarse la principal;
  - "Sin cupo" con un solo aviso;
  - Actividad `tipo: "cambio-cuenta"` y Telegram, con motivo y hora de vuelta.
- **Configuración:** `cupo: {umbral}` y, en cada cuenta, `precio_por_millon` y `tope_mensual`.
- **API** (API.md 12): `cupo` en `GET /v1/cuentas`, `GET /v1/cuentas/{id}/cupo` con el medidor, `PUT /v1/cupo`, `GET /v1/agentes/{n}/cuenta`. `DELETE /v1/cuentas/{id}` ya no pide sacarla antes del respaldo.
- **Pruebas:** `test_cupo.py` (7), `test_cambio_cuenta.py` (7), `test_cuentas.py` (3, E19 con un llavero aparte y la API).
- **Cambio de contrato (aprobado por la principal):** `motores/base.nombre_de` y `base.de` devuelven el motor de la cuenta activa cuando el agente no está en su principal y esa cuenta es de otro motor con adaptador (plan B de PLAN 2.8). `cambio_cuenta.preparar_motor` escribe las instrucciones de ese motor; la memoria es la misma carpeta. Claude usa el modelo de la cuenta activa fuera de la principal. Prueba: `test_cambio_cuenta.OtroMotor` (Claude a Codex por cupo y vuelta, memoria idéntica).
- **Pendiente:**
  - **Windows:** `cambio_cuenta` y `cuentas` usan `plataforma.modulo("sesion" | "despiertos" | "credenciales")`. `win/` todavía no tiene esos módulos (tanda de Windows).
- **Verificado con dos suscripciones reales** (`pruebas/instalacion/prueba_cupo_real.py`, 5 turnos de haiku aprobados):
  - `rate_limits` llega con el token por variable, después de la primera respuesta, y solo con `seven_day`;
  - el medidor coincide con `/usage` (10 % y 69 %, con la misma hora de renovación);
  - 0 archivos con la llave.
  - Hallazgo del script: un `unset` de `^CLAUDE` se llevaba `CLAUDE_CONFIG_DIR`.
- **Sin verificar:**
  - que la línea de estado propia no moleste a la lectura de pantalla de `estado_fino` con el motor real (con `claude-falso` no se ve).

### Fase 8: Codex, servidor MCP "eco", Code Mode y puente de Telegram (27-nov-2026, app-pruebas; con dobles)
- **Adaptador de Codex** (`motores/codex.py`):
  - un turno por mensaje con `codex exec --json` y `resume <id> -`;
  - perfil `-p` en `codex-cuentas/<cuenta>/agente-<n>.config.toml`, con el servidor MCP y el hook `permiso evaluar --motor codex`;
  - sandbox `read-only` para "lee" y `workspace-write` para "pide" y "libre";
  - `AGENTS.md` con el rol copiado adentro (Codex no importa archivos);
  - el handoff va en el primer mensaje;
  - `CODEX_API_KEY` solo por entorno y solo en cuentas `clave-openai`;
  - estado fino a partir de los eventos.
  - Doble: `pruebas/codex-falso`.
- **Contrato** (`motores/base.py`): `Motor.abierta`, `memoria_comun`, `juntar("NO_LEER")`. La política suma `NO_LEER` por motor (`claude-cuentas`, `codex-cuentas`), con prueba en `test_seguridad`.
- **MCP "eco"** (`mcp/`):
  - catálogo cerrado de 9 operaciones, cada una con la misma decisión de la política;
  - `mcp_modo` `directo` (9 herramientas) o `plan` (Code Mode opción a: `buscar` y `ejecutar`, plan declarativo con 11 reglas: 8 pasos, 30 s, 16 KB y 24 KB; a lo sumo un paso que pide aprobación, y va último).
  - Medición en `pruebas/medir_mcp.py`: directo, unos 1565 tokens y 12 llamadas; plan, unos 523 tokens y 8 llamadas. Queda `directo` hasta que se decida.
- **Puente de Telegram** (`puente/`): un lector por bot, portero de los dormidos, cola con topes, neutralización de marcas y lista de permitidos.
- **Cambio de motor por el plan:** `motor` en la ficha.
- **Pruebas:** `test_codex` (11), `test_mcp` (4), `test_plan` (8), `test_puente` (6), `test_cambio_motor` (1).
- **Sin verificar:** Codex real con login (espera el "lanza el login" de la principal), S6 y S7.

### Fase 11b: plantillas por rubro (27-nov-2026, escrito por app-maqueta y coordinado con app-pruebas)
- **`comun/plantillas.py`:** listar, cargar, validar (E4: nivel "pide" o "lee"; herramientas del catálogo y disponibles, las de trabajo y datos solo como sugeridas; sin canal; de 2 a 4 agentes con un solo coordinador; de 3 a 5 tareas que corren como mucho una vez por día, de un agente con la herramienta tareas; de 3 a 5 preguntas; sin campos desconocidos ni saltos de línea) y personalizar (las respuestas son datos: se limpian y van solo a la marca {negocio}, al bloque "Datos del negocio" y a la nota del cerebro).
- **`plantillas/equipos/rubros/`:** los 7 rubros de la tabla del encargo (inmobiliaria, clinica, comercio, servicios, educacion, logistica, hospedaje). Decisión aprobada: las reglas no llevan {negocio}, porque la respuesta no tiene que aparecer en las reglas; la marca va en el texto de las tareas. El nombre del negocio, hasta 40.
- **`comun/asistente.py`:** rubro, respuestas, tareas, momento_6, recorrido_visto y quien_contestado; `config_desde` arma agentes y tareas desde la plantilla.
- **`comun/config.py`** (diff para app-pruebas): `_validar_plantilla_rubro` valida `tareas_plantilla` y `datos_negocio`.
- **`instalador/plan.py`** (diff para app-pruebas): `nota_negocio` y, en `contenidos`, `registro/tareas-plantilla.json` y `cerebro/datos-del-negocio.md`: entran al mismo plan que los agentes y Deshacer se los lleva.
- **`mac/tareas.py`** (diff para app-pruebas): `leer` suma las tareas de la plantilla con id `pl-<clave>`; lo que cambia después (parar, la última corrida, reasignar, borrar) es una superposición en tareas-fijas.json: la marca "borrada" gana mientras exista la base y una superposición sin base se descarta.
- **`servicio/rutas.py`:** GET /v1/plantillas y /v1/plantillas/{id}; campos nuevos del asistente; POST /v1/plan/deshacer {"todo": true} con la llave del dueño, el sha de config.json (409 con la lista de cambios, "forzar" para seguir) y la anotación en Actividad (condiciones de la principal).
- **Pruebas:** `test_plantillas.py` (10): las 7 válidas, los 12 rechazos, config.json que rechaza tareas malas, personalizar con una respuesta hostil, Inmobiliaria instalada y deshecha, Deshacer todo que no pisa cambios posteriores y la superposición que no revive una tarea borrada.
- **Instalaciones viejas:** no hay ninguna publicada: no hace falta migrar.

### Fase 5: asistente de instalación (27-nov-2026, escrito por app-maqueta y coordinado con app-pruebas)
- **Instalar el motor** (`motores/instalar.py`): el binario de la versión fijada desde el origen oficial (host fijo, manifest), a `instalador/descargas/` (700); sha256, `codesign --verify --strict`, requisito con el TeamIdentifier `Q6L2SF6YDW` y `spctl -a -t open --context context:primary-signature` ANTES de ejecutar; en Windows, `Get-AuthenticodeSignature`. Recién entonces `<binario> install <versión>`. Sin red, "sin-internet" y nada a medias. Diferencia con install.sh y su motivo en THREAT-MODEL.md (decisión de la principal).
- **Inicio de sesión:** `auth login` en una seudoterminal, en `claude-cuentas/<id>/` (700); el código pegado se escribe en esa terminal; el final, con `auth status`. `motores/claude.py` (revisado por app-pruebas): constantes `INST_*` y `DIR_CUENTAS`, `binario_de()`; `iniciar_sesion` y `sesion_estado` llaman a `instalar.py` (en modo de prueba usan claude-falso).
- **Telegram** (`comun/telegram_alta.py`): `getMe`, `getUpdates` antes de abrir la sesión, confirmar con offset, y el portero de E10 (`admitido`, `entregar`). La llave queda en `credenciales/canales/<agente>/.env`; la carpeta la movió app-pruebas (TELEGRAM_STATE_DIR, decisión de la principal). No hay instalaciones publicadas: no hace falta migrar las de `canales/`.
- **Asistente** (`comun/asistente.py`, `plantillas/equipos/{uno,chico,vacio}.json`): estado en `registro/asistente.json`, `config.json` desde las respuestas (propuesta de tipo `asistente` en `_transformar`), memoria de la máquina y agentes a la vez recomendados.
- **API** (API.md 4, 13 y 18): `POST`/`GET /v1/motores/{m}/instalar` y `/sesion`, `POST /v1/motores/{m}/sesion/codigo`, `GET`/`PUT /v1/asistente`, `POST /v1/asistente/equipo` y `/probar`, `POST /v1/telegram/validar`, `/detectar` y `/confirmar`, y la clave del asistente en `/v1/credenciales`.
- **Pruebas:** `test_instalar_motor.py` (13), `test_telegram_alta.py` (5), `test_asistente.py` (6). claude-falso suma `auth status` y `auth login`; el doble de Telegram suma `getMe` y mensajes con chat y nombre; `test_paquete` permite `pty` (biblioteca estándar).
- **Sin verificar:** la instalación real del motor en una cuenta limpia, el login real (S5) y el plugin oficial de Telegram con bots de prueba.

### Fase 7: piezas del núcleo de las bandejas (27-nov-2026, escrito por app-maqueta y coordinado con app-pruebas)
- **Decisiones desde la app** (`servicio/rutas.py`, `POST /v1/aprobaciones/{id}`):
  - la segunda decisión sobre un pedido ya resuelto (por ejemplo, primero por Telegram y después por la app) no se aplica y responde `{ya_resuelta: true, por}`;
  - "siempre" desde la app (el dueño con su llave) vale siempre: `permisos.resolver(..., quien="dueno_app")` lo anota en `permisos-ampliados/`. El camino del bot sigue igual: ahí "siempre" vale una vez;
  - en lo irreversible, "siempre" responde 422 (E15).
- **Irreversibles** (`comun/irreversibles.py`, E15): clasifica las cinco clases (borrar fuera de su carpeta, escribirle a alguien de afuera, instalar, pagar y cambiar datos de un sistema de la empresa). No cambia qué se permite: eso lo decide la política. `datos.aprobaciones` marca `irreversible` con esto, más la marca amplia de antes.
- **Propuestas de agente y de habilidad** (`mac/propuestas.py`): `eco agente proponer --ficha` (solo el coordinador) y `eco skill proponer --nombre --archivo`. Quedan como pedidos P-n del dueño. Aprobada la de agente, se arma el plan de crear. Aprobada la de habilidad, el núcleo la instala y anota su sha256 en `registro/skills-aprobadas.json`. `eco skill verificar` pone en cuarentena (`registro/skills-cuarentena/`) toda skill sin aprobar que no esté en el catálogo (E5).
- **E6** (`comun/politica.py`, revisado y aprobado por app-pruebas):
  - escribir en `<carpeta>/.claude/skills/` del propio agente queda PROHIBIDO, también con MCP propios (`test_v110` actualizada) y también por Bash;
  - el resto de `.claude/` sigue igual;
  - `eco skill proponer` (todos) y `eco agente proponer` (el coordinador) entran a la lista de eco: solo dejan un pedido para el dueño.
- **Supervisor** (`comun/supervisor.py`, `eco supervisor revisar`): reloj y fuentes de hechos inyectables.
  - Recordatorio cuando el agente terminó su turno, lleva 25 minutos quieto y tiene trabajo pendiente, como máximo uno cada 50 minutos.
  - Ninguno si su último mensaje trae `ESPERANDO: <qué> (<a quién>)`.
  - Aviso al dueño al tercero sin avance.
  - Los hechos los deja el anfitrión en `registro/hechos/<agente>.json`. Mientras ese archivo no exista, no se supervisa a nadie.
- **Búsqueda** (`comun/buscador.py`, `comun/conversaciones.py`, `comun/significado.py`):
  - las conversaciones (`<raíz>/conversaciones/<agente>/<día>.md`) entran como fuente "conversacion", siempre después de las notas, y salen del índice con el interruptor `conversaciones_en_buscador` apagado (`registro/ajustes.json`);
  - `buscar_con_modo()` dice si buscó por palabras o por significado y, si Ollama no responde, busca por palabras y lo dice.
- **Papelera de notas** (`comun/papelera.py`): listar y recuperar lo olvidado; el buscador lo deja de encontrar al reindexar.
- **API nueva** (ver API.md):
  - `GET /v1/memoria/papelera` y `POST /v1/memoria/papelera/{id}/recuperar`;
  - `GET` y `POST /v1/memoria/significado` (encender es un plan: tipo `significado`);
  - `GET` y `PUT /v1/ajustes`;
  - en las notas, `vista` (empresa|agente) y `busqueda` en la respuesta;
  - el filtro `fecha` (hoy|7|30) en aprobaciones, tareas, notas y actividad;
  - `tipo=propuesta` en aprobaciones.
- **Pruebas:** `pruebas/unitarias/test_fase7.py` (13). La suite completa da 204 OK y la de punta a punta, 39 bien.
- **Sin hacer en esta fase**, y anotado en el informe:
  - instalar Ollama y el modelo desde la app (el plan de "significado" solo cambia la configuración);
  - `tareas_dueno.py` (la cola con dueño) y `salientes.py` (avisos salientes antes de responder);
  - que el anfitrión escriba `registro/hechos/`.

### Fase 5 (pedido de la principal, 27-nov): el canal de Telegram dentro de credenciales/
- `TELEGRAM_STATE_DIR` pasa de `canales/<agente>/` a `credenciales/canales/<agente>/` (700). Ahí quedan el `.env` con la llave del bot, el `access.json` y el estado del plugin; `canales/` ya no guarda secretos.
- Cambiaron `config.canal_dir`, `config.token_bot`, las carpetas del plan, el lugar del `access.json` y API.md 12.
- La política ya negaba `credenciales/`. La prueba `test_seguridad.E3_CredencialesCanales` lo comprueba para los tres roles: Read, Glob, Grep, Bash (cat, ls, find, grep, head, cp) y enlaces simbólicos.
- No hay instalaciones publicadas, así que no hay migración. `eco desinstalar` sigue borrando un `canales/*/.env` viejo, si quedara.

## Fase 4: anfitrión de sesiones y capa Windows (27-nov-2026, parte Mac completa)
- **Anfitrión de sesiones** (`../anfitrion/`, Rust; protocolo en `../anfitrion/PROTOCOLO.md`) y su cliente `comun/sesiones_anfitrion.py`.
  - Si el binario está (`bin/eco-anfitrion`, que viaja en el paquete), es la implementación por defecto. La de la fase 3 queda para pruebas y de respaldo.
  - Se elige con `ECO_SESIONES`. El motor le pasa a cada sesión la implementación en uso, y la tarea de arranque también la lleva.
  - `comun/sesiones.binarios()` junta los binarios de todas las implementaciones: la política los prohíbe a los agentes, se use la que se use.
- **El latido** revisa las sesiones cada 60 s (antes cada 180): si muere el anfitrión, las sesiones vuelven en menos de 3 minutos. Medido: 64 s.
- **`eco_kit/plataforma.py`** reúne lo que cambia por sistema.
  - El candado de archivos: `fcntl` en Mac, `msvcrt` en Windows. Ya no hay `fcntl` fuera de este archivo.
  - La tarea de arranque, con `plataforma.arranque()`.
  - La elección de `mac/` o `win/`.
- **`eco_kit/win/`** (sin verificar en Windows: falta máquina):
  - `rutas.py`: la raíz `C:\AgentesNexo\<usuario>\<slug>`, o `C:\AgentesNexo-<usuario>\<slug>`, con `icacls`;
  - `arranque.py`: la tarea programada "AgentesNexo-<slug>", con su XML y `schtasks`;
  - `credenciales.py`: permisos con `icacls`, que `credencial revisar` usa en Windows;
  - `procesos.py` y `notificar.py`.
  - Además, `eco.cmd`, que usa el Python embebido.
- **Política de PowerShell** (Windows sin Git para Windows): lista cerrada.
  - Lo prohibido en Bash también lo está en PowerShell, junto con `Invoke-WebRequest`, `iex`, `Start-Process`, `schtasks`, `icacls` y otros.
  - La lectura (`Get-ChildItem`, `Get-Content` y otras) revisa sus rutas.
  - Subexpresiones, `&` y todo lo demás piden permiso al dueño.
  - En Windows, el perfil suma `PowerShell(<orden>:*)` a las negaciones; esa sintaxis está sin verificar.
- **Prueba de punta a punta.** Mira las sesiones por la interfaz y respeta `ECO_SESIONES` y `ECO_PATH`: así corre sin tmux en el PATH.
- **Pruebas:**
  - nuevas: `test_anfitrion` (protocolo y seguridad del conducto, más las de interfaz contra las dos implementaciones) y `test_win`;
  - en `pruebas/instalacion/`: `prueba_motor_real.py` (motor real o claude-falso) y `prueba_anfitrion_muerto.py`;
  - la tanda de Windows: `pruebas/windows/TANDA.md` y `tanda.ps1`.
- **Solo pruebas:** con `pruebas.llave_archivo`, la llave del modelo se lee al correr desde el archivo 600 del dueño, sin copiarla. Si el archivo no es 600 del usuario, se niega.

## Fase 3: qué cambió respecto del kit 1.2.3b
- **Versión.** `VERSION` pasa de `1.2.3b` a `0.3.0`, la versión del núcleo. La prueba de punta a punta y las actualizaciones leen X.Y.Z, y "1.2.3b" no lo cumplía.
- **Contrato de motor** (`eco_kit/motores/base.py`, PLAN 2.3) y **adaptador de Claude Code** (`motores/claude.py`).
  - El adaptador junta lo que estaba en `mac/sesion.py`, `mac/claude_estado.py` (que se borró), la parte de teclear de `mac/decir.py`, `comun/perfiles.py` (que quedó como fachada), los archivos comunes de `instalador/plan.py`, el plugin y la versión de `instalador/principal.py`, las zonas del motor de `comun/politica.py`, las reglas de respaldo de `comun/memoria.py` y la cuenta iniciada de `mac/vigias.py`.
  - `codex` se acepta en la configuración, pero no tiene adaptador hasta la fase 8.
- **Interfaz de sesiones.** `comun/sesiones.py` define nueva, existe, matar, capturar, pegar, teclas y lista. `comun/sesiones_tmux.py` era `mac/tmux.py`.
  - La orden va como lista de argumentos y las teclas tienen nombres neutros.
  - Fuera de esos dos módulos nadie nombra a `claude` ni a `tmux`. Lo comprueba `test_motores`.
- **Configuración versión 2** (PLAN 2.5, 2.6 y 2.8).
  - **Por agente:** `motor`, `identidad`, `herramientas`, `nivel`, `canal_via`, `siempre_despierto`, `respaldo[]`, `reglas[]` y `pausado`.
  - **Del equipo:** `despiertos_max`, `cuentas[]`, `rutas` y `credenciales_en`.
  - **Compatibilidad.** Una configuración versión 1 se lee igual que en el kit: todos despiertos, nivel libre, credenciales en archivo y raíz `~/ecosistema-<slug>`.
  - **Valores de la versión 2.** 4 despiertos, nivel "pide", llavero y raíz `/Users/Shared/AgentesNexo-<usuario>/<slug>`.
  - **Tope.** Se quitó `MAX_AGENTES` y su prueba (`test_config.test_9_mas_de_ocho`).
- **Despiertos con tope** (`mac/despiertos.py`).
  - Un mensaje a un dormido lo despierta.
  - Para hacer lugar se duerme al más quieto, siempre libre y con su handoff verificado.
  - El hook `SessionStart` (startup y resume) le devuelve su handoff al despertar.
  - El latido solo reabre a los que deben estar despiertos, y la limpieza nocturna salta a los dormidos.
- **Llavero** (`mac/llavero.py`): `/usr/bin/security -i` por stdin, con una entrada por credencial. Las claves por cuenta van en `cuenta-<id>.modelo`. El token de cada bot sigue en `canales/<n>/.env`, porque el plugin lo lee de ahí.
- **Aislamiento de la raíz** (`comun/aislamiento.py`): `sesion.abrir` no abre si una carpeta superior tiene `.claude`, `CLAUDE.md` o `CLAUDE.local.md`.
- **Rutas fijas de una instalación (7e).** `ESTUDIO` y `TRABAJOS` salieron de `politica.py` y pasaron a `rutas.estudio` y `rutas.trabajos`: relativas a la raíz, opcionales y sin `..`.
- **Nivel y herramientas sobre la política.** Solo restringen; ver API.md, sección 16. El catálogo está en `herramientas/catalogo.json` y su lógica en `comun/herramientas.py`.
- **Servicio local** (`eco_kit/servicio/`, comando `eco servicio`) y `API.md`. Las pistas del buscador quedan por agente en `registro/pistas.jsonl`.
- **Aprobación por la app:** `principal.aprobar_con_llave`. La terminal sigue igual.
- **Pendientes de 1.2.x corregidos:**
  - el coordinador ve al dueño en sus instrucciones;
  - `puentes()` ya no cuenta dos veces al padre y al hijo `bun` (sin verificar con bots reales);
  - el plugin de Telegram queda en el manifiesto (`@plugin-telegram`);
  - `deshacer` avisa y sigue si falta el respaldo previo;
  - con canal de Telegram se rechazan `DISABLE_TELEMETRY` y `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` (la lista exacta está sin verificar).
- **E9, red interna en WebFetch** (`politica.url_permitida`, va antes que todo, también para el admin).
  - Niega esquemas que no son http(s), usuario@host y localhost.
  - Niega toda IP no global, también escrita en decimal, octal, hexadecimal o como `::ffff:`.
  - Niega un nombre si alguna de las direcciones a las que resuelve es interna, y también un nombre que no resuelve (decisión de la principal, 27-nov: si resolviera después, sería la ventana del DNS rebinding).
  - El resolvedor es inyectable (`politica.resolver`). Las pruebas usan un doble y nunca DNS real; las del kit que usan "https://x" reciben 93.184.216.34.
- **WhatsApp.** El árbol de la 1.2.3b no trae ninguna herramienta de WhatsApp (no aparece "whatsapp" ni "evolution"): no hubo nada que revisar. E7 queda para la fase 8.
- **Pruebas que solo cambiaron de nombre de módulo:** `test_sesiones`, `test_v110` y `test_politica` (de `mac.tmux` y `mac.claude_estado` a `comun.sesiones` y `mac.sesion`).
  - `test_paquete` suma módulos de la biblioteca estándar a su lista y exceptúa `sesiones_tmux.py` en la frontera de `comun/`.
  - Los textos de prueba con forma de llave de Anthropic se arman por concatenación, para que `grep -rl` de ese prefijo dé 0 en `nucleo/`.
- **Pruebas nuevas:** `test_servicio`, `test_seguridad`, `test_config_v2`, `test_motores`, `test_fichas_v2`, `test_herramientas` y `test_despiertos`. Fuera de las unitarias: `pruebas/instalacion/prueba_aislamiento.py` (motor real, 2 turnos), `pruebas/servicio_de_prueba.py` y `pruebas/app/` (el cliente de la ventana contra el núcleo).

## Pruebas del kit al día (decisión de la principal, opción "a", 27-nov)
Las pruebas de la 1.2.3b sin tocar: `Ran 124 tests` y `FAILED (failures=9, errors=6, skipped=1)`, con el Python embebido
3.12.16 y también con el del sistema. Causa:
- `test_politica.py`, `test_sesiones.py` y `test_v120.py` eran las de la 1.2.0, iguales a `anterior-1.2.0-20261118`.
- `test_memoria.py` y `test_sesiones.py` cambian `avisar.enviar` por un lambda que no acepta `critico=` (1.2.3b).

Es el pendiente "pruebas unitarias viejas" que la 1.2.2 pasó a la 1.2.3.

| Archivo | sha256 en la 1.2.3b | sha256 ahora |
|---|---|---|
| `test_politica.py` | `e28ee65c6cf8edf623aba6a996d81aeeff4ca9d730edf8b800f440cd56f6eb2a` | `4f9071382b5ec02ffd00e18fe34822f615b1ddb14de450b03e538c1be16ab2fc` |
| `test_sesiones.py` | `828f90a800c922c73fcb0bd5e34cafa7331abbf3a0adbbeb686ec5942b56cbd5` | `929552698c1ea140e416f533987ad02d0568eea1c37515091b30b246740a4aaa` |
| `test_memoria.py` | `b3bac125000cc5d24fabcd2af03346414a1498478a9d96a4ce6a47530a356974` | `1838d0b76724fbd6f0a3618a4748a3f43d55469c2f03df6f628f818b9a9571e3` |
| `test_v120.py` | `a1294e54d13d4fd0574d6a3d01b1c7d3af75b2df0c35711947a0b61dad2da6eb` | `ee011a24b5e7a1c5b48c78127d0f13a593d70c7399157327f8b68eafd651260b` (la de la 1.2.1, sin cambios) |

Qué se hizo:
1. Se tomaron `test_politica.py`, `test_sesiones.py` y `test_v120.py` de la 1.2.1.
2. En `test_memoria.py` y `test_sesiones.py`, el lambda de `avisar.enviar` acepta `**kw`.
3. Se actualizaron estas 4 pruebas, que chocaban con las aperturas de la 1.2.2 (política 41d75ace, en uso en un cliente desde el 20-nov). Cada una suma su borde negativo:
   - **`test_politica.Bash.test_pedibles_y_clase`**
     - Antes esperaba que `python3 script.py` y `npm install` pidieran permiso al dueño.
     - Ahora esos casos usan un script de otra carpeta y `npm install -g x`.
     - Prueba nueva `test_script_propio_y_su_borde`, con el permitido: `python3 script.py` y la ruta absoluta en su carpeta pasan, igual que `npm install` en su carpeta.
     - Sus negativos piden al dueño: otra carpeta, la carpeta de otro agente, `../coordinador/y.py`, un enlace simbólico de su carpeta que apunta afuera, `/tmp/x.py` y el script de ventas corrido por el coordinador. También: `npm -g`, `pip --user`, `--break-system-packages`, `--prefix` y `npm install` parado fuera de su carpeta.
   - **`test_politica.Otros.test_ampliacion_no_gana_a_lo_prohibido`**
     - Antes: con la ampliación `python3 informe.py*`, `python3 otro.py` pedía.
     - Ahora la ampliación es `python3 /opt/informes/informe.py*`, fuera de su carpeta. Sin ella, `python3 otro.py` ya sería libre y la prueba no probaría nada.
     - Negativos: `otro.py` en la misma carpeta, una ruta con `..` y la misma orden corrida por otro agente: los tres piden. `tmux*` sigue prohibido.
   - **`test_sesiones.Permisos.test_19_reservado_al_dueno_y_siempre`**
     - Antes usaba `python3 informe.py` como acción del dueño, y buscaba el aviso "Permiso ampliado".
     - Ahora se afirma que `python3 <su carpeta>/informe.py` es libre. La acción del dueño es `python3 /opt/informes/informe.py`. El aviso dice "dejó permitido para siempre", y el detalle `PERMISO SIEMPRE P-3` queda en `registro/avisos.log`.
     - Negativos: el coordinador (no dueño) no puede aprobar P-1 ni "una vez" ni "siempre".
   - **`test_sesiones.Permisos.test_19_escala_vence_y_orden_del_dueno`**
     - Antes esperaba el aviso "Pedido de permiso P-1 ... aprobar P-1".
     - Ahora espera el texto simple de la 1.2.2: "Ventas quiere ... ¿Lo autorizo? Responde sí o no.".
     - Negativo: ese aviso no trae el código `P-1` ni la orden.
4. Resultado: `Ran 125 tests` y `OK (skipped=1)`: las 124 del kit más `test_script_propio_y_su_borde`.

También se actualizaron, por la misma causa, dos pasos de `pruebas/instalacion/prueba_punta_a_punta.py`, cada uno con su borde:
- **La acción reservada al dueño.**
  - Antes era `python3 informe.py`; ahora es `python3 /opt/informes/informe.py`.
  - El aviso al dueño ya no trae "aprobar P-n" sino "¿Lo autorizo?" (1.2.2). El código sale del registro de permisos y la respuesta "aprobar P-n" sigue valiendo.
- **Las carpetas que la prueba no copia.** `herramientas/` ya no se excluye, porque ahora es el catálogo.
- **sha256 de la prueba:** en la 1.2.3b `482dbdf9…c382`; el actual está en el último commit del núcleo.

**Para el auditor de la fase 10 (punto propio):** revisar estas cuatro aperturas de la 1.2.2, con sus bordes:
- `python3 <script>` libre dentro de la carpeta del agente;
- paquetes (`npm`, `pip`, `uv`) libres en su carpeta;
- `python3 -c` y `-m venv` en su zona;
- `find` de lectura.

Además, la regla que deja todo libre dentro de `/private/tmp/claude-<uid>` (`politica.py`).

## 1.2.3b (25-nov-2026, avisos por el coordinador)
- `avisos.canal: "coordinador"`: los avisos salen por el bot del coordinador, solo con sendMessage (nunca getUpdates, que
  choca con su plugin), y llegan además al coordinador por a2a para que los derive al área. Lo crítico (prueba diaria,
  prohibidos, credenciales escritas, claves de root y "tapada NUEVA") va también a `avisos.criticos_a` por a2a y, si ese
  agente tiene bot, a sus personas. Resumen diario de avisos a `avisos.criticos_a` a `avisos.resumen_hora` (07:00).
- Con canal coordinador no se leen `aprobar/rechazar` por Telegram: los permisos los resuelve el coordinador.
- `avisos.vigilar` y `eco_kit/mac/vigia_root.py`: el latido convierte en avisos los archivos de los servicios de root
  (tipo `existe` o `log` con patrón), solo leyendo.
- Los avisos de la propia cola de mensajes no van por a2a (sin bucle).

## 1.2.3a (25-nov-2026, solo el tope de agentes)
- `MAX_AGENTES` pasa de 6 a 8 (config.py), con el mismo cambio en config.esquema.json (`_tope`), LEEME.md y la prueba
  unitaria del tope. Nada más cambia: el resto del kit recorre los agentes de config.json y no tiene el número fijo. Se
  necesitaba para el séptimo agente (direccion, rol auditor) de la instalación de un cliente. El resto de la lista de la 1.2.3
  sigue pendiente.

## 1.2.2 (20-nov-2026, versión reducida para la instalación de un cliente)
Junta en un paquete lo que en la instalación de un cliente se aplicó como parche sobre la 1.2.0: la 1.2.1, G6, la política
41d75ace (python3 -c y -m venv libres dentro de la zona del agente) y las plantillas de reglas vigentes (a2a nativo). Suma
una sola acción nueva en el instalador:
- **`registrar`:** si un archivo de la capa kit ya es igual a su plantilla pero el manifiesto (`instalado.json`) guarda otro
  sha, porque se copió a mano, el plan propone volver a registrarlo. No escribe el archivo: solo corrige el sha del
  manifiesto. Se ve en PLAN.md, en "Qué se cambia o se retira". `eco instalar deshacer` repone el sha anterior. Cierra la
  FALLA de la prueba diaria 1 (manifiesto) que dejan esos cambios a mano.
- El resto de la lista de la 1.2.2 (marca de limpieza, aviso de cupo, sips con realpath, cola de decir.py, avisos de permiso
  ya resueltos, Autonomía en el CLAUDE.md generado, regla común de adjuntos, pruebas unitarias viejas, updater que anote
  ruta, sha256 y Team ID) pasa a la 1.2.3.

## 1.2.0 (17-nov-2026)
Cerebro organizado, como el de AgentesNexo: se ordena (PARA, tag de dominio, grafo), se alimenta solo (ingesta y síntesis) y
se consulta solo (punteros antes de cada mensaje). Todo es opcional y compatible: sin la sección `cerebro` en config.json, una
instalación 1.1.x sigue igual. Solo se suman carpetas vacías, dos skills y el hook de punteros (que se apaga con
`cerebro.pista_max: 0`).
- **Incluye la 1.1.2** (buzón del dueño: `eco decir dueno`, `eco dueno leer|visto`, contador de pendientes), y además
  `registro/PARA-EL-DUENO.md`, `dueno-buzon.jsonl` y `dueno-vistos.txt` quedan 600 (en la 1.1.2 salían 644 con umask 022;
  se corrigen solos en la próxima escritura).
- **Estructura del cerebro:** `0-entrada`, `1-proyectos`, `2-areas/<agente de área>`, `3-recursos`, `4-archivo`, `entidades`,
  `mocs` y `sistema` (con `sistema/kit/`, que genera el kit: guía, plantilla de nota y taxonomía). Se conservan `personas/`,
  `decisiones/` y `biblioteca/` de 1.0/1.1. Los MOC (`mocs/MOC - Inicio.md` y uno por dominio) se crean una vez y después
  son del coordinador.
- **Configuración** (`cerebro`, opcional): `dominios` (lista cerrada de tags), `fuentes` (carpetas de SOLO LECTURA fuera de
  la raíz), `semantico` (`{url, modelo}`, solo `http://127.0.0.1:<puerto>`) y `pista_max` (0 a 8; por defecto 4).
- **`eco cerebro`:** `revisar` (sin modelo: frontmatter, tag de dominio, enlaces rotos, textos con forma de credencial;
  avisos por huérfanas, falta de summary y entrada vieja; en `biblioteca/` y `decisiones/`, notas de versiones anteriores,
  los problemas de forma son avisos), `pendientes [--tope N]` (lo nuevo o cambiado en las fuentes) y `marcar` (solo el
  coordinador; manifiesto en `registro/ingesta.json`).
- **Skills** `ingesta-cerebro` y `sintesis-cerebro` (las corre el coordinador, con tareas fijas que crea el dueño).
- **Buscador:** indexa también las fuentes como `biblioteca` (.md, .txt; sin enlaces simbólicos, sin carpetas ocultas ni
  node_modules); marcas SUPERADA, ARCHIVO (`4-archivo`, `memory-archive`) y ENTRADA, que van después de lo vigente; búsqueda
  por significado opcional con Ollama local, combinada con las palabras por rango (RRF). Sin Ollama, sigue por palabras.
  Los vectores se calculan de a 400 trozos por corrida; el latido indexa cada 15 minutos.
- **Punteros antes de cada mensaje:** hook `UserPromptSubmit` → `eco buscar --pista`: hasta `pista_max` renglones
  `[cerebro] fecha · ruta · pedazo`. No indexa, tiene tope de tiempo y ante cualquier problema no imprime nada.
- **Permisos:** cada agente de área escribe en `cerebro/2-areas/<su nombre>/`; el coordinador, en todo el cerebro;
  `cerebro/sistema/kit` no lo escribe nadie; las fuentes se leen (todos) y no se escriben (nadie). `eco cerebro revisar` y
  `pendientes` los puede correr cualquiera; `marcar`, el coordinador.
- **Reglas y roles:** la regla de memoria explica los punteros y obliga a `eco buscar` antes de afirmar; los roles dicen quién
  escribe dónde en el cerebro.
- **Escaneo de credenciales:** suma tokens de Meta (`EAA…`), Google OAuth (`ya29.…`) y llaves de OpenAI (`sk-proj-…`).
- Pruebas: `pruebas/unitarias/test_v120.py` (24), incluido un Ollama falso en este equipo.

## 1.1.2 (17-nov-2026)
Mínima: que los agentes le puedan contestar al dueño.
- **`eco decir dueno "..."`** (y `--respuesta-a <id>`): el dueño no es un agente, así que el mensaje no se teclea en ningún
  panel. Queda en `registro/PARA-EL-DUENO.md` (fecha, agente remitente, id, respuesta-a) y en `registro/dueno-buzon.jsonl`;
  si `avisos.canal` es telegram, se manda también por el bot de avisos. Cuenta para el tope de mensajes por hora y queda en
  a2a.log como cualquier mensaje. Antes daba "no existe el agente dueno". El nombre de agente `dueno` queda reservado.
- **`eco dueno leer [--todo]` y `eco dueno visto <id>|todo`**: muestran los mensajes sin leer y los marcan como leídos. Solo
  el dueño (sin ECO_AGENTE) y el coordinador; la política los permite solo al coordinador.
- **Contador:** el latido deja "pendientes del dueño: N" en `registro/dueno-pendientes.txt` y en latido.json
  (`pendientes_dueno`). Opcional: `avisos.pendientes_publico` (ruta absoluta fuera de la raíz) recibe la misma línea con
  permisos 644, para que otro usuario del sistema la lea sin entrar a la raíz.
- `--respuesta-a` solo acepta un número.

## 1.1.1 (17-nov-2026)
Arreglos encontrados en la primera instalación real (Claude Code 2.1.326, usuario sin sesión gráfica):
- **Imports del CLAUDE.md:** el CLAUDE.md de cada agente importa con @ las plantillas de rol de `<raíz>/kit/plantillas`; Claude
  Code pide aprobar esos imports y la sesión quedaba detenida en esa pantalla. `sembrar_confianza` los pre-aprueba
  (`hasClaudeMdExternalIncludesApproved` y `...WarningShown` por carpeta de agente).
- **`--continue` sin conversación:** si una sesión abrió pero nunca llegó a conversar, el kit la reabría con `--continue` y
  Claude salía ("No conversation found to continue"). Ahora solo se usa si hay una conversación guardada.
- **`eco probar`:** la comprobación 16 (avisos) da NO APLICA con `avisos.canal: "ninguno"`, y la 19 (política) elige como caso
  "pide" un intérprete que el agente no tenga ampliado por `permisos_extra` (y lo omite para el admin).
- **`sesion.abrir` exige la marca de arranque** (si `arranque.marca` está configurada): no abre ninguna sesión sin ella.
- **PLAN.md:** la tabla de agentes muestra admin y MCP propios; el texto de cupo dice si la llave es compartida; el párrafo de
  cuentas y credenciales es neutro (ya no afirma quién guarda las llaves). Al pedir credenciales, el ejemplo ya no nombra el
  bot de avisos y se menciona `--stdin`.

## 1.1.0 (17-nov-2026)
Todo es opcional y configurable por instalación: sin los campos nuevos, el kit se comporta igual que 1.0.0 (pruebas de
compatibilidad en `pruebas/unitarias/test_v110.py`). Pensada para una Mac de cliente con un usuario propio sin sesión gráfica.
- **Agente admin** (`agentes[].admin: true`, a lo sumo uno, nunca el auditor): la política le permite todo dentro del usuario
  (credenciales/, perfiles, `eco instalar`, `eco sesion`, intérpretes, tmux, launchctl) y su perfil va sin negaciones.
  Web permitida salvo `agentes[].admin_web: false` (entonces va como pedido al dueño, o por `permisos_extra`).
- **MCP propios** (`agentes[].mcp_propios: true`): el agente suma sus MCP en el `.mcp.json` de su carpeta; el perfil lleva
  `enableAllProjectMcpServers` y sus herramientas `mcp__*` no piden permiso. Sin canal, la sesión ya no fuerza
  `--strict-mcp-config` vacío. Las skills propias ya se podían escribir en `<carpeta del agente>/.claude/skills` (ahora con prueba).
- **Arranque en modo sistema** (`arranque.modo: "sistema"`, `arranque.usuario`, `arranque.log`): para un usuario que nunca inicia
  sesión gráfica. El latido corre como LaunchDaemon de root con `UserName`. El kit NO instala ni carga ese plist (corre sin root):
  deja una referencia en `<raíz>/arranque/`, el instalador se detiene con "SIGUE ROOT" y `eco probar` exige que la tarea cargada
  corra con ese usuario y que el log esté fuera de la raíz. La desinstalación avisa que el retiro lo hace root.
- **Marca de arranque** (`arranque.marca`, `arranque.marca_max_min`, por defecto 3): sin una marca reciente (la deja root cuando
  el filtro de red está cargado), el latido no abre sesiones.
- **Credencial por stdin:** `eco credencial poner <agente> modelo|bot --stdin` (y `poner avisos --stdin`) lee una línea de una
  tubería; se niega dentro de la sesión de un agente (ECO_AGENTE). El hook sigue prohibiendo `eco credencial` a los agentes.
  Sin `--stdin`, sigue exigiendo la terminal del dueño.
- **Llave compartida** (`llave_compartida: true`, por defecto false): una misma llave del modelo para todos los agentes
  (decisión del dueño). La verificación de credenciales y `eco probar` la muestran como AVISO ("compartida"), no como falla;
  revocarla corta a todos. Los tokens de bot repetidos siguen siendo falla.
- **Datos de tipo `servicio`** (una API externa con su credencial en `credencial_en`, por ejemplo Azure DevOps): la comprobación
  de solo lectura lo deja como punto a revisar a mano.
- **Avisos sin bot** (`avisos.canal: "ninguno"`, por defecto "telegram"): la instalación no exige el token del bot de avisos y
  los avisos quedan en `registro/SIN-ENTREGAR.md` (y como notificación local, si hay sesión gráfica). Sin bot no llegan los
  `aprobar`/`rechazar` del dueño: lo reservado al dueño queda pendiente. Si además ningún agente tiene bot, el dueño no
  necesita `telegram_id` (0 o ausente).
- **Entorno fijo para Claude Code** (`claude_entorno`, por ejemplo `{"DISABLE_UPDATES": "1"}`): variables que se suman al entorno
  de cada sesión. No puede pisar HOME, PATH, CLAUDE_CONFIG_DIR, las ECO_* ni la variable de la llave.
- **Desinstalar** avisa si el usuario tiene un crontab o LaunchAgents que pudo dejar un agente.
- La prueba de punta a punta arma sus paquetes de actualización con versiones relativas a VERSION (antes, fijas en 1.0.x:
  con 1.1.0 dejaban de ser "nuevas" y fallaban 4 pasos).
- Respaldo antes del cambio: `kit-ecosistema-empresa.respaldo-20261117-antes-v1.1.tar.gz` (sha256 78c3f2d7…58b2).

## 1.0.0
- Primera versión: destino Mac, sesiones vivas, de 1 a 6 agentes.
