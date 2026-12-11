# Etapa 0: supuestos comprobados contra Claude Code real

15-nov-2026, Claude Code 2.1.323, macOS (Darwin 27.2). Sesiones de prueba en una carpeta temporal, con su propia carpeta de configuración, su propio servidor de tmux (`tmux -L ecoprueba`), modelo Haiku y la llave de prueba leída de su archivo (no se copió). Sin Telegram. Gasto: unos 12 turnos cortos. El puente de Telegram de la sesión principal siguió VIVO en todo momento.

| # | Supuesto | Resultado | Evidencia | Efecto en el kit |
|---|---|---|---|---|
| 1 | El modo `dontAsk` niega sin preguntar y las negaciones ganan | **Confirmado**, con un matiz | Leer `credenciales/` con Read: "File is in a directory that is denied by your permission settings". `cat` del mismo archivo por Bash: negado también (la negación de lectura alcanza a `cat`). `tmux ls`: negado. Una orden con tubería sin permiso: "denied because Claude Code is running in don't ask mode". **Matiz:** `uname`, que no estaba en la lista, se ejecutó: Claude Code deja pasar por su cuenta algunas órdenes de solo lectura | El hook de permisos es la autoridad: decide cada acción de forma explícita (permitir, prohibir o pedir). Las reglas de negación del perfil quedan como segunda capa |
| 2 | Carpeta de configuración común sin cuenta iniciada, con la llave por variable de entorno; dos sesiones conviven | **Confirmado** (con una sola llave de prueba; dos llaves distintas, sin probar) | Dos sesiones vivas en la misma carpeta; la huella de la llave de cada proceso coincide con la del archivo | Como en el diseño. **Hallazgo:** una carpeta de configuración nueva muestra la pantalla de bienvenida (tema, confianza en la carpeta) y la sesión queda detenida. Se evita sembrando `.claude.json` con `hasCompletedOnboarding`, `theme` y `hasTrustDialogAccepted` por carpeta de agente: lo hace el paso 3 del instalador |
| 3 | Dos bots con `TELEGRAM_STATE_DIR` distinto | **Pendiente: bots de prueba** | El plugin 0.0.7 lee `TELEGRAM_STATE_DIR` (visto en su código) | — |
| 4 | `SendMessage` nativo entre sesiones de la misma carpeta de configuración | **Confirmado** | `ListAgents` mostró a la otra sesión; el mensaje llegó ("Message from @coord-cd") | Queda permitido para consultas cortas |
| 5 | Señales de "agente libre" | **Confirmado** para libre y ocupado; "sin cupo" y "pide permiso", sin capturar | `sessions/<pid>.json` trae `status` (`idle`, `busy`), `cwd` y `name`; con turno en curso la última línea dice `esc to interrupt`. En un caso el archivo dijo `busy` unos segundos con la pantalla libre | `claude_estado` exige las dos señales (archivo y pantalla) y, si se contradicen, espera |
| 6 | Sandbox de Claude Code para negar lecturas a lo que lanza Bash | **Sin probar** | — | La separación entre agentes sigue declarada "de mejor esfuerzo" |
| 7 | Las órdenes de Bash heredan la llave del modelo | **No la heredan** | Un script permitido contó 0 variables `CLAUDE_CODE_OAUTH_TOKEN` en su entorno | Mejor de lo supuesto. La llave sigue visible en el entorno del proceso de Claude para otro proceso del mismo usuario |
| 8 | Un hook `SessionStart` reinyecta el handoff después de `/clear` | **Confirmado** | Tras `/clear`, la sesión citó literal el texto que imprimió el hook | La limpieza nocturna usa el hook; ya no teclea el pedido de rehidratación |
| 9 | Un hook `PreToolUse` bloquea con mensaje y deja pasar un `una-vez`, en modo `dontAsk` | **Confirmado** | Con "deny": el agente recibió "Bloqueado. Pedido P-8 enviado al coordinador..." y siguió con lo demás. Con "allow": una orden fuera de la lista se ejecutó. Una negación del perfil (`tmux`) ganó aunque el hook dijera "allow" | El circuito de permisos se construye como en 2.15 |
| 10 | Arranque con clave de API de Console | **Sin probar** (opcional; no hay clave de prueba) | — | `llave_tipo: api` queda implementado y marcado sin probar |

## Otros datos medidos
- **Memoria:** 315 a 349 MB por sesión recién abierta (el diseño estimaba 1 a 1,5 GB; falta medir una sesión con horas de uso).
- **Carpeta de memoria de un agente:** `projects/<ruta real de su carpeta con cada carácter no alfanumérico cambiado por un guion>/memory/`.
- **Servidor de tmux propio:** las pruebas usaron `tmux -L <nombre>`, que separa por completo estas sesiones de cualquier otra sesión de tmux del usuario. El kit lo adopta (`tmux -L eco-<empresa>`).
- **Versión mínima de Claude Code:** 2.1.323 (la probada).
