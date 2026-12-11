"""Rutas en Linux según XDG (https://specifications.freedesktop.org/basedir-spec/latest/).

- Raíz del equipo: $XDG_DATA_HOME/AgentesNexo/<slug>/ (por defecto ~/.local/share/AgentesNexo/<slug>/), con la carpeta
  AgentesNexo en 700 y del usuario. En Mac es /Users/Shared/AgentesNexo-<usuario>/: en Linux no hay una carpeta compartida
  con sticky bit equivalente que todas las distribuciones traigan, y la casa del usuario ya es solo suya.
- Unidades de systemd de usuario: $XDG_CONFIG_HOME/systemd/user/ (por defecto ~/.config/systemd/user/).
Una variable XDG con una ruta relativa no vale (lo dice la especificación): se usa la de por defecto."""
import os, pwd


def casa():
    return pwd.getpwuid(os.getuid()).pw_dir  # la carpeta real del usuario, aunque HOME esté cambiado (igual que mac/launchd.py)


def _xdg(variable, por_defecto):
    v = os.environ.get(variable, "")
    return v if os.path.isabs(v) else os.path.join(casa(), por_defecto)


def datos():
    return _xdg("XDG_DATA_HOME", os.path.join(".local", "share"))


def config():
    return _xdg("XDG_CONFIG_HOME", ".config")


def carpeta_usuario(usuario=None):
    """La carpeta de equipos del usuario. `usuario` se acepta por la misma firma que en Mac y Windows, pero en Linux la
    carpeta está en la casa de quien corre: no se arma la de otro."""
    if usuario and usuario != pwd.getpwuid(os.getuid()).pw_name:
        return os.path.join(pwd.getpwnam(usuario).pw_dir, ".local", "share", "AgentesNexo")
    return os.path.join(datos(), "AgentesNexo")


def raiz_por_defecto(slug, usuario=None):
    return os.path.join(carpeta_usuario(usuario), slug)


def crear_carpeta_usuario():
    c = carpeta_usuario()
    os.makedirs(c, mode=0o700, exist_ok=True)
    if os.stat(c).st_uid != os.getuid():
        raise PermissionError(f"{c} existe y no es de este usuario: no la uso")
    os.chmod(c, 0o700)
    return c


def unidades():
    return os.path.join(config(), "systemd", "user")


def bin_sistema():
    """Carpetas de programas del sistema que en Linux no están en /usr/bin. En NixOS, python3, git y los motores viven
    en /run/current-system/sw/bin (y los del usuario en /etc/profiles/per-user/<usuario>/bin o ~/.nix-profile/bin): sin ellas
    en el PATH, los hooks no encuentran el python3 que pide `eco`."""
    usuario = pwd.getpwuid(os.getuid()).pw_name
    return ["/run/current-system/sw/bin", f"/etc/profiles/per-user/{usuario}/bin", os.path.join(casa(), ".nix-profile", "bin"),
            "/usr/local/bin", "/usr/bin", "/bin"]
