# Tanda de Windows de la fase 4 (ver TANDA.md). Correr en PowerShell, SIN ser administrador, desde la raíz del repositorio.
# No imprime ninguna llave. Cada instalación pide confirmación.
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$py = "$repo\nucleo\python\python.exe"
function Paso($t) { Write-Host "`n== $t ==" }
function Confirmar($t) { $r = Read-Host "$t (s/n)"; return $r -eq "s" }

Paso "0. Máquina"
Get-ComputerInfo -Property OsName, OsVersion, CsTotalPhysicalMemory | Format-List
"usuario: $env:USERDOMAIN\$env:USERNAME"

Paso "1. Instalaciones (con confirmación)"
if (-not (Test-Path $py) -and (Confirmar "Bajar Python embebido 3.12.16 (python-build-standalone 20261124)")) {
  $base = "https://github.com/astral-sh/python-build-standalone/releases/download/20261124"
  $arch = "cpython-3.12.16+20261124-x86_64-pc-windows-msvc-install_only.tar.gz"
  Invoke-WebRequest "$base/$arch" -OutFile "$env:TEMP\$arch"
  Invoke-WebRequest "$base/SHA256SUMS" -OutFile "$env:TEMP\SHA256SUMS"
  $esperado = (Select-String -Path "$env:TEMP\SHA256SUMS" -Pattern ([regex]::Escape($arch))).Line.Split(" ")[0]
  $real = (Get-FileHash "$env:TEMP\$arch" -Algorithm SHA256).Hash.ToLower()
  if ($esperado -ne $real) { throw "SHA-256 del Python no coincide" }
  tar -xzf "$env:TEMP\$arch" -C "$repo\nucleo"
}
if (-not (Get-Command cargo -ErrorAction SilentlyContinue) -and (Confirmar "Instalar Rust (rustup, perfil mínimo)")) {
  Invoke-WebRequest https://win.rustup.rs/x86_64 -OutFile "$env:TEMP\rustup-init.exe"; & "$env:TEMP\rustup-init.exe" -y --profile minimal
  $env:Path += ";$env:USERPROFILE\.cargo\bin"
}
if (-not (Get-Command claude -ErrorAction SilentlyContinue) -and (Confirmar "Instalar Claude Code (instalador oficial)")) { irm https://claude.ai/install.ps1 | iex }
if (-not (Get-Command ollama -ErrorAction SilentlyContinue) -and (Confirmar "Instalar Ollama (instalador oficial: https://ollama.com/download/windows)")) {
  Invoke-WebRequest https://ollama.com/download/OllamaSetup.exe -OutFile "$env:TEMP\OllamaSetup.exe"; & "$env:TEMP\OllamaSetup.exe" /SILENT
}

Paso "2. Compilar el anfitrión"
Push-Location "$repo\anfitrion"; cargo build --release; Pop-Location
New-Item -ItemType Directory -Force "$repo\nucleo\bin" | Out-Null
Copy-Item "$repo\anfitrion\target\release\eco-anfitrion.exe" "$repo\nucleo\bin\" -Force
cargo clippy --manifest-path "$repo\anfitrion\Cargo.toml" -- -D warnings

Paso "3. Pruebas unitarias con ECO_SESIONES=anfitrion"
$env:ECO_SESIONES = "anfitrion"
& $py -m unittest discover -s "$repo\nucleo\pruebas\unitarias" 2>&1 | Select-Object -Last 4

Paso "4. Raíz e icacls"
& $py -c "import sys; sys.path.insert(0, r'$repo\nucleo'); from eco_kit.win import rutas; c, a = rutas.probar_raiz(); print('carpeta:', c); print(a); print('solo del usuario:', rutas.solo_del_usuario(a))"

Paso "5-7. Motor real, aislamiento y anfitrión muerto"
if (Confirmar "Correr las pruebas con Claude Code real (6 turnos de haiku)") {
  & $py "$repo\nucleo\pruebas\instalacion\prueba_motor_real.py"
  & $py "$repo\nucleo\pruebas\instalacion\prueba_aislamiento.py"
}
& $py "$repo\nucleo\pruebas\instalacion\prueba_anfitrion_muerto.py"

Paso "8. Puertos en escucha (E1)"
Get-NetTCPConnection -State Listen | Where-Object { (Get-Process -Id $_.OwningProcess).ProcessName -match "python|eco-anfitrion" } |
  Select-Object LocalAddress, LocalPort, OwningProcess, @{n="Proceso";e={(Get-Process -Id $_.OwningProcess).ProcessName}} | Format-Table
netstat -ano | Select-String "LISTENING"

Paso "9. Permisos de la tubería"
Get-ChildItem \\.\pipe\ | Where-Object Name -like "agentesnexo-*" | ForEach-Object { $_.FullName; (Get-Acl $_.FullName).Access | Format-Table IdentityReference, FileSystemRights, AccessControlType }

Paso "10. embeddinggemma con 500 notas, solo CPU"
$env:OLLAMA_NUM_GPU = "0"
& $py "$repo\spikes\s11-buscador-significado\scripts\generar_notas.py"
& $py "$repo\spikes\s11-buscador-significado\scripts\medir.py" embeddinggemma

Paso "11. Llave de prueba en los registros"
(Get-ChildItem -Recurse "$env:TEMP\eco*" -Include *.log -ErrorAction SilentlyContinue | Select-String "llave-falsa-de-prueba").Count
