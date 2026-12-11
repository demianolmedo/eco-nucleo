//! eco-anfitrion: el anfitrión de sesiones de AgentesNexo (fase 4). Reemplaza a tmux.
//!
//! Uso: eco-anfitrion --conducto <ruta>
//!   Mac/Linux: <ruta> es un socket Unix; su carpeta tiene que ser del usuario y estar en 700. El socket queda en 600 y
//!   solo se atiende a procesos del mismo usuario (getpeereid). Windows: <ruta> es el nombre de una tubería
//!   (\\.\pipe\...), con un descriptor de seguridad que solo deja entrar al usuario y sin clientes remotos.
//! No abre ningún puerto de red (E1). Si muere, mueren sus sesiones: el latido del núcleo lo vuelve a levantar.
mod pantalla;
mod protocolo;
mod sesiones;

use protocolo::{Pedido, Respuesta};
use sesiones::Sesiones;
use std::io::{BufRead, BufReader, Read, Write};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

/// Conexiones atendidas a la vez (E14).
pub const CONEXIONES_MAX: usize = 32;

/// Cuenta de conexiones abiertas: devuelve None si ya se llegó al tope.
pub fn tomar_cupo(activas: &Arc<AtomicUsize>) -> Option<()> {
    if activas.fetch_add(1, Ordering::SeqCst) >= CONEXIONES_MAX {
        activas.fetch_sub(1, Ordering::SeqCst);
        return None;
    }
    Some(())
}

pub fn atender(ses: &Sesiones, linea: &[u8]) -> (Respuesta, bool) {
    let p: Pedido = match serde_json::from_slice(linea) {
        Ok(p) => p,
        Err(_) => return (Respuesta::mal("pedido inválido"), false), // sin repetir lo recibido
    };
    let r = match p {
        Pedido::Nueva { nombre, orden, entorno, cwd, ancho, alto } => {
            match ses.nueva(&nombre, &orden, &entorno, cwd.as_deref(), ancho.unwrap_or(sesiones::ANCHO), alto.unwrap_or(sesiones::ALTO)) {
                Ok(pid) => Respuesta { pid: Some(pid), ..Respuesta::bien() },
                Err(e) => Respuesta::mal(e),
            }
        }
        Pedido::Existe { nombre } => Respuesta { existe: Some(ses.existe(&nombre)), ..Respuesta::bien() },
        Pedido::Matar { nombre } => Respuesta { existe: Some(ses.matar(&nombre)), ..Respuesta::bien() },
        Pedido::Capturar { nombre, colores } => match ses.capturar(&nombre, colores) {
            Some(t) => Respuesta { texto: Some(t), ..Respuesta::bien() },
            None => Respuesta::mal("no existe esa sesión"),
        },
        Pedido::Pegar { nombre, texto } => match ses.pegar(&nombre, &texto) {
            Ok(()) => Respuesta::bien(),
            Err(e) => Respuesta::mal(e),
        },
        Pedido::Teclas { nombre, teclas } => match ses.teclas(&nombre, &teclas) {
            Ok(()) => Respuesta::bien(),
            Err(e) => Respuesta::mal(e),
        },
        Pedido::Lista => Respuesta { sesiones: Some(ses.lista()), ..Respuesta::bien() },
        Pedido::Pid { nombre } => match ses.pid(&nombre) {
            Some(pid) => Respuesta { pid: Some(pid), ..Respuesta::bien() },
            None => Respuesta::mal("no existe esa sesión"),
        },
        Pedido::Salud => Respuesta {
            version: Some(env!("CARGO_PKG_VERSION").into()),
            protocolo: Some(protocolo::VERSION_PROTOCOLO),
            sesiones: Some(ses.lista()),
            pid: Some(std::process::id()),
            ..Respuesta::bien()
        },
        Pedido::Apagar => return (Respuesta::bien(), true),
    };
    (r, false)
}

/// Atiende una conexión: una línea JSON por pedido, una por respuesta. Devuelve true si pidieron apagar.
pub fn conversar<S: Read + Write>(ses: &Sesiones, flujo: S) -> bool {
    let mut lector = BufReader::new(flujo);
    loop {
        let mut linea = Vec::new();
        match (&mut lector).take(protocolo::LINEA_MAX as u64 + 1).read_until(b'\n', &mut linea) {
            Ok(0) | Err(_) => return false,
            Ok(_) => {}
        }
        let (resp, apagar) = if linea.len() > protocolo::LINEA_MAX {
            (Respuesta::mal("pedido demasiado grande"), false)
        } else {
            atender(ses, &linea)
        };
        let mut salida = serde_json::to_vec(&resp).unwrap_or_else(|_| b"{\"ok\":false}".to_vec());
        salida.push(b'\n');
        let w = lector.get_mut();
        if w.write_all(&salida).and_then(|_| w.flush()).is_err() {
            return false;
        }
        if apagar || linea.len() > protocolo::LINEA_MAX {
            return apagar;
        }
    }
}

