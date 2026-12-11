# API local del núcleo (fase 3)

Contrato de PLAN 2.4. Las formas coinciden con `app/src/api/esquemas.ts`, el lado de la ventana hecho en la fase 2. El código está en `eco_kit/servicio/`: `servidor.py`, `rutas.py`, `datos.py`, `validar.py`, `llave_dueno.py` y `eventos.py`.


## Modo web (NexOS, pedido 5)
- `eco servicio correr --interfaz <carpeta de la interfaz compilada> [--inactivo-min N]` sirve la interfaz en el mismo puerto. `GET /abrir?pase=<pase>` cambia un pase de `eco servicio pase [--ruta /equipo/<agente>]` (un solo uso, 30 s) por una cookie de sesión HttpOnly con SameSite=Strict, y redirige a `/#<ruta>`.
- Paleta: `--tema <archivo.css>` (junto con `--interfaz`) sirve esa hoja en `/tema.css` después de la de la app. Redefine los tokens de `app/src/diseno/tokens.css`, por ejemplo `--acento` y `--fondo`.
- Pedido 8: `GET /v1/agentes/{n}/borrador` devuelve el borrador más reciente que dejó un agente para ese nombre (`{propuesta, tipo, agente, cambios, creada}`), o 404. Lo confirma el dueño con `POST /v1/plan {propuesta}`, o lo ajusta en la ficha. Eventos nuevos en `/v1/eventos`: `agente.creado`, `agente.cambiado`, `borrador.listo` y `permisos.ampliados`.
- Con esa cookie, toda la API responde como con `Authorization: Bearer <llave del dueño>`. Un pedido que no es GET necesita `Origin` igual al del servicio. La llave nunca va en la URL ni en la página.

