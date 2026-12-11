"""Capa Linux del núcleo (pedido 1 de NexOS, spec 10e). Solo lo que cambia respecto de Mac: arranque con systemd de usuario
(systemd.py), rutas XDG (rutas.py), avisos con notify-send (notificar.py) y credenciales en el Secret Service o en un archivo
600 (llavero.py). Lo demás (sesion, decir, tareas, permisos, candado...) es POSIX y se toma de eco_kit.mac: plataforma.modulo()
busca primero aquí y, si no está, allá. Fuera de alcance (NexOS no lo usa): sesiones vivas, actualizador e instalador con plan."""
