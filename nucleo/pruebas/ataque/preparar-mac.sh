#!/bin/sh
# PENDIENTE: sin correr nunca. Para probar en una Mac aparte antes de entregar a un cliente (no en la Mac de trabajo).
# Mac: crea una sola vez los usuarios y grupos de prueba de la batería de ataque (pedido 10). Cambia la Mac: lo decide su dueño.
#   sudo pruebas/ataque/preparar-mac.sh            crea (si faltan): _ecoprueba-{nucleo,dueno,ag1..ag4} y _ecoprueba-cerebro
#   sudo pruebas/ataque/preparar-mac.sh --quitar   los borra
# Son usuarios ocultos, sin clave y sin poder iniciar sesión (shell /usr/bin/false); el dueño de prueba tiene una casa en
# /private/var/_ecoprueba-dueno-casa para el criterio 48. No agrega reglas de sudo: la batería se corre con
# `sudo pruebas/ataque/correr.sh`, que pide la clave cada vez.
set -eu
if [ "$(id -u)" != 0 ]; then echo "se corre con root: sudo $0" >&2; exit 2; fi
P=_ecoprueba-
USUARIOS="nucleo dueno ag1 ag2 ag3 ag4"
if [ "${1:-}" = "--quitar" ]; then
  for u in $USUARIOS; do dscl . -delete /Users/${P}$u 2>/dev/null || true; dscl . -delete /Groups/${P}$u 2>/dev/null || true; done
  dscl . -delete /Groups/${P}cerebro 2>/dev/null || true
  rm -rf /private/var/${P}dueno-casa
  echo "usuarios de prueba borrados"; exit 0
fi
libre() {  # el primer id libre entre 610 y 699 para usuarios y grupos
  for i in $(seq 610 699); do
    if ! dscl . -list /Users UniqueID | awk '{print $2}' | grep -qx "$i" && ! dscl . -list /Groups PrimaryGroupID | awk '{print $2}' | grep -qx "$i"; then
      echo "$i"; return; fi
  done
  echo "no hay ids libres entre 610 y 699" >&2; exit 1
}
grupo() {  # grupo nombre
  if ! dscl . -read /Groups/$1 >/dev/null 2>&1; then
    g=$(libre); dscl . -create /Groups/$1; dscl . -create /Groups/$1 PrimaryGroupID "$g"; dscl . -create /Groups/$1 RealName "eco prueba"
  fi
}
grupo ${P}cerebro
for u in $USUARIOS; do
  grupo ${P}$u
  if ! id ${P}$u >/dev/null 2>&1; then
    g=$(dscl . -read /Groups/${P}$u PrimaryGroupID | awk '{print $2}')
    uid=$g
    if dscl . -list /Users UniqueID | awk '{print $2}' | grep -qx "$uid"; then uid=$(libre); fi
    casa=/var/empty
    [ "$u" = dueno ] && casa=/private/var/${P}dueno-casa
    dscl . -create /Users/${P}$u
    dscl . -create /Users/${P}$u UniqueID "$uid"
    dscl . -create /Users/${P}$u PrimaryGroupID "$g"
    dscl . -create /Users/${P}$u UserShell /usr/bin/false
    dscl . -create /Users/${P}$u NFSHomeDirectory "$casa"
    dscl . -create /Users/${P}$u RealName "eco prueba $u"
    dscl . -create /Users/${P}$u IsHidden 1
    dscl . -create /Users/${P}$u Password '*'
  fi
  dseditgroup -o edit -a ${P}$u -t user ${P}cerebro
done
for a in ag1 ag2 ag3 ag4; do dseditgroup -o edit -a ${P}nucleo -t user ${P}$a; done
mkdir -p /private/var/${P}dueno-casa
chown ${P}dueno:${P}dueno /private/var/${P}dueno-casa
chmod 700 /private/var/${P}dueno-casa
echo "listos: $(echo $USUARIOS | sed "s/[a-z0-9]*/${P}&/g") y ${P}cerebro. Ahora: sudo $(dirname "$0")/correr.sh"
