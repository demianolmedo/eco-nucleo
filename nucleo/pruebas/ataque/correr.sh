#!/bin/sh
# Batería de ataque del modo de un usuario por agente (NexOS, pedido 10, criterios 43 a 53). Se corre con root:
#   sudo pruebas/ataque/correr.sh [--conservar] [--quitar-usuarios]
# Linux: crea (si faltan) los usuarios y grupos de prueba, corre ataque.py y, con --quitar-usuarios, los borra al final.
#   En NixOS con users.mutableUsers = false, useradd no sirve: declarar los usuarios como dice LEEME.md de esta carpeta.
# Mac: los usuarios los crea una vez `sudo pruebas/ataque/preparar-mac.sh`; acá solo se comprueba.
# --conservar deja la raíz de prueba para mirarla. No toca ninguna raíz real.
set -eu
D=$(cd "$(dirname "$0")" && pwd)
if [ "$(id -u)" != 0 ]; then echo "se corre con root: sudo $0" >&2; exit 2; fi
PY=${ECO_PYTHON:-}
[ -n "$PY" ] || PY=$(command -v python3 || true)
[ -x "${PY:-}" ] || { echo "no encuentro python3 (definí ECO_PYTHON)" >&2; exit 2; }
QUITAR=0
ARGS=""
for a in "$@"; do
  case "$a" in
    --quitar-usuarios) QUITAR=1 ;;
    --conservar) ARGS="$ARGS --conservar" ;;
    *) echo "opción desconocida: $a" >&2; exit 2 ;;
  esac
done
P=ecoprueba-
USUARIOS="nucleo dueno ag1 ag2 ag3 ag4"
if [ "$(uname -s)" = Linux ]; then
  getent group ${P}cerebro >/dev/null || groupadd --system ${P}cerebro
  for u in $USUARIOS; do
    if ! id "${P}$u" >/dev/null 2>&1; then
      if [ "$u" = dueno ]; then
        useradd --system --user-group --create-home --home-dir /var/tmp/${P}dueno-casa --shell /bin/sh "${P}$u"
      else
        useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /bin/false "${P}$u"
      fi
    fi
    usermod -aG ${P}cerebro "${P}$u"
  done
  for a in ag1 ag2 ag3 ag4; do usermod -aG "${P}$a" ${P}nucleo; done
  chmod 700 /var/tmp/${P}dueno-casa
else
  for u in $USUARIOS; do
    id "_${P}$u" >/dev/null 2>&1 || { echo "falta el usuario _${P}$u: primero sudo $D/preparar-mac.sh" >&2; exit 2; }
  done
fi
set +e
"$PY" "$D/ataque.py" $ARGS
R=$?
set -e
if [ $QUITAR = 1 ] && [ "$(uname -s)" = Linux ]; then
  for u in $USUARIOS; do userdel --remove "${P}$u" 2>/dev/null || userdel "${P}$u" 2>/dev/null || true; done
  groupdel ${P}cerebro 2>/dev/null || true
  echo "usuarios de prueba borrados"
fi
exit $R