fn argumento(nombre: &str) -> Option<String> {
    let a: Vec<String> = std::env::args().collect();
    a.iter().position(|x| x == nombre).and_then(|i| a.get(i + 1).cloned())
}

#[cfg(unix)]
fn servir(conducto: &str, ses: Sesiones) -> Result<(), String> {
    use std::os::unix::fs::{MetadataExt, PermissionsExt};
    use std::os::unix::io::AsRawFd;
    use std::os::unix::net::{UnixListener, UnixStream};
    let ruta = std::path::Path::new(conducto);
    let dir = ruta.parent().ok_or("conducto sin carpeta")?;
    let md = std::fs::metadata(dir).map_err(|_| "la carpeta del conducto no existe")?;
    let yo = unsafe { libc::getuid() };
    if md.uid() != yo || md.mode() & 0o077 != 0 {
        return Err("la carpeta del conducto tiene que ser del usuario y estar en 700".into());
    }
    if ruta.exists() {
        if UnixStream::connect(ruta).is_ok() {
            return Err("ya hay un anfitrión atendiendo en ese conducto".into());
        }
        std::fs::remove_file(ruta).map_err(|_| "no pude quitar el conducto viejo")?;
    }
    let viejo = unsafe { libc::umask(0o177) };
    let escucha = UnixListener::bind(ruta).map_err(|e| format!("bind: {}", e))?;
    unsafe { libc::umask(viejo) };
    std::fs::set_permissions(ruta, std::fs::Permissions::from_mode(0o600)).map_err(|_| "chmod del conducto")?;
    eprintln!("{} anfitrion: atendiendo (pid {})", sesiones::ahora(), std::process::id());
    let activas = Arc::new(AtomicUsize::new(0));
    for c in escucha.incoming() {
        let c = match c {
            Ok(c) => c,
            Err(_) => continue,
        };
        let (mut uid, mut gid) = (u32::MAX, u32::MAX);
        let r = unsafe { libc::getpeereid(c.as_raw_fd(), &mut uid, &mut gid) };
        if r != 0 || uid != yo {
            eprintln!("{} anfitrion: conexión rechazada (otro usuario)", sesiones::ahora());
            continue;
        }
        if tomar_cupo(&activas).is_none() {
            let mut c = c;
            let _ = c.write_all(b"{\"ok\":false,\"error\":\"demasiadas conexiones\"}\n");
            continue;
        }
        let (ses2, act2, ruta2) = (ses.clone(), activas.clone(), ruta.to_path_buf());
        std::thread::spawn(move || {
            let apagar = conversar(&ses2, c);
            act2.fetch_sub(1, Ordering::SeqCst);
            if apagar {
                ses2.matar_todas();
                let _ = std::fs::remove_file(&ruta2);
                eprintln!("{} anfitrion: apagado a pedido", sesiones::ahora());
                std::process::exit(0);
            }
        });
    }
    Ok(())
}

#[cfg(windows)]
mod tuberia;

#[cfg(windows)]
fn servir(conducto: &str, ses: Sesiones) -> Result<(), String> {
    tuberia::servir(conducto, ses)
}

/// Sin sesiones durante este tiempo, el anfitrión se cierra solo (el núcleo lo levanta de nuevo con la próxima `nueva`).
const VACIO_MAX_S: u64 = 600;

/// Vigía propio: se cierra si quedó vacío mucho tiempo o si le borraron el conducto (la raíz ya no existe).
fn vigia(ses: Sesiones, conducto: String) {
    use std::sync::atomic::Ordering as O;
    std::thread::spawn(move || loop {
        std::thread::sleep(std::time::Duration::from_secs(15));
        let ahora = sesiones::segundos();
        if ses.lista().is_empty() {
            let desde = ses.vacio_desde.load(O::SeqCst);
            if desde == 0 {
                ses.vacio_desde.store(ahora, O::SeqCst);
            } else if ahora.saturating_sub(desde) >= VACIO_MAX_S {
                eprintln!("{} anfitrion: sin sesiones hace {} s: me cierro", sesiones::ahora(), VACIO_MAX_S);
                let _ = std::fs::remove_file(&conducto);
                std::process::exit(0);
            }
        } else {
            ses.vacio_desde.store(0, O::SeqCst);
        }
        #[cfg(unix)]
        if !std::path::Path::new(&conducto).exists() {
            eprintln!("{} anfitrion: me borraron el conducto: me cierro", sesiones::ahora());
            ses.matar_todas();
            std::process::exit(0);
        }
    });
}

fn main() {
    let conducto = match argumento("--conducto") {
        Some(c) => c,
        None => {
            eprintln!("uso: eco-anfitrion --conducto <ruta>");
            std::process::exit(2);
        }
    };
    if std::env::args().any(|a| a == "--version") {
        println!("{}", env!("CARGO_PKG_VERSION"));
        return;
    }
    let ses = Sesiones::default();
    vigia(ses.clone(), conducto.clone());
    if let Err(e) = servir(&conducto, ses) {
        eprintln!("{} anfitrion: {}", sesiones::ahora(), e);
        std::process::exit(1);
    }
}