## Índice
1. [Cómo se conecta](#1-cómo-se-conecta)
2. [Comprobaciones comunes y errores](#2-comprobaciones-comunes-y-errores)
3. [Listados](#3-listados)
4. [Estado y motores](#4-estado-y-motores): `GET /v1/estado` · `GET /v1/motores` · `POST /v1/motores/{m}/instalar` · `POST /v1/motores/{m}/sesion`
5. [Equipo y ficha](#5-equipo-y-ficha): `GET /v1/equipo` · `GET /v1/agentes` · `GET /v1/agentes/{n}/ficha` · `PUT /v1/agentes/{n}/ficha` · `POST /v1/agentes` · `POST /v1/agentes/{n}/accion` · `GET /v1/agentes/{n}/permisos` · `GET /v1/agentes/{n}/personas` · `GET /v1/papelera`
6. [Planes](#6-planes): `GET /v1/plan` · `POST /v1/plan` · `POST /v1/plan/aprobar` · `POST /v1/plan/aplicar` · `POST /v1/plan/deshacer`
7. [Aprobaciones](#7-aprobaciones): `GET /v1/aprobaciones` · `POST /v1/aprobaciones/{id}`
8. [Tareas](#8-tareas): `GET /v1/tareas` · `POST /v1/tareas` · `POST /v1/tareas/{id}`
9. [Actividad](#9-actividad): `GET /v1/actividad`
10. [Memoria](#10-memoria): `GET /v1/memoria/notas` · `GET /v1/memoria/notas/{id}` · `PUT /v1/memoria/notas/{id}` · `DELETE /v1/memoria/notas/{id}`
11. [Herramientas](#11-herramientas): `GET /v1/herramientas`
12. [Cuentas y credenciales](#12-cuentas-y-credenciales): `GET /v1/cuentas` · `POST /v1/cuentas` · `DELETE /v1/cuentas/{id}` · `GET /v1/cuentas/{id}/cupo` · `PUT /v1/cuentas/{id}` · `PUT /v1/cupo` · `GET /v1/agentes/{n}/cuenta` · `POST /v1/credenciales`
13. [Telegram](#13-telegram): `POST /v1/telegram/detectar`
14. [Eventos (SSE)](#14-eventos-sse): `GET /v1/eventos`
15. [Solo en modo de prueba](#15-solo-en-modo-de-prueba): `POST /v1/prueba/decir`
16. [Nivel de permisos: el mapeo sobre la política del kit](#16-nivel-de-permisos)
17. [Llave del dueño](#17-llave-del-dueño)
19. [Fase 8: Codex, servidor MCP "eco" y puente de Telegram](#19-fase-8) (sin rutas HTTP nuevas)
20. [Fase 9: la app empaquetada, exportar e importar equipo](#20-fase-9): `POST /v1/equipo/exportar` · `POST /v1/equipo/importar`

## 1. Cómo se conecta
- **Dirección.** El servicio escucha solo en `http://127.0.0.1:<puerto>`, con un puerto libre elegido al azar.
- **Arranque.** Lo arranca `eco servicio correr` (en la fase 9, el LaunchAgent). El puerto queda en `<raíz>/servicio.json` (600): `{"puerto", "host", "pid", "desde", "version"}`.
- **Llave.** Cada pedido lleva `Authorization: Bearer <llave del dueño>`. La llave nunca va en la URL.
- **Cuerpos.** Van en `Content-Type: application/json`. Respuesta siempre JSON, salvo `/v1/eventos`.
- **Origen.** Se acepta el de la app: `tauri://localhost`, `http://tauri.localhost` y `https://tauri.localhost`. Con `ECO_ORIGEN_DEV` se suma el de Vite. Un pedido sin `Origin` (curl, node o el propio núcleo) entra si la llave es buena.
- **Preflight.** `OPTIONS` desde un origen permitido responde 204, sin llave y sin datos.

## 2. Comprobaciones comunes y errores
Se aplican en este orden, igual para todas las rutas (E2):

| Código | Cuándo | Cuerpo |
|---|---|---|
| 503 | Más de 16 pedidos a la vez, o más de 8 suscriptores de eventos (E14) | `{"error": ...}` |
| 403 | `Host` distinto de `127.0.0.1:<puerto>` o `localhost:<puerto>`; `Origin` ajeno | `{"error": "host ajeno" \| "origen ajeno"}` |
| 401 | Sin llave, o con una llave que no es la del dueño | `{"error": "falta la llave del dueño o no es la suya"}` |
| 413 | Cuerpo de más de 256 KB, o `Transfer-Encoding` | `{"error": ...}` |
| 404 / 405 | Ruta desconocida o método no permitido (siempre después del 401: sin llave nunca se sabe qué rutas existen) | `{"error": ...}` |
| 415 | Cuerpo que no es `application/json` | `{"error": ...}` |
| 422 | Cuerpo o consulta que no cumple el esquema: campos de más, tipos, largos o formatos | `{"error": "cuerpo.<campo>: ..."}`; nunca repite el valor recibido |
| 409 | La acción choca con el estado: plan cambiado, aprobación de un plan viejo, quitar al coordinador | `{"error": ...}` |
| 501 | La ruta existe pero llega en otra fase | `{"error": ...}` |

Cada rechazo (403, 401, 413 y otros) queda en `registro/servicio.log`, con método, ruta, motivo y dirección. Nunca guarda cabeceras ni cuerpo.

## 3. Listados
Todas las rutas de lista usan una sola función, `validar.listar`.
- **Consulta:** `pagina` (1 a 100000), `por_pagina` (10, 25, 50 o 100; 25 por defecto), `buscar` (texto, sin distinguir tildes ni mayúsculas; todas las palabras), `orden=<campo>:asc|desc` y los filtros propios de cada ruta. Un parámetro que no es de la ruta da 422.
- **Respuesta:** `{"items": [...], "total": N, "pagina": P, "por_pagina": 25, "conteos": {campo: {valor: n}}}`. `conteos` da la cantidad por valor de cada filtro, con la búsqueda y los otros filtros aplicados.

## 4. Estado y motores
### `GET /v1/estado`
- **Salida:** `{"version": "0.3.0", "raiz": "...", "salud": "ok"|"detenido"|"sin-motor"|"actualizando", "detenidos": N}`.
- `detenidos`: los agentes que deben estar despiertos y no tienen sesión.

### `GET /v1/motores`
- **Salida:** `[{"id": "claude", "instalado": true, "version": "2.1.329 (Claude Code)", "ruta": "...", "firma_ok": true, "sesion": "sin-sesion"|"suscripcion"|"clave"}]`.
- El binario se corre con la carpeta de configuración del equipo y sin actualizador. Nunca usa la del usuario.
- **`?todos=1` (NexOS 10g):** suma los motores que por ahora solo generan su configuración (`antigravity`, `local`). Cada elemento trae además `"alcance": "app"|"generar"`. Sin el parámetro, la salida es la de siempre, sin `alcance`: la ventana de hoy valida `id` con `claude`|`codex`. 422 con cualquier otro parámetro.

### `POST /v1/motores/{m}/instalar` (fase 5)
- **Entrada:** `{"version": "X.Y.Z"}`, opcional (por defecto la fijada en el adaptador, `INST_VERSION`).
- **Qué hace:** corre en un hilo `motores/instalar.py`: manifest y binario desde el origen oficial fijo, a `instalador/descargas/` (700); sha256 y firma ANTES de ejecutar nada (THREAT-MODEL, "Instalar el motor"); `<binario> install <versión>`; borra la descarga. Publica `motor.instalar` con `{etapa}` en los eventos.
- **Salida:** 202, `{"etapa": "descargando", "error": null, "version"}`.
- **Errores:** 404 si el motor es desconocido. 501 si el adaptador no trae instalador (`codex` hasta la fase 8).
- **Modo de prueba:** con `pruebas.instalar_motor` = `"ok"`, `"sin-internet"` o `"firma"`, recorre las etapas sin bajar ni ejecutar nada.

### `GET /v1/motores/{m}/instalar` (fase 5)
- **Salida:** `{"etapa": "quieto"|"descargando"|"firma"|"instalando"|"listo"|"error", "error": null|"sin-internet"|"firma"|"instalacion", "version"}`. La ventana lo consulta mientras la etapa está en curso.

### `POST /v1/motores/{m}/sesion` (fase 5)
- **Entrada:** `{}`.
- **Qué hace:** lanza `<binario> auth login` en una seudoterminal, con la carpeta de configuración de la cuenta (`<raíz>/claude-cuentas/principal/`, 700; PLAN 2.8), nunca la común ni la del usuario. El motor abre el navegador. Lo que imprime se descarta.
- **Salida:** 202, `{"sesion": "sin-sesion"|"suscripcion"|"clave", "esperando": bool, "error": bool}`.

- **NexOS 10g, motor con inicio propio por dispositivo (Codex):** entrada `{"cuenta"?: "<id>"}` (por defecto `principal`). Lanza `codex login --device-auth` con `CODEX_HOME=<raíz>/codex-cuentas/<id>/` (700) y responde 202 con `{"sesion", "esperando", "url", "codigo", "error"}`. `url` y `codigo` son el enlace oficial y el código de un solo uso que la persona escribe en el navegador; vencen a los 15 minutos. El núcleo no los guarda ni los registra, y el token lo guarda el motor en la carpeta de la cuenta. Si ya hay un login abierto para esa cuenta, devuelve el mismo código sin lanzar otro.

### `GET /v1/motores/{m}/sesion` (fase 5)
- **NexOS 10g, Codex:** `?cuenta=<id>`; la misma forma de arriba. `esperando` pasa a `false` cuando `codex login status` dice que hay sesión (`sesion: "suscripcion"`), o cuando el login terminó sin sesión (`error: true`; por ejemplo, venció el código).
- **Salida:** la misma forma. Consulta `auth status` (loggedIn) en la carpeta de la cuenta; cuando hay sesión, cierra el proceso del login. La app nunca lee ni copia el token.

### `POST /v1/motores/{m}/sesion/codigo` (fase 5)
- **Entrada:** `{"codigo": "<6 a 200 caracteres [A-Za-z0-9#_-]>"}`: el código que el motor pide con "Paste code here if prompted".
- **Qué hace:** lo escribe en la terminal del login y espera hasta 20 s. No lo guarda ni lo registra.
- **Salida:** 200 con el estado. **Errores:** 409 si no hay un login abierto; 422 si el código tiene mal formato o no inició la sesión.

## 5. Equipo y ficha
### `GET /v1/equipo`
Alimenta el mapa.
- **Salida:** `{"agentes": [AgenteEquipo], "despiertos_max": 4, "despiertos": 2, "cerebro": {"notas": 412, "semantico": false}}`.
- **AgenteEquipo:** `{nombre, nombre_visible, rol: "coordinador"|"area"|"revisor", funcion, motor, estado, siempre_despierto, canal: {tipo, via}, herramientas: [ids], enlaces: [{a, mensajes_hoy, ultimo}], cerebro: {busco_hoy, anoto_hoy}, ultima_vez, en_respaldo}`.
- **ultima_vez:** la última actividad de su sesión o, si duerme, la fecha de su último handoff. **en_respaldo:** siempre `false` hasta la fase 8b.
- **A pedido (`ECO_SESIONES=apedido`, NexOS; ecosistema isla y app, fase 1):** suma `"modo": "apedido"` y `"resumen": {total, "pide-permiso", "sin-conexion", trabajando, esperando, listo, pausa}` (cuántos hay en cada estado, para el encabezado). El estado de cada agente, en este orden: `pausa`; `pide-permiso` (un pedido suyo abierto en `registro/permisos.json` o una tarjeta de la isla en `esperando_ok` del archivo del panel); `trabajando` (turno en curso); `sin-conexion` (el panel informa que la conexión elegida no anda); `esperando` (mensajes en su cola); `listo`. Nunca `dormido`. Sin el archivo del panel no se sabe si la conexión anda y se da por buena. Fuera del modo a pedido la salida no cambia.

### `GET /v1/agentes`
- **Salida:** listado (sección 3) de AgenteEquipo.
- **Filtros:** `estado` y `rol`. **Orden:** `nombre_visible` y `estado`. **Búsqueda:** sobre nombre, nombre visible y función.

### `GET /v1/agentes/{n}/permisos`
- **Salida:** listado de `{id, permiso, desde, quien}`. Son los de `permisos_extra` (quien "Dueño") y los que el coordinador dejó para siempre en `permisos-ampliados/<n>.json` (quien "Coordinador").

### `GET /v1/agentes/{n}/personas`
- **Salida:** listado de `{id: <id numérico de Telegram>, nombre}`: quién puede escribirle (E10). El coordinador incluye siempre al dueño.

### `GET /v1/papelera`
- **Salida:** `[{nombre, nombre_visible, cuando}]`: los agentes quitados hace menos de 30 días. Se recuperan con `POST /v1/agentes/{n}/accion {"accion": "recuperar"}`.
- **estado:** `trabajando`, `esperando`, `pide-permiso`, `dormido`, `pausa`, `sin-cupo` o `detenido`; a pedido, también `listo` y `sin-conexion` (y nunca `dormido`).
- **enlaces:** los pares que se hablaron en las últimas 24 h, sacados de `registro/a2a.log`.
- **cerebro.busco_hoy:** los punteros que dio el buscador hoy (`registro/pistas.jsonl`). **anoto_hoy:** las notas de su memoria o de su área del cerebro que tocó hoy.

### `GET /v1/agentes/{n}/ficha`
- **Salida:** la `Ficha` de la ventana más `memoria`, con las cinco fuentes de DISENO 4.3:
```json
{"nombre": "ventas",
 "identidad": {"nombre_visible": "Ventas", "foto": null, "tono": "cercano", "presentacion": ""},
 "rol": {"tipo": "area", "funcion": "...", "reglas": [], "respaldo": []},
 "herramientas": ["carpeta", "internet", "memoria-empresa", "a2a", "tareas", "base-datos"],
 "nivel": "lee-pide", "permisos_extra": [], "canal": {"tipo": "telegram", "via": "oficial", "permitidos": [100000002]},
 "memoria": {
   "indice": {"lineas": 3, "tope": 200, "muestra": ["..."]},
   "memorias": {"notas": 1, "muestra": ["cliente_acme.md"]},
   "cerebro": {"notas": 12},
   "handoff": {"existe": true, "fecha": "2026-11-27T06:10:00-04:00", "problemas": [], "texto": "..."},
   "consulto": {"hoy": 1, "ultimos": [{"hora": "...", "mensaje": "¿qué precio tiene Acme?", "punteros": ["cerebro/..."]}]}}}
```
- **Errores:** 404 si el agente no existe.

### `PUT /v1/agentes/{n}/ficha`
Propone cambios a la ficha. El cambio entra a un plan.
- **Entrada:** cualquier subconjunto de `{"identidad": {nombre_visible, foto, tono, presentacion}, "rol": {tipo, funcion, reglas, respaldo}, "herramientas": [ids], "escritura": [ids de Datos de la empresa], "nivel": "solo-lee"|"lee-pide"|"libre-carpeta", "canal": {"via": "oficial"|"puente"}, "motor": "claude"|"codex"}`.
  - **`motor` (fase 8):** cambiar de motor va por el plan de siempre. El agente conserva su rol y su memoria (`memoria_comun`), el plan genera las instrucciones del motor nuevo (`CLAUDE.md` o `AGENTS.md`) y, al despertar en el motor nuevo, su handoff es el primer mensaje.
- **Salida:** 202, `{"propuesta": "pr-<12 hex>", "plan": Plan}`.
- **Qué hace:** escribe la propuesta en `config.json` (versión 2) y guarda la configuración anterior en `registro/config-anteriores/`. Después recalcula el plan del kit. Para que se aplique hay que aprobar (6) y aplicar.
- **Errores:** 404 si el agente no existe. 422 si la propuesta deja una configuración inválida (con `detalle`).

### `POST /v1/agentes`
Crea un agente desde un borrador.
- **Entrada:** `{"nombre", "rol": {...}, ...ficha}`; obligatorios `nombre` y `rol`.
- **Valores con que nace:** nivel "pide" (E4: "Lee y pide permiso para cambiar") y sin canal.
- **Salida:** 202, `{propuesta, plan}`.

### `POST /v1/agentes/{n}/accion`
- **Entrada:** `{"accion": "duplicar"|"pausar"|"reanudar"|"quitar"|"recuperar", "nombre": "<nuevo>"}`. El nombre solo hace falta para duplicar.
- **Salida:** 202, `{propuesta, plan}`.
- **Qué hace cada una:**
  - **duplicar:** copia rol, reglas, herramientas y permisos. No copia el canal ni la memoria.
  - **quitar:** deja la ficha en `servicio/papelera/<n>.json` por 30 días. El plan mueve su carpeta a `agentes/.retirados/` y la memoria no se borra.
  - **recuperar:** la trae de vuelta.
- **Errores:** 409 si se intenta pausar o quitar al coordinador.

## 6. Planes
- **Plan:** `{"huella": "<64 hex>", "aprobado": bool, "acciones": [{id, paso, tipo, que}], "texto": "PLAN.md"}`.
- **`GET /v1/plan`:** el plan vigente. 404 si no hay.
- **`POST /v1/plan`:** recibe `{"propuesta": "pr-..."}` y aplica una propuesta pendiente. Responde 201 con `{propuesta, plan}`.
- **`POST /v1/plan/aprobar`:** recibe `{"huella": "<64 hex>"}`.
  - **Primer plan del asistente (fase 9):** si el plan aprobado es el primero del asistente (sin `config.json` antes), el núcleo escribe `AUTORIZACION.md` por el dueño, con la fecha y la huella del plan, después de validar su llave. Si ya existe, no la toca. Sin ese archivo, `/v1/plan/aplicar` da 409.
  - Aprueba el plan con la llave del dueño: es el segundo camino de `eco instalar aprobar` (`principal.aprobar_con_llave`).
  - La huella tiene que ser la del plan vigente: el dueño aprueba lo que vio. Si no, 409.
  - Deja `plan.aprobado` con `"via": "llave del dueño (app)"`.
  - Un proceso sin la llave (un agente) recibe 401 y queda en el registro.
- **`POST /v1/plan/aplicar`:** recibe `{}`. Aplica el plan aprobado con el mecanismo del kit y publica `plan.avance`. Responde `{"aplicado": true, "salida": [...]}`. Si falta la aprobación o la autorización, 409.
- **`POST /v1/plan/deshacer`:** recibe `{}`. Deshace el último paso con `eco instalar deshacer`. Responde `{"deshecho": true, "salida": [...]}`.

## 7. Aprobaciones
### `GET /v1/aprobaciones`
Pedidos de permiso de `registro/permisos.json`.
- **Filtros:** `estado`, `agente` y `tipo`. **Orden:** `n`, `cuando`, `agente` y `estado`; por defecto `n:desc`. **Búsqueda:** sobre quiere, porque, accion, agente e id.
- **Item:** `{id: "P-n", n, agente, tipo: "permiso", quiere, porque, accion, irreversible, estado: "pendiente"|"aprobada"|"rechazada", cuando}`.
- **Ejemplo:** `GET /v1/aprobaciones?por_pagina=25&pagina=2&buscar=facturacion` con 1.000 pedidos da `total` 100 en 17,7 ms.

### `POST /v1/aprobaciones/{id}`
- **Entrada:** `{"decision": "una-vez"|"siempre"|"no"|"aprobar", "motivo": "...", "ficha": {...}}`. `aprobar` y `ficha` son para las propuestas.
- **Qué hace (fase 7):**
  - pedido de permiso: `permisos.resolver(..., quien="dueno_app")`. "siempre" desde la app vale siempre (se anota en `permisos-ampliados/`); en lo irreversible (`comun/irreversibles.py`, E15) responde 422;
  - propuesta de agente: `aprobar` arma el plan de crear (202 `{propuesta, plan}`, como `POST /v1/agentes`), con la `ficha` corregida si viene;
  - propuesta de habilidad: `aprobar` la instala en la carpeta de skills del agente y anota su sha256;
  - `no` las rechaza.
- **Salida:** `{id, estado: "aprobada"|"rechazada", ya_resuelta, por: "app"|"telegram"|"terminal"}`. Si ya estaba resuelto (por ejemplo, por Telegram), no se aplica otra vez y responde 200 con `ya_resuelta: true`.
- **Errores:** 404 si no existe; 422 si la decisión no corresponde al tipo, o si es "siempre" en lo irreversible.
- **Item del listado (fase 7):** suma `tipo: "propuesta-agente"|"propuesta-habilidad"` con `ficha` o `habilidad: {nombre, texto}`. El filtro `tipo=propuesta` junta las dos. Todos los listados aceptan `fecha` (hoy|7|30).

## 8. Tareas
- **`GET /v1/tareas`:** tareas fijas.
  - **Filtros:** `estado` (fija o parada) y `agente`. **Orden:** `n`, `desde`, `agente` y `titulo`.
  - **Item:** `{id: "T-n", n, titulo, agente, estado, desde, repetir}`.
- **`POST /v1/tareas`:** recibe `{"agente", "cron": "m h d M s", "texto", "hasta": "AAAA-MM-DD"}`. Responde 201 con la tarea. 422 si el cron no es válido.
- **`POST /v1/tareas/{id}`:** recibe `{"accion": "parar"|"reanudar"|"reasignar"|"borrar", "agente"}`; reasignar necesita `agente`. Responde `{id, accion}`.

## 9. Actividad
- **`GET /v1/actividad`:** el registro a2a.
- **Filtros:** `de`, `para` y `tipo`. **Orden:** `hora` y `de`.
- **Item:** `{id: "A-n", hora, de, para, tipo: "mensaje", resumen}`.

## 10. Memoria
### `GET /v1/memoria/notas`
Cerebro y memoria de cada agente.
- **Filtros:** `fuente` (indice, memorias, cerebro, handoff o consulto), `agente`, `carpeta`, `tema` y `origen`.
  - `fuente=consulto&agente=<n>` devuelve las notas que el buscador le acercó a ese agente.
- **Orden:** `fecha`, `titulo` y `quien`.
- **Item:** `{id: "N-n", n, titulo, carpeta, tema, quien, agente, fuente, origen, fecha, tipo?, reemplazada?, vino: {quien, desde: "conversacion"|"archivo", ref}}`. El `id` es estable: `registro/ids-notas.json`.
- **tipo:** sale del frontmatter (persona, proyecto, forma o referencia). **reemplazada:** cuando la nota trae `superada_por`.

### `GET /v1/memoria/notas/{id}`
- **Salida:** la nota con `texto`.

### `PUT /v1/memoria/notas/{id}`
- **Entrada:** `{"texto"}`.
- **Qué hace:** es una acción del dueño; es la única forma, además del propio agente, de escribir en una memoria. Si el texto trae algo con forma de credencial, responde 422.

### `DELETE /v1/memoria/notas/{id}`
- **Qué hace:** "Olvidar". La nota va a `<raíz>/papelera/<fecha>/` por 30 días.
- **Salida:** `{id, papelera, vence_dias: 30}`.
- **Errores:** el índice y el handoff no se olvidan; dan 409.

**Regla:** nada automático (ni el servicio, ni el vigía de eventos, ni el latido) escribe en `memoria/` de un agente. Lo prueba `test_servicio.NadaEscribeMemoria`.

### Fase 7: memoria, búsqueda por significado y ajustes
- **`GET /v1/memoria/notas`** suma `vista` (`empresa`: el cerebro común; `agente`: memorias de cada agente) y, con `buscar`, `busqueda: {modo_usado, motivo?}`. Si la búsqueda por significado está encendida y Ollama no responde: `modo_usado: "palabras"` y el motivo.
- **`GET /v1/memoria/papelera`:** listado de notas olvidadas `{id, titulo, cuando, vence}` (30 días). **`POST /v1/memoria/papelera/{id}/recuperar`** la devuelve a su lugar (409 si ya hay otra ahí).
- **`GET /v1/memoria/significado`:** `{activo, instalado, disponible, tamano_mb: 621, modelo: "embeddinggemma"}`. **`POST`** `{activar}` responde 202 `{propuesta, plan}`: encender o apagar es un cambio de `cerebro.semantico`, que aprueba el dueño. Instalar Ollama y el modelo con sus instaladores oficiales todavía no está.
- **`GET /v1/ajustes`:** `{conversaciones_en_buscador, despiertos_max}`. **`PUT`** `{conversaciones_en_buscador}`.
- **Órdenes de eco nuevas:** `eco agente proponer --ficha <json>` (coordinador), `eco skill proponer --nombre <id> --archivo <SKILL.md> [--para <agente>]`, `eco skill verificar` y `eco supervisor revisar`.

## 11. Herramientas
### `GET /v1/herramientas`
- **Salida:** `[{id, grupo: "basicas"|"trabajo"|"datos", nombre, disponible, motivo, que, que_permite, solo_lectura, lee?}]` (`herramientas/catalogo.json`).
- **Las 6 propias de DISENO 7.3.**
- **Las 5 de trabajo de S12:**
  - `calendario` (Google Calendar) y `planillas` (Google Sheets): disponibles. Encenderlas todavía no habilita nada: la conexión real llega con el MCP de la fase 8.
  - `correo` (Gmail), `outlook` y `excel`: `disponible: false`, con su motivo. Encenderlas en una ficha da 422.
- Una herramienta apagada en la ficha restringe: WebFetch y WebSearch, SendMessage y ListAgents, Cron y `eco decir`, `eco buscar` y `eco tarea` pasan a "pide al dueño". Nunca amplía lo que el nivel o la política ya niegan.

## 12. Cuentas y credenciales
- **Conexiones "de este equipo" (ecosistema isla y app, fase 2; solo lectura):** si existe `<raíz>/panel/conexiones.json` (lo escribe el panel de la isla de NexOS; el núcleo nunca lo escribe), `GET /v1/cuentas` suma sus conexiones después de las cuentas propias, y cada cuenta propia trae `origen: "propia"`. Cada una: `{id: "<origen>-<id>", tipo: "equipo"|"local"|"servidor", etiqueta, motor, origen: "equipo"|"incluida"|"servidor", estado: "lista"|"preparando"|"sin-sesion"|"sin-cupo"|"detenida"|"error", avance? (0-100, solo con "preparando": el modelo local se baja en el primer arranque; cuenta como sin conexión), modelo, papel, elegida, en_uso, agentes, suscripcion: false, solo_lectura: true}`, sin `cupo` (lo que el núcleo no mide no se inventa). `agentes`: a pedido, la elegida la usan todos ("Igual que Nexo"). Esas ids no existen para `DELETE`/`PUT /v1/cuentas/{id}` ni para `/cupo` (404): se cambian desde la isla.
  - **`GET /v1/conexiones`:** las mismas, en listado (sección 3). **Filtros:** `origen`, `estado` y `motor`. **Orden:** `etiqueta`, `estado` y `origen`. **Búsqueda:** etiqueta, modelo y motor. Sin el archivo: listado vacío.
  - **Formato del archivo (versión 1):** `{"version": 1, "elegida": "<id>", "conexiones": [{"id", "motor", "origen", "etiqueta"?, "modelo"?, "estado"}], "esperando_ok": ["<agente>"]}`. `id`: `[a-z0-9][a-z0-9-]{0,30}`. `motor`: un motor del núcleo (`motores/`) o `servidor`. `origen`: `incluida` solo con el motor local; `servidor` solo con `servidor`; `equipo` con los demás. `etiqueta` hasta 40 y `modelo` hasta 80, sin `://`, `@`, `/`, `\` ni caracteres de control. Hasta 20 conexiones y 64 KB. Una clave desconocida en el archivo o otra versión lo invalida entero; en una conexión, descarta esa conexión. Se ignora entero si es un enlace o si cualquiera puede escribirlo. Los problemas van a `registro/conexiones.log`. Detalle en `eco_kit/comun/conexiones.py`.
  - **En el modo de un usuario por agente:** `eco permisos aplicar --modo usuarios` deja `panel/` del dueño, con el grupo del núcleo, 2750/0640: lo escribe el panel, lo lee el núcleo y los agentes no entran.
- **`GET /v1/cuentas`:** `[{id, tipo: "plan-claude"|"clave-anthropic"|"chatgpt"|"clave-openai"|"local", etiqueta, motor, suscripcion, papel: "principal"|"respaldo", en_uso, agentes: [<los que corren con ella ahora>], cupo}]`. Nunca trae la credencial. No pagina: son 10 cuentas o menos (razón en la pantalla de app-maqueta); "Ver todos" los cambios va a Actividad, que sí pagina.
  - **`cupo` (fase 8b):** `{medido, estimado, agotada, pct, ventanas: {five_hour?, seven_day?: {pct, renueva}}, renueva}`. `pct` es el máximo de las ventanas vigentes y `renueva`, la hora en que baja (ISO).
    - **Suscripción de Claude:** sale de lo que Claude Code le pasa a la línea de estado (`rate_limits`), que `eco cupo linea` deja en `registro/cupo/<cuenta>.json`. Antes de la primera respuesta del motor no hay lectura (`medido: false`, `pct: null`). Una ventana cuyo `resets_at` pasó cuenta como renovada (0 %).
    - **ChatGPT en Codex:** sin lectura (S14 sin confirmar): `medido: false` y `pct: null`. Cuando un turno falla por cupo, `agotada: true` (y `pct: 100`) hasta la hora del error o, sin hora, una hora (se vuelve a probar).
    - **Clave de API:** `estimado: true`, `gasto` y `tope` solo si la cuenta tiene `precio_por_millon` y `tope_mensual` (los pone el usuario). Sin eso, sin lectura.
    - Nunca se inventa un número: sin lectura, la ventana no muestra barra.
- **`POST /v1/cuentas`:** recibe `{"id", "tipo", "etiqueta"}` y responde 202 con `{propuesta, plan}`.
- **`DELETE /v1/cuentas/{id}`:** responde 202 con `{propuesta, plan}`. Fase 8b: el plan la saca de `cuentas[]` y del orden de respaldo de cada agente (sus agentes pasan a la siguiente); 422 si es la única cuenta del orden de un agente. Al aplicarse el plan, el latido borra su entrada del llavero (o su archivo 600) y su registro de cupo (E19).
- **`GET /v1/cuentas/{id}/cupo`:** el `cupo` de arriba más `id`, `umbral` y `automatico`. 404 si no existe la cuenta.
- **`PUT /v1/cuentas/{id}` (fase 8b):** `{"etiqueta"?: texto 1..40, "principal"?: true}` (Renombrar y Hacer principal). 202 con `{propuesta, plan}`; 404 si no existe; 422 sin ninguno de los dos.
  - **Principal:** la cuenta pasa a ser la primera de `cuentas[]` (la que se propone para un agente nuevo y la que `GET /v1/cuentas` marca con `papel: "principal"`) y, en el orden de cada agente que ya la tiene, su plan A (con el modelo que ya tenía). A los agentes que no la tienen no se les agrega.
- **`PUT /v1/cupo` (fase 8b):** `{"umbral"?: 50..100, "automatico"?: true|false}`, al menos uno. Umbral 90 por defecto. `automatico: false` es "Cambio automático: Apagado": ningún agente cambia de cuenta solo; si la cuenta que usa se agota de verdad (100 % o un turno que falló por cupo), queda Sin cupo y se avisa una vez. Los avisos del 80 y del 90 % siguen. Es un cambio de configuración: 202 con `{propuesta, plan}`; 422 fuera de rango o vacío. `GET /v1/cuentas/{id}/cupo` trae `umbral` y `automatico`.
- **`GET /v1/agentes/{n}/cuenta` (fase 8b):** `{agente, cuenta, modelo, motor, principal, orden: [{cuenta, modelo}], desde, motivo, vuelve, sin_cupo, sin_cupo_vuelve}`. `cuenta` es con la que corre ahora; `motor`, el de esa cuenta (puede ser el otro motor: plan B de PLAN 2.8); `vuelve`, cuándo se espera volver a la principal.
- **Cambio de cuenta (fase 8b, sin ruta propia):** lo hace el latido entre turnos (nunca a mitad de uno). Cada cambio y cada vuelta quedan en `GET /v1/actividad` con `tipo: "cambio-cuenta"` (filtro `?tipo=cambio-cuenta`) y se avisan por Telegram con el motivo y hasta cuándo. Los avisos del 80 % y del 90 % (una vez por ventana) van con `tipo: "aviso"`. Si ninguna cuenta del orden tiene cupo, `sin_cupo: true` y un solo aviso. El evento SSE llega con el próximo `actividad`.
  - **Otro motor:** si la siguiente del orden es de otro motor (por ejemplo, de una suscripción de Claude a ChatGPT en Codex), el agente se duerme con su handoff, despierta en ese motor con sus instrucciones (`AGENTS.md` o `CLAUDE.md`) y la misma memoria, y vuelve al suyo al renovarse la principal. `motor` en `GET /v1/equipo` sigue siendo el de la configuración; el de ahora está en `GET /v1/agentes/{n}/cuenta`.
  - **Verificado con dos suscripciones reales (27-nov):** Claude Code le pasa `rate_limits` a la línea de estado también con el token por variable, recién después de la primera respuesta, y en estas dos cuentas solo trae `seven_day` (sin `five_hour`). El medidor coincidió con `/usage` (10 % y 69 %, con la misma hora de renovación).
- **`POST /v1/credenciales`:** recibe `{"tipo": "clave-anthropic"|"clave-openai"|"bot-telegram", "cuenta": "<agente o id de cuenta>", "valor"}`.
  - **Salida:** 201, `{"guardada": true, "huella": "<8 hex>"}`. Nunca devuelve el valor.
  - **Dónde queda:** la llave del modelo, en el llavero de macOS (configuración versión 2) o en `credenciales/` (600) con `credenciales_en: "archivo"`. El token de un bot, en `credenciales/canales/<agente>/.env` (600; la carpeta en 700, que es el `TELEGRAM_STATE_DIR` del agente, con su `access.json` y el estado del plugin), porque el plugin oficial lo lee de ahí.
  - **Errores:** 404 si no existe ese agente ni esa cuenta; 422 si no tiene forma de credencial.

## 12b. Capacidades (fase C1, solo lectura)
- **`GET /v1/capacidades`:** listado (sección 3) de las herramientas de fábrica del núcleo (`herramientas/catalogo.json`, con `id: "fabrica.<id>"`, `tipo: "fabrica"`, `nivel: "nexos"`, `fija: true`) más las que informa la isla en `<raíz>/panel/capacidades.json`. Cada una: `{id, tipo: "skill"|"conector"|"app"|"fabrica", nombre, nivel, de, puede: [frases], estado: "disponible"|"prendida"|"apagada"|"con_problemas", version, version_nueva, peso_mb, fija, para: "todos", ultimo_uso, pide_ok, hay_actualizacion}`. **Filtros:** `tipo`, `estado` y `nivel`. **Orden:** `nombre`, `tipo`, `estado` y `nivel`. **Búsqueda:** nombre, de, puede e id. Suma `isla: {estado: "ok"|"sin_datos"|"version_distinta", hay_isla, actualizado, catalogo_fecha, descartadas}`.
  - **El archivo (versión 1):** lo escribe el panel; el núcleo solo lo lee. Formato y topes en `eco_kit/comun/capacidades.py` (500 entradas, 512 KB; ningún texto con `://`, `@`, `/`, `\` ni caracteres de control). Una entrada inválida se descarta y las demás siguen (cuántas, en `descartadas` y en `registro/capacidades.log`); los campos desconocidos se dejan afuera. Se ignora entero si es un enlace o si cualquiera puede escribirlo.
  - **`sin_datos`:** sin archivo, ilegible o con más de 15 minutos sin tocarse (el panel lo reescribe, o le actualiza la hora, cada 5 minutos). **`version_distinta`:** otra `version`; no se lee. En los dos casos la lista trae solo las de fábrica.
  - **`hay_isla`:** a pedido o con algún archivo del panel. `GET /v1/estado` suma `isla: true` en ese caso, y la app muestra la sección Capacidades; en la app de escritorio no viene y la sección no aparece.
- **MCP:** la herramienta `capacidades` (leer, libre) devuelve lo mismo, con `isla`. El modo directo pasa a 25 herramientas.
- **Nombre y avisos:** si el panel manda el id como nombre ("control-total"), sale legible ("Control total"). Las frases "usa comandos" y "nombra direcciones de internet" no van en `puede`: salen en `avisos` (`usa_comandos`, `nombra_direcciones`).

### Fases C2 y C4: a quién se le da cada capacidad
- **Dueño de las asignaciones: el núcleo.** Viven en la configuración, `capacidades_para: {"<id>": "todos" | ["<agente>", ...]}`. Sin elección, la **regla de fábrica**: skills y apps, para todos; un conector, solo para el coordinador (Nexo); lo fijo, para todos y sin cambio; lo de otro programa, se muestra y no se toca. Una capacidad apagada no la usa nadie (`para: []`, "Nadie (apagada)"), y su asignación queda para cuando se prenda.
- **`para` y `usan`** en cada capacidad de `GET /v1/capacidades` (las de fábrica: los agentes que la tienen encendida en su ficha).
- **`GET /v1/agentes/{n}/capacidades`:** listado de las instaladas de la isla con `tiene: "si"|"no"`. **Filtros:** `tipo`, `tiene` y `estado`. **Orden:** `nombre`, `tipo` y `tiene`.
- **`GET /v1/capacidades/{id}/agentes`:** listado de agentes `{nombre, nombre_visible, rol, tiene}` (para "Dar a…"), con `capacidad`. **Filtros:** `tiene` y `rol`.
- **`PUT /v1/capacidades/{id}/agentes`:** `{"agente", "dar": true|false}` o `{"todos": true}`. Responde 202 con `{propuesta, plan, antes, despues}`; el cambio se aplica con el plan que aprueba el dueño con su llave. 404 si no está instalada; 422 si es fija, de otro programa, se quiere dar una que no está prendida o falta el agente. Cada cambio queda en `registro/capacidades-cambios.jsonl` (`{t, capacidad, agente, antes, despues, por, plan}`), en Actividad y en `servicio.log`.
- **Solo el dueño:** esta ruta pide su llave como toda la API. Los agentes solo leen (la herramienta `capacidades`); ninguna herramienta del MCP cambia asignaciones y `editar_agente` no las acepta (no son parte de la ficha).
- **Lo que lee el panel: `<raíz>/compartido/capacidades-asignadas.json` (versión 1)**, que el núcleo escribe (atómico, 0640, solo si cambió) al dar o quitar y en cada latido: `{version: 1, generado, coordinador, regla_por_defecto: {skill: "todos", app: "todos", conector: "coordinador", fija: "todos"}, capacidades: {"<id>": "todos" | [agentes]}, agentes: {"<agente>": {skills: [ids], conectores: [ids], apps: [ids], herramientas: [ids de fábrica]}}}`. El panel lo lee al lanzar cada turno: quitar vale desde el próximo turno de ese agente. A lo instalado que todavía no figure, el panel le aplica `regla_por_defecto`. En el modo de un usuario por agente, `compartido/` es del núcleo con el grupo del dueño (2750/0640).

### Por programa
- **Campos opcionales nuevos de `panel/capacidades.json` (sigue la versión 1):** `programa` (id del programa al que pertenece una app, una skill o un conector; una app sin él es su propio programa), `control_pantalla` (solo apps: `comprobado`, `sin_probar` o `no_anda`; sin el campo, `sin_probar`), `rol: "control_apps"` (la skill o el conector que abre y maneja las apps por la pantalla) y el nivel `sistema` ("viene instalada en el sistema": las apps del menú, del inventario de .desktop; solo en apps). Una app del sistema es una app como las demás: para todos, y el dueño la quita por agente. Topes: 500 entradas y 512 KB.
- **Lo opcional no descarta:** un campo desconocido, o un opcional de otro tipo o formato (`version` numérica pasa a texto; `ultimo_uso`, `peso_mb`, `programa`, `control_pantalla` o `rol` inválidos), se deja afuera y la entrada sigue. Descartan la entrada: un obligatorio inválido, un texto con `://`, `@`, `/` o `\` (28b), `para` distinto de `"todos"`, más de 6 `puede` o el nivel `sistema` en algo que no es una app.
- **Agrupado:** una skill o un conector sin `programa` se une a la app cuyo id es el suyo sin el sufijo (`-conector`, `-skill`, `-mcp`, `-app`, `-plugin`) o cuyo nombre es el mismo sin "(conector)", "skill", "conector de", etc. Si no hay, va con las generales. Si una app del catálogo y una del sistema tienen el mismo programa, queda la del catálogo.
- **`GET /v1/capacidades/programas`:** listado (sección 3) de renglones `{id, nombre, grupo: "programa"|"general"|"para_instalar", origen: "sistema"|"catalogo"|"nucleo", estado, tipos, tiene_tipos, extra: "si"|"no", puede_sumar: "si"|"no", de, partes: [capacidades], tiene: [ids], puede_tener: [ids], formas: [{via, estado, control?}]}`, con `isla` y `control_apps` (`{id, nombre, estado, para}` o null). `tiene`: lo instalado; `puede_tener`: lo del catálogo, disponible. Un renglón sin nada instalado va a `para_instalar`; lo de fábrica y lo que no es de un programa, a `general`. **Filtros:** `grupo`, `estado`, `tipos` (tiene una parte de ese tipo), `extra` (tiene skill o conector instalados), `origen` y `puede_sumar`. **Orden:** `nombre` y `estado`.
  - **`formas` (qué pueden hacer los agentes, solo con lo comprobado):** `pantalla` con `comprobado`, `sin_probar`, `no_anda`, `sin_instalar`, `app_apagada` o `app_con_problemas` y `control` (`prendido`, `apagado` o `sin_dato`); `skill` y `conector` con el estado de la parte; `extra: nada_conocido` si el programa no tiene skill ni conector conocidos.
- **`GET /v1/capacidades`** suma `grupo`, `programa_de`, `programa`, `control_pantalla`, `rol` y `se_da`, y el filtro `grupo`.
- **`POST /v1/capacidades/{id}/instalar` ("Instalar"):** el núcleo NO instala. Solo el dueño (su llave). Deja el pedido en `<raíz>/compartido/capacidades-pedidos.json` (versión 1, atómico, 0640: `{"version": 1, "pedidos": [{"id", "nombre", "tipo", "programa", "pedido": ISO}]}`, los últimos 20, sin repetir id) y lo anota en Actividad. El panel lo lee, abre su tarjeta de instalar y espera el sí del dueño en la isla, como siempre. 202 `{id, pedido, estado: "en_la_isla"}`; 404 si no está en el catálogo (o la isla no está al día); 422 si ya está instalada.
- **MCP:** `capacidades` suma `programas: [{id, nombre, grupo, tiene, puede_tener, que_pueden_hacer: [frases]}]` (sin las generales) y `programa_de` en cada capacidad.

### Fase I1: el registro sigue al sistema (spec 4d, criterios 46-48 y 53)
- **Campos opcionales nuevos de `panel/capacidades.json` (versión 1):** `instalada_por` (`nexos`, `por_fuera` o `sistema`), `aprobo` (texto de hasta 60) y `desde` (ISO), solo con `nexos`, y `huella` (sha256 en hex, 64) en las skills. Un `aprobo` con `@`, `/` o una dirección descarta la entrada (28b); lo demás mal formado se deja afuera.
- **El registro:** `<raíz>/compartido/capacidades-registro.json` (versión 1, atómico, 0640; solo lo escribe el núcleo): `{version, capacidades: {"<id>": {tipo, nombre, instalada_por, aprobo, desde, visto, quitada?, aceptada?, aceptada_por?, huella_aceptada?}}, historial: [{t, id, evento: aparecio|quitada|aceptada|dato}]}` (los últimos 300). `conciliar` lo compara con cada lectura al día del panel: en el latido, al listar programas y, con el servicio prendido, apenas cambia `panel/capacidades.json` (lo mira cada 2 segundos y pone al día `capacidades-asignadas.json`, así una skill nueva entra en `pide_ok` enseguida). Lo nuevo entra con su puerta; lo que ya no viene sale (`quitada`), y se olvida la aceptación. Sin datos de la isla no se toca nada.
- **Una skill `por_fuera`** sin aceptar (`revisar: "nueva"`), aceptada con otra huella (`revisar: "cambio"`) o sin huella (`revisar: "sin_huella"`: más de 5 MB o ilegible; no se puede aceptar nunca) no la usa nadie. Lo configurado en el programa de un motor (`otro_programa`) no pide aceptar: solo se muestra. Mientras pide el OK: `para: []`, no se puede dar (422), y en `capacidades-asignadas.json` va `"<id>": []` y en `pide_ok`. `regla_por_defecto.skill_por_fuera: "nadie"`: el panel no se la da a ningún agente mientras el archivo no la nombre.
- **`POST /v1/capacidades/{id}/aceptar`:** en NexOS, con el sí de la isla verificado (12c): 202 con la solicitud. 200 `{id, aceptada}`; 422 si no hay nada que aceptar. Queda en el historial, en `registro/capacidades-cambios.jsonl` y en Actividad. Ninguna herramienta del MCP acepta.
- **`POST /v1/capacidades/refrescar`:** al abrir la sección. Escribe `<raíz>/compartido/capacidades-refrescar.json` (`{"version": 1, "pedido": ISO}`), a lo sumo una vez por minuto; el panel lo vigila y vuelve a mirar el sistema. 200 `{pedido: true|false}`.
- `GET /v1/capacidades` suma `instalada_por`, `aprobo`, `desde`, `huella` y `revisar`, y los filtros `revisar` e `instalada_por`. `GET /v1/capacidades/programas` suma `revisar` (`si`/`no`) y `origen: "por_fuera"` ("Agregada por fuera"). `GET /v1/agentes/{n}/capacidades` suma `revisar`.

## 12c. Verificación por retorno con la isla (fase C3, NexOS)
- **La regla:** en NexOS (a pedido o con algún archivo del panel; `comun/verificacion.activa`) ningún cambio se aprueba con la llave del dueño sola. Quien consiga la llave (un agente, por ejemplo) no puede darse nada. La app de escritorio sigue como estaba hasta su propia fase.
- **Proponer no cambia nada:** `_armar_plan` deja la configuración nueva en `<raíz>/config.propuesta.json` (0600) y `registro/config-del-plan.propuesta.json`, y calcula el plan con ella (su `config_sha256` es el de la propuesta). `config.json`, la papelera y la carpeta retirada cambian recién con el sí verificado (`_promover_propuesta`: misma huella; si `config.json` cambió entre medio, no se aplica). Descartar borra la propuesta y su plan.
- **Qué pasa por la verificación:** `POST /v1/plan/aprobar` (ficha, nivel, herramientas, permisos, cuentas, ajustes, crear, quitar, recuperar, el primer plan del asistente), `POST /v1/plan/deshacer`, dar y quitar capacidades (`PUT /v1/capacidades/{id}/agentes` y `PUT /v1/capacidades/asignaciones`) y aceptar una skill de afuera (`POST /v1/capacidades/{id}/aceptar`). En NexOS responden **202** `{"solicitud": {...}, "estado": "en_la_isla"}` y no cambian nada.
- **El camino interno del MCP** (pedido del dueño o pausar/reanudar del coordinador, decidido el 9-dic) sigue aplicando directo: promueve la propuesta que acaba de armar.
- **Las asignaciones** ya no viven en `config.json`: el núcleo las guarda en `registro/capacidades-para.json` (`{version: 1, para: {"<id>": "todos" | [agentes]}}`), escrito solo con el sí. Lo de `capacidades_para` de la configuración (C4) vale debajo.
- **`PUT /v1/capacidades/asignaciones`:** `{"cambios": [{"capacidad", "agente", "dar"} | {"capacidad", "todos": true}]}` (de 1 a 50). Valida todos uno sobre otro; una sola solicitud ("Confirmar 3 cambios", con un renglón por cambio). 409 fuera de NexOS; 422 si alguno no se puede.
- **Las solicitudes:** `registro/solicitudes.json` (0600, con los datos completos; solo el núcleo) y `compartido/solicitudes.json` (0640, para la isla: `{version: 1, solicitudes: [{id, tipo, titulo, detalle, huella, pide, creada, vence}]}`, solo las que esperan). `tipo`: `plan`, `asignar`, `aceptar`, `deshacer` (y `instalar`/`quitar`, reservados). La huella es el sha256 del JSON canónico de `{tipo, datos}`. Vencen a los 15 minutos sin respuesta.
  - **`GET /v1/solicitudes`** (listado; filtros `estado` y `tipo`), **`GET /v1/solicitudes/{id}`** (`estado`: esperando, aplicando, aplicada, rechazada, descartada, vencida o fallo, con `motivo`).
  - **`POST /v1/solicitudes/{id}/aviso`:** lo llama el panel con la llave cuando la isla tiene respuesta. **No aprueba nada:** el núcleo pregunta por el socket y solo con el sí ejecuta. Una solicitud ya resuelta no se ejecuta otra vez.
  - **`POST /v1/solicitudes/{id}/descartar`:** la cancela; si era un plan, borra la configuración propuesta.
- **El socket:** `$XDG_RUNTIME_DIR/nexos/aprobaciones.sock` (lo crea el panel; `ECO_SOCKET_PANEL` en las pruebas). Pregunta: `{"version": 1, "pregunta": "aprobo", "solicitud", "huella", "nonce"}`. Respuesta: `{"version": 1, "solicitud", "huella", "nonce", "respuesta": "si"|"no"|"no_se", "cuando": ISO}`. El núcleo exige: el pid del otro lado (SO_PEERCRED; en macOS LOCAL_PEERCRED y LOCAL_PEERPID) igual al MainPID de `nexos-panel.service` según `systemctl --user show` y el uid de la persona dueña; la unidad desde `/etc/systemd/user`, `/nix/store`, `/run/current-system` o `/etc/static` y sin archivos de cambio fuera de ahí; el mismo nonce y la misma huella; el sí de menos de 2 minutos. Si algo falla, no ejecuta y lo anota en `registro/aprobaciones-verificacion.log`. Con el panel detenido no hay MainPID: nada se aprueba.

### Fase C3: instalar, quitar, prender y apagar (una sola puerta)
- **`POST /v1/capacidades/solicitudes`:** `{"accion": "instalar"|"quitar"|"prender"|"apagar", "capacidades": [ids], "programa"?, "pide"?: "dueño"|"nexo"|"<agente>", "para"?: "todos"|[agentes], "motivo"?}`. La usan Agentes y la isla (cuando la persona se lo pide a Nexo): la misma ruta. Solo en NexOS (409 fuera). 202 con la solicitud; no cambia nada.
  - **Lo que no se puede (422):** instalar lo que ya está; quitar lo fijo, lo del sistema, lo de otro programa, lo que no instaló NexOS (`instalada_por` distinto de `nexos`, o sin `se_quita: true`: si no viene, es false) o una parte de otro programa; prender lo prendido, apagar lo apagado o lo fijo; que un agente pida algo `sin_revisar`. 404 si no está en `panel/capacidades.json`.
  - **La tarjeta:** "Instalar Blender", con un renglón por parte (tipo, de quién y qué puede hacer), el peso (solo si TODAS las partes traen `descarga_mb` y `disco_mb`), "Lo pide X" (si lo pidió un agente) y "Lo van a usar". Al quitar o apagar: quiénes la usan.
  - **I4 (lo que pide un agente):** un conector pedido por un agente nace para Nexo y para ese agente, salvo que venga `para`.
  - **`datos`** (va en `compartido/solicitudes.json` para estos tipos, para que el panel recalcule la huella): `{accion, capacidades (ordenadas), programa|null, versiones: {id: versión|null}, para: "todos"|[ordenada]|null, pide}`. Huella: sha256 de `json.dumps({"tipo", "datos"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` en UTF-8.
  - `POST /v1/capacidades/{id}/instalar` va por la misma solicitud. `compartido/capacidades-pedidos.json` ya no se escribe.
- **Con el sí verificado** (12c), el núcleo escribe la orden en `<raíz>/compartido/capacidades-ordenes.json` (`{version: 1, ordenes: [{id, accion, capacidades, programa, huella, aprobada}]}`, las últimas 50, 0640) y la solicitud queda `en_curso`. El panel la ejecuta solo si él mismo dijo que sí a esa solicitud con esos datos.
- **El avance:** el panel escribe `<raíz>/panel/capacidades-ejecucion.json` (`{version: 1, ejecuciones: [{id, estado: en_cola|instalando|quitando|lista|fallo, etapa?: bajando|armando|aplicando, avance? (0-100, solo en "bajando" y real), generacion? (en "lista"), error?, terminada?}]}`). El núcleo lo lee cada 2 segundos (con el servicio prendido) y lo pasa a la solicitud (`ejecucion`). Con `lista`: `aplicada`, el registro anota quién lo pidió, la puerta (`agentes`, `isla` o `agente`), quién aprobó, la solicitud y la generación; se aplica `para` (o la regla de fábrica); al quitar se olvida la asignación. Con `fallo`: `fallo` con el motivo. Sin ninguna entrada a los 60 segundos: `no_empezo` ("No se pudo empezar. Pídelo de nuevo."), sin reintento. El panel reescribe `capacidades.json` ANTES de escribir `lista`.
- **Campos opcionales nuevos de `panel/capacidades.json`:** `descarga_mb`, `disco_mb`, `accede` (`{casa: nada|solo_lectura|completa, red: ninguna|local|internet, escribe_en: [nombres de carpeta]}`), `herramientas` (`[{nombre, que}]`, hasta 30) y `se_quita`. Un texto con dirección, ruta o `@` en `accede` o `herramientas` descarta la entrada (28b).
- **Actualizar** (`"accion": "actualizar"`, la misma forma que instalar; `para` se ignora): la versión nueva que informa la isla (`version_nueva`). 422 si no está instalada, si no hay versión nueva o si la pide un agente y es `sin_revisar`. `datos` lleva `versiones: {id: versión NUEVA}` y `desde: {id: versión instalada}`, y `para: null`; la huella cubre la versión nueva. Tarjeta: "Actualizar GIMP: de 2.10 a 3.0" (con varias partes, un renglón "<nombre>: de X a Y" por parte). La orden suma `versiones`. Con `lista`, el registro anota `version`, `actualizada` y `solicitud_actualizar` (evento `actualizada`); las asignaciones no cambian.
- **Permiso por herramienta de un conector** (`"accion": "permiso"`, `"capacidades": [<conector>]`, `"herramienta"`, `"nivel": "importante"|"siempre"|"apagada"`): solo el dueño. 422 si no es un conector instalado, si no tiene esa herramienta o si ya tiene ese nivel. `datos`: `{accion, capacidades, herramienta, nivel, desde, pide: "dueño"}`. La tarjeta dice en palabras simples qué cambia (con "apagada": "Ningún agente va a poder usarla: ..."). La orden suma `herramienta` y `nivel`; el panel la hace cumplir (con "apagada" no la ofrece a ningún motor y rechaza la llamada, también por el MCP), reescribe `capacidades.json` y marca `lista`. En `capacidades.json`, cada herramienta puede traer `importante` y `nivel` (sin el campo, "importante"). El registro anota `permisos: {herramienta: nivel}`.
- **Quitar una skill propia** (puesta a mano o creada por la persona): el panel la marca `instalada_por: "por_fuera"` y `se_quita: true` (una de NexOS o de un paquete nunca lleva `se_quita`). El núcleo acepta "quitar" en `por_fuera` solo si es una skill; la tarjeta dice "Queda guardada por si la querés de vuelta" y el panel la mueve a `~/.agents/skills-quitadas/<nombre>-<fecha>`.
- **"No ofrecer más"** (tercera respuesta de la tarjeta de una propuesta de instalar, la que viene de Nexo o de un agente antes de un pedido): el panel contesta por el socket `"respuesta": "no_ofrecer"` (lo demás igual que un "no"). El núcleo deja la solicitud `rechazada` con motivo "la isla no lo aprobó: no ofrecer más" y, si `datos.pide` no es "dueño", recuerda esas capacidades en `registro/capacidades-no-ofrecer.json` y publica `compartido/capacidades-no-ofrecer.json` (`{version: 1, ids: [...]}`, 0640). Desde ahí, `instalar` con `pide` distinto de "dueño" da 422; la persona la puede pedir igual. `GET /v1/capacidades` y el MCP traen `no_ofrecer`. **`POST /v1/capacidades/{id}/ofrecer`** lo deshace (404 si no estaba). En otros tipos de solicitud, "no_ofrecer" vale como un "no".
- **Paquetes fuera del catálogo:** el panel los suma como `"paquete-<nombre>"` (`app`, `sin_revisar`, `disponible`, con versión y peso del dry-run) antes del pedido.

### Auditoría final (10-dic-2026): qué pasa por la isla en NexOS y qué no
- **A1:** TODA solicitud publica `datos` en `compartido/solicitudes.json` (también plan, asignar, aceptar y deshacer). El plan suma `texto` (las líneas del cambio) a sus datos, así la huella cubre lo que se muestra. El panel escribe la tarjeta desde los datos y comprueba la huella.
- **A4, pasan por la isla (202 con la solicitud):** decidir un pedido de permiso de un agente con `una-vez` o `siempre` (tipo `aprobacion`, datos `{pedido, agente, decision, quiere}`); crear una tarea (`POST /v1/tareas`) y reanudarla o reasignarla (tipo `tarea`, datos `{accion: crear|reanudar|reasignar, ...}`). Directo con la llave: decir que `no`, parar y borrar una tarea (no dan nada a nadie ni dejan algo corriendo).
- **A4, la bitácora:** `GET /v1/maquina` y `GET /v1/maquina/ajustes` en NexOS solo con la sesión de la app (la cookie del pase que abre el panel); con la llave sola, 403.
- **A4, lo que sigue con la llave, y por qué no hace falta la isla:**
  - `POST /v1/equipo/importar`: no cambia nada, arma la propuesta y el plan, y el plan se aprueba con el sí de la isla.
  - `POST /v1/credenciales` y `POST /v1/cuentas`: guardan una clave o suman una cuenta, pero no le dan nada a ningún agente; qué cuenta usa cada agente cambia con un plan (isla).
  - `POST /v1/motores/{m}/instalar`: instala el motor oficial con la firma comprobada (fase 5); no da permisos.
  - `PUT /v1/ajustes`: el buscador de conversaciones, cuántos agentes despiertos y Obsidian; no da permisos ni deja nada corriendo.
- **Antigravity en NexOS:** no aparece (GET /v1/motores?todos=1, estado) ni se genera su configuración (`generar_todos`, el generador de `motores/antigravity.py` da "no disponible") si el panel no trae una conexión de Antigravity en `panel/conexiones.json`. La imagen pública no lo trae. Fuera de NexOS, como siempre. La app tampoco lo muestra en Cuentas ni en la tabla de proveedores.
- **M3:** el servicio no se apaga por inactividad mientras haya una solicitud esperando el sí (sin vencer) o una orden en curso (hasta 2 horas). Además, el latido sigue las órdenes con el servicio apagado.
- **A2:** ver 12e ("Lo que Nexo contestó con la bitácora").
- **M1:** `GET /v1/maquina/ajustes` suma `nombres_archivos` (de fábrica true) y `al_motor` (el `panel/maquina/al-motor.json` del panel, `{motor, nube, nombres_archivos, texto}`, o null). `PUT /v1/maquina/ajustes {"nombres_archivos": bool}` va por la isla (tipo `vigia`, datos `{nombres_archivos}`); `vigia-ajustes.json` queda `{version, activo, nombres_archivos}` y cada cambio conserva el otro campo. Un cambio por vez (activo o nombres_archivos; los dos juntos: 422).
- **Timers de NexOS:** `eco maquina estado` (el estado vigente; cada minuto) y `eco maquina diario [--hoy AAAA-MM-DD]` (los diarios; una vez por día y al arrancar). No levantan el servicio; fuera de NexOS salen 0 sin hacer nada.

### NexOS: motores a pedido y login sin terminal
- **Motores a pedido:** `panel/capacidades.json` acepta el tipo `"motor"` (`{"id": "motor-claude", "tipo": "motor", "motor": "claude"|"codex", "nombre", "de", "nivel", "estado", "version", "descarga_mb", "disco_mb", "instalada_por", "se_quita"}`). No es una capacidad de agente: no sale en las listas de Capacidades ni se da. Se instala, se quita o se actualiza por `POST /v1/capacidades/solicitudes`, de a uno y solo con `pide: "dueño"` (un agente o Nexo: 422). Quitar da 422 si algún agente piensa con ese motor (el suyo en la configuración o, a pedido, la conexión elegida del panel); si nadie lo usa se quita, y su conexión se va con el motor. `GET /v1/motores?todos=1` trae `capacidad` y `descarga_mb` y dice `instalado` según su estado.
- **El asistente en NexOS:** `POST /v1/motores/{m}/instalar` no baja nada: arma la solicitud del motor y contesta 202 `en_la_isla` (con el motor ya puesto: 202 `{etapa: "listo"}`). `GET /v1/motores/{m}/instalar` da el avance de esa solicitud con la forma de siempre (`quieto` con `en_la_isla` mientras espera el sí, `descargando`, `instalando`, `listo`, `error`).
- **Login sin terminal:** las cuentas son del panel. `POST /v1/conexiones/{id}/sesion` → 202 con una solicitud tipo `sesion` (datos `{conexion, motor}`); con el sí verificado, el núcleo le pide al panel `sesion_iniciar` por el socket (`comun/sesion_panel.py`). `GET /v1/conexiones/{id}/sesion` → `{conexion, estado: esperando_navegador|esperando_codigo|lista|fallo|cancelada, pide_codigo, enlace?, codigo_usuario?, error?}`; `POST /v1/conexiones/{id}/sesion/codigo {codigo}` (hasta 512) solo pasa al panel; `DELETE /v1/conexiones/{id}/sesion` cancela. `{id}` es el que da `GET /v1/conexiones` (`<origen>-<id>`) o el del panel. El enlace puede tener hasta 2048 caracteres de camino (siempre https). La sesión abierta vence a los 10 minutos. En Actividad queda "Inició sesión en Claude, conexión X", sin cuenta ni correo. En NexOS, `POST|GET /v1/motores/{m}/sesion` y `/sesion/codigo` (los del asistente) hacen lo mismo con la primera conexión de ese motor y devuelven la forma de siempre, más `url` y `codigo`.
- **Cancelar un cambio trabado (M4):** `POST /v1/solicitudes/{id}/cancelar` (la solicitud tiene que estar `en_curso` o `aplicando`; si no, 422) arma una solicitud tipo `cancelar` con datos `{"orden": id}` y título "Cancelar: <título>". No tiene ejecutor en el núcleo: con el sí verificado queda `aplicada` y el panel para la unidad él mismo. En la app, el aviso del avance trae "Cancelar" mientras la orden está en cola, instalando o quitando.
- **Socket del panel (aprobaciones.sock), preguntas nuevas:** `{"version":1, "pregunta": "sesion_iniciar"|"sesion_estado"|"sesion_codigo"|"sesion_cancelar", "conexion", "solicitud"? (iniciar), "codigo"? (código), "nonce"}` → `{"version":1, "nonce", "conexion", "estado", "pide_codigo", "enlace"?, "codigo_usuario"?, "error"?}`. El panel inicia solo si la solicitud `sesion` tiene su sí, corre el login en una seudoterminal en la carpeta de esa conexión y nunca devuelve el token.

## 12d. Conversaciones (el historial completo)
- **Canales:** `isla` (lo escrito en la isla), `voz` (lo hablado), `app` (la persona desde la app), `agente` (lo que se pidieron entre agentes), `terminal` (otro programa con la clave interna) y `telegram`. Los turnos con motor `directo` no cuentan como cambio de motor para el relevo ni entran en su bloque.
- **"Ver" de la isla con la app abierta:** el panel escribe `<raíz>/panel/app-ir-a.json` (`{"version": 1, "ruta": "/nexo/equipo", "pedido": ISO}`); el servicio lo mira cada 2 segundos y publica el evento `app.ir_a` con la ruta, y la app navega. Solo rutas conocidas (`/nexo`, `/nexo/<pestaña>`, `/conversaciones`, `/conversaciones/<agente>-<n>`, `/capacidades`, `/equipo`; sin "?"), pedidos de hace menos de un minuto y el mismo trato que los otros archivos del panel.
- **Qué queda anotado:** TODO pedido, en `registro/turnos/<agente>.jsonl` (`eco relevo turno <agente> <motor>`, JSON por stdin): `{pedido, respuesta (vacía si no terminó), pasos?, canal?: isla|telegram|app|voz|terminal, estado?: hecho|fallo|pide_permiso|ahora_no|cancelado (sin el campo, hecho), id? ([A-Za-z0-9._-]{1,64}), error?, inicio?}`. Un pedido directo (sin motor) va con motor `directo`. Si el mismo pedido cambia de estado, se anota otra línea con el mismo `id`; vale la última. El relevo entre motores y el buscador (conversaciones/) llevan solo lo `hecho`.
- **`GET /v1/conversaciones`:** listado (sección 3), la más nueva primero: `{id: "<agente>-<n>", agente, nombre_visible, canal (otro si no se sabe), estado, motor, cuando, inicio, dia, pedido_corto, error}`. **Filtros:** `agente`, `canal`, `estado`, `dia` y `fecha` (hoy, 7 o 30). **Orden:** `cuando`, `agente`, `estado`. Buscador sobre el pedido, la respuesta y el agente.
- **`GET /v1/conversaciones/{id}`:** la conversación completa: lo anterior más `pedido`, `respuesta`, `pasos` e `historia: [{estado, cuando}]`. 404 si no existe.
- **En la app** (solo con isla): la sección Conversaciones. Direcciones para la isla: `#/conversaciones`, `#/conversaciones?cv_agente=<agente>` y una conversación puntual `#/conversaciones/<id>` (igual a `?id=<id>`; se abre en el cajón sobre la lista y al cerrarlo la lista queda con sus filtros). En el modo web, el pase acepta `/conversaciones/<id>`. Y el atajo `#/nexo/<pestaña>`, que abre la ficha del coordinador sea cual sea su nombre.

## 12e. Lo que Nexo sabe del equipo (conciencia de la máquina, NexOS)
- **Lo que escribe el vigía del panel** (el núcleo solo lee, con el trato de los archivos del panel): `<raíz>/panel/maquina/AAAA-MM-DD.jsonl` (desde los 2 días, `.jsonl.gz`), un renglón por evento `{t, w?, tipo, que, grav?: info|novedad|aviso, n?, hasta?, resuelto?, ...}`, y `pendientes.json` (`{version: 1, abiertos: {clave: {tipo, que, grav, primera, ultima, veces}}}`). **El vigía escribe los tiempos en milisegundos epoch** (t, w, hasta, primera, ultima); la API los da en SEGUNDOS. Un renglón con un tiempo fuera de rango se salta.
- **`GET /v1/maquina`:** la bitácora, listado (sección 3), la más nueva primero: `{id, t, cuando, dia, tipo, tema, que, grav, n?, hasta?, resuelto?}`. `tema`: apps, instalaciones, errores, red, usb, descargas o equipo. **Filtros:** `tema`, `grav`, `dia` (AAAA-MM-DD), `tipo`. **Orden:** `cuando`, `tema`, `grav`. Buscador sobre `que`.
- **`GET /v1/maquina/ajustes`:** `{activo, ocupa_mb, dias, pendientes: [...], en_nexos}`. Sin archivo de ajustes, `activo` es true.
- **`PUT /v1/maquina/ajustes` `{activo}`** y **`POST /v1/maquina/borrar` `{borrar: "todo"|"AAAA-MM-DD"}`:** solo en NexOS (409 fuera). 202 con una solicitud (tipos `vigia` y `vigia_borrar`, con `datos` `{activo}` o `{borrar}`); con el sí verificado (12c) el núcleo escribe `compartido/vigia-ajustes.json` (`{version: 1, activo}`) o suma el pedido a `compartido/vigia-borrar.json` (`{version: 1, pedidos: [{borrar, pedido: ISO}]}`, los últimos 20), que ejecuta el vigía. Sin cambio, `{activo, sin_cambios: true}`. Borrar un día sin nada anotado: 422.
- **Novedades del equipo:** cada turno de un agente que no es el coordinador (hecho, pide_permiso o fallo) suma una línea a `compartido/equipo-novedades.json` (`{version: 1, novedades: [{t, agente, estado: termino|espera|fallo, texto}]}`, las últimas 50), solo con la isla. Lo lee el panel para el renglón [equipo] de Nexo.
- **Fase 2 (criterios 20 a 23):**
  - **Diario sin modelo:** la tarea diaria (latido, 00:10) escribe `cerebro/sistema/maquina/AAAA-MM-DD.md` por cada día terminado de la bitácora, con una plantilla: frontmatter (`tipo: diario-maquina`, `fecha`, `fuente: vigia`, `sin_modelo: true`) y las secciones Instalado y quitado, Lo que falló (con "Se arregló" si el vigía lo dice), Apps más usadas, Aparatos enchufados, Red, Descargas y El equipo. Nunca borra un diario: cuando la bitácora rota, queda; entra en el respaldo git con el cerebro.
  - **Fuente "maquina" del buscador:** el diario no es de la fuente "cerebro"; sale después de las notas (como las conversaciones) y solo lo ven el coordinador y el auditor (`fuentes_de`).
  - **Estado vigente automático:** cada problema de `pendientes.json` abierto hace 10 minutos o más es una línea `- [amarillo] Máquina: <que>` (o `[rojo]` si el vigía pone `"nivel": "rojo"`); al cerrarse, la misma línea pasa a `[verde] Máquina: <que>: resuelto (fecha)`. Solo toca sus líneas (las recuerda en `registro/maquina-estado.json`); sin `pendientes.json` legible no toca nada. Corre en el latido, cada minuto.
  - **Renglón `[equipo]`:** `eco buscar --pista` del coordinador (con la isla) empieza con una línea `[equipo] Investigador terminó "…" (14:02). Ventas espera tu respuesta en "…" (14:10).`: lo último de cada agente desde el turno anterior de Nexo (de `compartido/equipo-novedades.json`), hasta 300 caracteres. Lo visto se marca en `registro/equipo-visto.json`.
- **Lo que Nexo contestó con la bitácora (auditoría final, A2):** `eco relevo turno` acepta `"maquina": true` para los turnos que contestaron con la bitácora (que_paso, por_que, «¿qué pasó…?»). Esa conversación va a `cerebro/sistema/maquina/conversaciones/<agente>/<día>.md` (fuente "maquina": coordinador y auditor), no a `conversaciones/`, y el turno lleva `maquina: true`. En todo turno, los renglones de contexto (`[máquina]`, `[equipo]`, `[cerebro]`) se sacan del pedido antes de guardarlo. "Borrar lo anotado" (todo o un día) borra también esas conversaciones y cambia la respuesta de esos turnos por "(se borró: venía de lo que Nexo anotó del equipo)"; la tarjeta avisa que los diarios se borran aparte y que lo que contestó un motor de la nube queda en la conversación de ese motor.
- **En la app:** la pestaña "Este equipo" de la ficha del coordinador, solo con la isla (`#/nexo/equipo`): el interruptor "Nexo mira el equipo", lo que sigue pasando, la bitácora (regla de listados, filtros por tema e importancia) y "Borrar lo anotado" (con pregunta y el sí de la isla).

## 13. Telegram (fase 5)
- **`POST /v1/telegram/validar`:** `{"agente", "valor"}`. `getMe` con la llave; si sirve, la guarda en `credenciales/canales/<agente>/.env` (600; es la carpeta de estado del plugin oficial) y anota en el asistente la huella y el usuario del bot. **Salida:** `{"agente", "usuario", "huella"}`; la llave nunca vuelve. **Errores:** 404 si el agente no está en el asistente ni en la configuración; 422 si la llave no tiene forma de llave o Telegram no la acepta; 503 sin conexión con Telegram.
- **`POST /v1/telegram/detectar`:** `{"agente"}`. `getUpdates` antes de que arranque la sesión del agente: devuelve quién le escribió por chat privado (los grupos se ignoran). **Salida:** `{"encontrado": {"id", "nombre"} | null}`. **Errores:** 404 sin llave; 409 si la sesión del agente ya lee ese bot (nunca dos lectores); 422 y 503 como arriba.
- **`POST /v1/telegram/confirmar`:** `{"agente", "id"}`. Solo acepta el identificador que vio `detectar`. Marca leídas esas actualizaciones (offset) y anota al dueño. El plan del asistente lo lleva a la lista de permitidos del canal (`access.json`: `dmPolicy` "allowlist", `allowFrom` con el identificador, `groups` vacío; E10). **Errores:** 409 si el identificador no es el que escribió.

## 18b. Plantillas por rubro (fase 11b)
- **`GET /v1/plantillas`:** `[{id, nombre, resumen}]`, las 7 de `plantillas/equipos/rubros/` en el orden de DISENO 4.1. Lista fija: no pagina. Una plantilla que no pasa el validador no se lista.
- **`GET /v1/plantillas/{id}`:** la plantilla completa (versión 1: `agentes`, `tareas`, `preguntas`), ya validada por `comun/plantillas.validar`. **Errores:** 404 si no existe.
- **Estado del asistente (`GET`/`PUT /v1/asistente`):** suma `rubro` (id o ""), `respuestas` (clave a texto; claves: las preguntas de los 7 rubros), `tareas` (claves encendidas), `momento_6` ("elegir", "preguntas" o "equipo"), `recorrido_visto` y `quien_contestado`. Cada agente puede traer `clave`: el agente de la plantilla del que sale. Valores por defecto que no rompen lo guardado antes.
- **`POST /v1/asistente/equipo` con rubro:** los agentes con `clave` toman de la plantilla su rol, nivel ("pide" o "lee"), herramientas y reglas; las respuestas van rotuladas a la presentación ("Datos del negocio") y a `config.json` → `datos_negocio`; las tareas elegidas (de agentes que siguen en la lista) a `config.json` → `tareas_plantilla`. El plan escribe `registro/tareas-plantilla.json` y `cerebro/datos-del-negocio.md`: todo en el mismo plan que los agentes. Las tareas aparecen en `GET /v1/tareas` con su número de siempre.
- **`POST /v1/plan/deshacer` con `{"todo": true}` (fase 11b):** solo con la llave del dueño (se vuelve a comprobar, como aprobar). Deshace todos los pasos de la última corrida y repone el `config.json` de antes de ese plan, así se van juntos agentes, tareas y la nota. Si `config.json` cambió después de aplicar el plan (su sha no coincide), responde **409** con `{"error", "cambios": ["agente x: cambió funcion", …]}` y no pisa nada; la ventana pregunta "Se perderán estos cambios: … ¿Deshacer igual?" y, si el dueño dice que sí, repite con `{"todo": true, "forzar": true}`. Queda en Actividad. Sin `todo`, deshace el último paso, como siempre.

## 18. Asistente de instalación (fase 5)
- **`GET /v1/asistente`:** `{"paso": 1-9, "quien": "yo"|"equipo", "motor", "plantilla": "uno"|"chico"|"vacio", "agentes": [{nombre, nombre_visible, que_hace}], "bots": [{agente, usuario, huella, dueno: {id, nombre}|null}], "aviso_visto", "hecho", "clave", "despiertos_max": N|null, "raiz", "memoria_gb": N|null, "recomendado": N}`. Vive en `registro/asistente.json`; nunca guarda llaves, códigos ni tokens. `memoria_gb` sale de `sysctl hw.memsize` (Mac) o `Get-CimInstance Win32_ComputerSystem` (Windows); `recomendado`: 2 con 8 GB, 4 con 16 GB y 8 con 32 GB o más.
- **`PUT /v1/asistente`:** cualquier subconjunto de `paso`, `quien`, `motor`, `plantilla`, `agentes` (hasta 50; nombre interno `[a-z0-9][a-z0-9-]{0,24}`, visible hasta 40, qué hace hasta 80), `aviso_visto` y `despiertos_max` (1 a 20). `bots`, `hecho`, `clave` y `raiz` los pone el núcleo. Quitar un agente quita su bot. **Errores:** 422.
- **`POST /v1/asistente/equipo`:** arma la propuesta de tipo `asistente` y su plan (202 `{propuesta, plan}`, como `POST /v1/agentes`). `config.json` sale de la configuración actual y de `plantillas/equipos/<plantilla>.json`: el primer agente es el coordinador; todos nacen con nivel "pide", sin herramientas y sin canal, salvo los que tienen bot con dueño confirmado; el dueño queda con ese identificador y los otros bots, como personas con su identificador. Se aprueba y aplica con `/v1/plan/aprobar` y `/v1/plan/aplicar`. **Errores:** 422 sin agentes.
- **`POST /v1/asistente/probar`:** corre la prueba de instalación (`mac/probar.correr(instalacion=True)`). **Salida:** `{"ok", "fallas": ["<comprobación>: <detalle>"]}`. Sin fallas y con el equipo del asistente aplicado, marca `hecho`.
- **`POST /v1/credenciales` con `{"tipo": "clave-anthropic", "cuenta": "principal"}`:** durante el asistente (sin `hecho`) guarda la clave del paso 5 aunque la cuenta todavía no exista; el plan la suma a `cuentas[]` como `{"id": "principal", "tipo": "clave-anthropic"}`.

## 14. Eventos (SSE)
### `GET /v1/eventos`
- **Respuesta:** `text/event-stream`. Cada evento es `id: N`, `event: <tipo>` y `data: <json>`.
- Si no pasa nada, manda `: latido` cada 15 s. Una conexión dura a lo sumo una hora y la ventana se reconecta.
- Si la cola de un suscriptor pasa de 200 eventos, se descartan los más viejos y llega `event: perdidos`.

| Evento | Datos |
|---|---|
| `agente.estado` | `{agente, estado}` |
| `a2a.mensaje` | `{de, para, id, asunto}` |
| `cerebro.busqueda` | `{agente, punteros}` |
| `cerebro.nota` | `{ruta}` o `{ruta, olvidada: true}` |
| `aprobacion.nueva` | `{id, agente}` |
| `aprobacion.resuelta` | `{id, estado}` |
| `plan.avance` | `{fase: propuesto\|aprobado\|aplicando\|aplicado\|deshecho, huella?, linea?}` |
| `tarea.cambio` | `{id, existe}` |

## 15. Solo en modo de prueba
`pruebas/servicio_de_prueba.py` arranca una raíz temporal con claude-falso, la llave tomada de `ECO_LLAVE_PRUEBA` (solo se guarda su sha256) y una línea JSON `{puerto, raiz}`.
- **`POST /v1/prueba/decir`:** recibe `{"para", "texto", "de"}`. Pasa por el mismo `eco decir`: emite `a2a.mensaje` y despierta a un dormido. Responde `{estado, id}`.
- En el servicio normal esta ruta no existe: da 404 después del 401.

## 15b. Red interna (E9)
`WebFetch` pasa antes que nada por `politica.url_permitida`. Esto vale también para el admin. Se niega:
- todo esquema que no sea http o https;
- `usuario@host`;
- localhost;
- toda dirección que no sea global: loopback, privadas, 100.64/10, link-local y metadatos, 0.0.0.0 y `::`;
- IPv4 escrita en decimal, octal o hexadecimal;
- IPv4 mapeada en IPv6;
- un nombre si alguna de las direcciones a las que resuelve es interna, o si no resuelve (`politica.resolver`, inyectable; las pruebas usan un doble).

La redirección que siga la propia herramienta no la ve la política. Queda como riesgo residual en THREAT-MODEL.md.

## 16. Nivel de permisos
Se aplica encima de `politica.py` y de los perfiles del kit, y solo restringe: ninguna negación del kit se afloja. El agente admin y las ampliaciones del dueño (`permisos_extra`) quedan como en el kit.

| `nivel` (config) | En la ventana | Qué cambia sobre lo que el kit permite |
|---|---|---|
| `libre` | Trabaja libre en su carpeta (`libre-carpeta`) | Nada: es la política del kit tal cual. Es el valor de una configuración versión 1 |
| `pide` | Lee y pide permiso para cambiar (`lee-pide`) | Todo lo que el kit permitía y cambia algo pasa a pedir permiso al coordinador (al dueño si el que pide es el coordinador). Cambia algo: escribir fuera de su memoria, o una orden de shell que no es de solo lectura. Su memoria y su handoff los escribe sin pedir. Es el valor de un agente nuevo (E4) |
| `lee` | Solo lee (`solo-lee`) | Igual que `pide`, pero lo aprueba solo el dueño |

## 17. Llave del dueño
- **Quién la tiene.** La genera la ventana y la guarda en el llavero del sistema.
- **Qué recibe el núcleo.** Solo la huella sha256, una vez, en el primer arranque: `eco servicio iniciar --huella <64 hex>`. Para cambiarla hay que presentar la llave actual.
- **Dónde queda.** En `<raíz>/servicio/llave.huella` (600; la carpeta en 700). Los perfiles de los agentes niegan leer `servicio/` y `servicio.json`.
- **Cómo se compara.** En tiempo constante (`hmac.compare_digest`).
- **Qué protege.** Aprobar planes (`/v1/plan/aprobar`), cargar credenciales y desinstalar quedan solo para el dueño. Por la terminal se aprueba igual que en el kit; por la app, solo con la llave.
- **Límite.** Es de mejor esfuerzo, como en el kit: el mismo usuario del sistema.

## 19. Fase 8
Sin rutas HTTP nuevas. Lo que cambia para la ventana:
- **Motores:** `GET /v1/motores` trae `codex` con adaptador. Capacidades: `{canal_oficial: false, hooks: true, mcp: true, sesion_viva: false}`. Un turno por mensaje (`codex exec --json`, después `resume`); el estado fino sale de los eventos del turno (`ocupado`, `libre`, `sin-cupo`, `caida`).
- **Cuentas de Codex:** `chatgpt` (login oficial por dispositivo en `codex-cuentas/<id>/`, 700, que es su `CODEX_HOME`) y `clave-openai` (llavero; va por entorno solo al proceso del turno). Ningún agente lee `claude-cuentas/` ni `codex-cuentas/` (E3).
- **`mcp_modo` en la configuración (Code Mode):** `"directo"` (por defecto: 25 herramientas del catálogo; desde el 9-dic suma `estado`, `estado_reemplazar`, `handoff` y `handoff_guardar` y, con el pedido 7, las del equipo: `ver_equipo`, `ver_conexiones` (ecosistema isla y app: las conexiones, su estado y quién usa cada una, sin claves), `capacidades` (fase C1), `ver_ficha`, `ver_tareas`, `crear_agente`, `editar_agente`, `duplicar_agente`, `pausar_agente`, `reanudar_agente`, `quitar_agente` y `quitar_tarea`. Lo que un agente propone sin un pedido del dueño llega como borrador, una propuesta `pr-…` que la ventana confirma con `POST /v1/plan` y aprobar) o `"plan"` (2 herramientas, `buscar` y `ejecutar`, con un plan declarativo en JSON). No se cambia a `plan` sin la medición (`pruebas/medir_mcp.py`). No ejecuta código del modelo.
- **Servidor MCP "eco":** `eco mcp` por stdio (JSON-RPC 2.0), lo lanza el motor desde el perfil del agente. La identidad sale del lanzamiento (`ECO_AGENTE`), nunca de un argumento. Cada llamada pasa por la misma política; lo negado queda en `registro/mcp.log`.
- **Puente de Telegram (`canal_via: "puente"`):** para los motores sin canal oficial. Lista de permitidos (E10), marcas de sistema neutralizadas (E8), topes de E14: 30 mensajes por hora, texto de hasta 8000 caracteres, adjuntos de hasta 10 MB y solo tipos permitidos.

## 20. Fase 9
- **Modo asistente:** con la app recién instalada todavía no hay `config.json`. En ese estado el servicio atiende solo `servidor.RUTAS_ASISTENTE`: estado, motores, asistente, plantillas, telegram, credenciales, plan y eventos. El resto responde 409 `{"error", "modo": "asistente"}`. En cuanto el plan deja el equipo pasa al modo normal, sin reiniciar.
- **La app y el núcleo** (comandos de Tauri, no rutas HTTP). La ventana los llama con `invoke`:
  - `nucleo_conexion` → `{puerto, arrancando, error}`;
  - `nucleo_llave` → la llave del dueño, leída del llavero en el momento; nunca va a un registro;
  - `actualizacion_buscar` → `{version, notas}` o `null`;
  - `actualizacion_instalar`: verifica la firma, instala y reinicia;
  - `app_desinstalar {borrarCredenciales}` → `{carpeta, app_en_papelera}`.
- **`POST /v1/equipo/exportar`:**
  - **Entrada:** `{"memoria"?: bool}`.
  - **Salida:** 200, `{ruta, huella, archivos, memoria}`. El paquete queda en `<raíz>/exportados/equipo-<slug>-<fecha>.agentesnexo` (600). Lleva la configuración sin `raiz` ni `pruebas` y las tareas fijas; la memoria (cerebro y memoria de cada agente, sin handoffs) solo si se marca. `huella` es el sha256 del paquete.
  - **Errores:** 422 si algo tiene forma de credencial. El mensaje dice el archivo y la clase, nunca el valor, y no se exporta nada.
- **`POST /v1/equipo/importar`:**
  - **Entrada:** `{"ruta": "<archivo .agentesnexo>"}`.
  - **Comprobaciones:** rutas conocidas, sin enlaces ni `..`, topes de tamaño, sumas del manifiesto, escáner de credenciales y `config.validar`.
  - **Salida:** 202, `{propuesta, plan, huella, permisos: [{agente, nivel, herramientas, escritura, admin}], memoria, empresa}`. No cambia nada hasta que el dueño aprueba el plan (6). Al aprobar se comprueba de nuevo que el paquete es el mismo, por su huella.
  - **Errores:** 422 si el paquete no pasa alguna comprobación.
  - **Pendiente:** la memoria del paquete todavía no se copia al importar, solo se cuenta.
- **E5:** `SUMAS-CATALOGO.json`, generado al armar la versión con `eco actualizar --sumar-catalogo`, lleva el sha256 del catálogo de herramientas y de las skills de fábrica. `eco servicio correr` no arranca si una suma no coincide o si sobra o falta un archivo: sale con código 3 y lo anota en `registro/servicio.log`.

