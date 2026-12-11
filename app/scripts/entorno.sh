# Rust local del repositorio (no toca ~/.rustup ni el PATH global). Uso: source scripts/entorno.sh
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/../.." && pwd)"
export RUSTUP_HOME="$RAIZ/herramientas/rustup" CARGO_HOME="$RAIZ/herramientas/cargo"
export PATH="$CARGO_HOME/bin:$PATH"
