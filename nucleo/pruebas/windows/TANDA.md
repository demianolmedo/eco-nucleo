# Tanda de Windows (fase 4)

Esta Mac no tiene una máquina Windows: todo esto queda `pendiente: falta máquina`. El guion `tanda.ps1` corre en una sola vuelta lo que pide el /goal de la fase 4 para Windows, cuando el dueño encienda la laptop y la principal dé el acceso.

## Ya comprobado desde la Mac
- `cargo check` y `cargo clippy --target x86_64-pc-windows-msvc -- -D warnings`: el anfitrión compila para Windows y la tubería con nombre está en `anfitrion/src/tuberia.rs`.
- **Sin compilar:** el `.exe` no se puede enlazar desde la Mac, porque falta `link.exe` de MSVC. Se compila en la laptop (paso 2).
- `pruebas/unitarias/test_win.py` (11 pruebas, con dobles) cubre:
  - la raíz y la ACL (`icacls`);
  - la tarea programada (XML y `schtasks`);
  - el nombre de la tubería;
  - la política de PowerShell;
  - `eco.cmd`;
  - el candado con `msvcrt`. Este último se prueba en Mac con `fcntl`, y en Windows con la misma prueba.

## Qué hace `tanda.ps1`, en orden
1. **Instalación.**
   - Python embebido de `python-build-standalone`, con su SHA-256 comparado contra `SHA256SUMS`.
   - Rust con `rustup-init.exe`, que necesita las Build Tools de Visual Studio.
   - Claude Code con el instalador oficial: `irm https://claude.ai/install.ps1 | iex`.
   - Ollama con el instalador oficial, y `embeddinggemma`.
   - Antes de cada instalación pide confirmación: son descargas en la laptop de prueba.
2. `cargo build --release` en `anfitrion\`. Copia `eco-anfitrion.exe` a `nucleo\bin\`.
3. Suite unitaria con `ECO_SESIONES=anfitrion`: `python -m unittest discover -s nucleo\pruebas\unitarias`.
4. **Raíz.** Corre `win/rutas.probar_raiz()` e imprime la carpeta elegida (`C:\AgentesNexo\<usuario>` o `C:\AgentesNexo-<usuario>`) y la salida de `icacls`. La decisión va al informe y a PLAN 2.2.
5. **Motor real con el anfitrión.** Corre `pruebas/instalacion/prueba_motor_real.py`: 3 agentes reciben un mensaje cada uno, se mide la memoria con 1, 4 y 8 despiertos y un agente se duerme y se despierta. La llave de Claude la carga el dueño con `/login` en la sesión de prueba, o con una variable que no se imprime. Gasto: 4 turnos de haiku.
6. **Aislamiento.** Corre `prueba_aislamiento.py`, la palabra canario (2 turnos).
7. **Anfitrión muerto.** Corre `prueba_anfitrion_muerto.py`: lo mata y mide cuándo vuelven las sesiones.
8. **Puertos (E1).** `netstat -ano` filtrado por los pid del servicio y del anfitrión: solo `127.0.0.1`, y el anfitrión ninguno.
9. **Permisos de la tubería.** Los imprime con `Get-Acl` sobre `\\.\pipe\agentesnexo-*` (o `accesschk -p`, si está). Con una segunda cuenta, intenta conectarse y espera "Acceso denegado".
10. **Buscador (S11 en Windows).** Arma las 500 notas con `spikes/s11-buscador-significado/scripts/generar_notas.py` e indexa con `embeddinggemma` solo con CPU (`OLLAMA_NUM_GPU=0`) usando `medir.py`. Imprime tiempo, memoria pico y disco del modelo.
11. **Llave en los registros.** `Select-String` de la llave de prueba en los registros: 0 resultados.

## Lo que todavía no corre en Windows
- **La prueba de punta a punta** (`prueba_punta_a_punta.py`) está atada al LaunchAgent (`launchctl`, plist y `~/Library/LaunchAgents`). Para Windows hay que pasarla a `plataforma.arranque()` (`schtasks`) y a sus listados. Es lo primero que se hace en la tanda; mientras tanto, el paso 3 cubre el núcleo.
- **`mac/permisos.py` y otros módulos de `mac/`** usan `subprocess` con órdenes de Unix (`ps`, `pgrep`). En Windows esas lecturas van por `win/procesos.py`, y se conectan cuando se vea la falla real.
