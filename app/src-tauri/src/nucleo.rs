//! Fase 9: la app lleva adentro el Python embebido, el núcleo y el anfitrión, y no necesita nada instalado en la máquina.
//!
//! Al arrancar:
//! 1. ubica los recursos (`python/`, `nucleo/`, `nucleo-paquete/`) dentro del paquete de la app;
//! 2. le pide al núcleo la raíz del equipo (`eco servicio raiz-app`: la carpeta por usuario del aislamiento);
//! 3. la primera vez crea la llave del dueño y la guarda en el llavero del sistema; al núcleo le pasa la llave SOLO por la
//!    entrada estándar (`eco servicio iniciar --llave-stdin`), que guarda únicamente su huella;
//! 4. si ya hay equipo, entrega el paquete del núcleo que trae esta versión (`eco actualizar --desde-app`): lo verifica y
//!    lo prueba el núcleo, con vuelta atrás sola;
//! 5. arranca `eco servicio correr` y espera su puerto en `<raíz>/servicio.json`.
//!
//! La llave nunca va en argumentos de un proceso, en variables de entorno, en un registro ni en un mensaje de error.

use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

pub const SERVICIO_LLAVERO: &str = "agentesnexo.app";

#[derive(Default)]
pub struct Estado {
    pub puerto: Mutex<Option<u16>>,
    pub raiz: Mutex<Option<PathBuf>>,
    pub error: Mutex<Option<String>>,
    pub servicio: Mutex<Option<Child>>,
}

#[derive(Clone, Debug)]
pub struct Recursos {
    pub python: PathBuf,
    pub eco: PathBuf,
    pub paquete: PathBuf,
    pub bin: PathBuf,
}

impl Recursos {
    pub fn en(base: &Path) -> Recursos {
        let python = if cfg!(windows) { base.join("python").join("python.exe") } else { base.join("python").join("bin").join("python3") };
        Recursos { python, eco: base.join("nucleo").join("eco.py"), paquete: base.join("nucleo-paquete"), bin: base.join("nucleo").join("bin") }
    }

    pub fn faltan(&self) -> Vec<String> {
        [&self.python, &self.eco].iter().filter(|p| !p.exists()).map(|p| p.display().to_string()).collect()
    }
}

/// Una orden del núcleo con el Python embebido. Entorno mínimo y explícito: nada de lo heredado que pueda cambiar al motor.
fn orden_eco(r: &Recursos, raiz: Option<&Path>, args: &[&str]) -> Command {
    let mut c = Command::new(&r.python);
    c.arg("-I").arg("-B").arg(&r.eco).args(args);
    c.env_clear();
    for k in ["HOME", "USER", "LOGNAME", "TMPDIR", "LANG", "SystemRoot", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "USERNAME", "COMPUTERNAME"] {
        if let Ok(v) = std::env::var(k) {
            c.env(k, v);
        }
    }
    let sep = if cfg!(windows) { ";" } else { ":" };
    let sistema = if cfg!(windows) { std::env::var("PATH").unwrap_or_default() } else { "/usr/bin:/bin:/usr/sbin:/sbin".to_string() };
    let py_bin = r.python.parent().map(|p| p.display().to_string()).unwrap_or_default();
    c.env("PATH", format!("{}{sep}{}{sep}{sistema}", r.bin.display(), py_bin));
    c.env("PYTHONDONTWRITEBYTECODE", "1");
    if let Some(raiz) = raiz {
        c.env("ECO_RAIZ", raiz);
    }
    c
}

fn salida(mut c: Command) -> Result<String, String> {
    let s = c.stdin(Stdio::null()).output().map_err(|e| format!("no pude correr el núcleo: {e}"))?;
    if !s.status.success() {
        return Err(format!("el núcleo terminó con {}", s.status));  // sin repetir su salida: podría traer datos del usuario
    }
    Ok(String::from_utf8_lossy(&s.stdout).trim().to_string())
}

pub fn raiz_app(r: &Recursos) -> Result<PathBuf, String> {
    // solo pruebas de humo del paquete: otra raíz, para no tocar la del usuario
    if let Some(p) = std::env::var_os("ECO_APP_RAIZ").map(PathBuf::from).filter(|p| p.is_absolute()) {
        return Ok(p);
    }
    let s = salida(orden_eco(r, None, &["servicio", "raiz-app"]))?;
    let p = PathBuf::from(s.lines().last().unwrap_or_default());
    if !p.is_absolute() {
        return Err("el núcleo no devolvió una raíz absoluta".into());
    }
    Ok(p)
}

/// 64 caracteres hexadecimales al azar del sistema (32 bytes).
pub fn llave_nueva() -> Result<String, String> {
    let mut b = [0u8; 32];
    getrandom(&mut b)?;
    Ok(b.iter().map(|x| format!("{x:02x}")).collect())
}

#[cfg(unix)]
fn getrandom(b: &mut [u8]) -> Result<(), String> {
    std::fs::File::open("/dev/urandom").and_then(|mut f| f.read_exact(b)).map_err(|_| "sin fuente de azar".into())
}

#[cfg(windows)]
fn getrandom(b: &mut [u8]) -> Result<(), String> {
    use windows_sys::Win32::Security::Cryptography::{BCryptGenRandom, BCRYPT_USE_SYSTEM_PREFERRED_RNG};
    // SEGURIDAD: llamada FFI a la API del sistema; el búfer es nuestro, vive toda la llamada y su largo va exacto.
    let r = unsafe { BCryptGenRandom(std::ptr::null_mut(), b.as_mut_ptr(), b.len() as u32, BCRYPT_USE_SYSTEM_PREFERRED_RNG) }; // nosemgrep: rust.lang.security.unsafe-usage.unsafe-usage
    if r == 0 { Ok(()) } else { Err("sin fuente de azar".into()) }
}

// ---------------- llavero ----------------
/// La cuenta de la entrada: una por raíz, así dos equipos del mismo usuario no comparten llave.
pub fn cuenta_llavero(raiz: &Path) -> String {
    let mut h: u64 = 0xcbf29ce484222325; // FNV-1a: solo para distinguir raíces, no es secreto
    for b in raiz.display().to_string().bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("dueno.{h:016x}")
}

#[cfg(target_os = "macos")]
pub mod llavero {
    use super::*;
    const SECURITY: &str = "/usr/bin/security";

    /// Solo pruebas de humo del paquete: un llavero aparte (ruta a un .keychain-db), nunca el del usuario.
    fn llavero_de_prueba() -> Option<String> {
        std::env::var("ECO_APP_LLAVERO").ok().filter(|p| p.ends_with(".keychain-db"))
    }

    fn comillas(v: &str) -> String {
        format!("\"{}\"", v.replace('\\', "\\\\").replace('"', "\\\""))
    }

    pub fn leer(cuenta: &str) -> Option<String> {
        let mut c = Command::new(SECURITY);
        c.args(["find-generic-password", "-a", cuenta, "-s", SERVICIO_LLAVERO, "-w"]);
        if let Some(k) = llavero_de_prueba() {
            c.arg(k);
        }
        let s = c.stdin(Stdio::null()).stderr(Stdio::null()).output().ok()?;
        let v = String::from_utf8_lossy(&s.stdout).trim().to_string();
        (s.status.success() && !v.is_empty()).then_some(v)
    }

    /// Con `security -i`: la orden (con la llave) va por la entrada estándar, nunca en los argumentos (E3, S13).
    pub fn guardar(cuenta: &str, valor: &str) -> Result<(), String> {
        let mut p = Command::new(SECURITY).arg("-i").stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null())
            .spawn().map_err(|_| "no pude abrir el llavero".to_string())?;
        let k = llavero_de_prueba().map(|k| format!(" {}", comillas(&k))).unwrap_or_default();
        let orden = format!("add-generic-password -U -a {} -s {} -w {}{k}\n", comillas(cuenta), comillas(SERVICIO_LLAVERO), comillas(valor));
        p.stdin.take().ok_or("sin entrada")?.write_all(orden.as_bytes()).map_err(|_| "no pude escribir en el llavero".to_string())?;
        p.wait().map_err(|_| "el llavero no respondió".to_string())?;
        if leer(cuenta).as_deref() == Some(valor) { Ok(()) } else { Err("el llavero no guardó la llave".into()) }
    }

    pub fn borrar(cuenta: &str) -> bool {
        let mut c = Command::new(SECURITY);
        c.args(["delete-generic-password", "-a", cuenta, "-s", SERVICIO_LLAVERO]);
        if let Some(k) = llavero_de_prueba() {
            c.arg(k);
        }
        c.stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null()).status().map(|s| s.success()).unwrap_or(false)
    }
}

#[cfg(windows)]
pub mod llavero {
    //! Administrador de credenciales de Windows (CredWriteW/CredReadW), tipo genérico, persistencia local. Sin verificar: la
    //! tanda de Windows (falta la laptop).
    use super::*;
    use windows_sys::Win32::Security::Credentials::{CredDeleteW, CredFree, CredReadW, CredWriteW, CREDENTIALW, CRED_PERSIST_LOCAL_MACHINE, CRED_TYPE_GENERIC};

    fn ancho(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(std::iter::once(0)).collect()
    }

    fn nombre(cuenta: &str) -> Vec<u16> {
        ancho(&format!("{SERVICIO_LLAVERO}/{cuenta}"))
    }

    pub fn leer(cuenta: &str) -> Option<String> {
        let n = nombre(cuenta);
        let mut p: *mut CREDENTIALW = std::ptr::null_mut();
        // SEGURIDAD: FFI de solo lectura; el sistema reserva la credencial, se copia el blob con su largo declarado y se libera
        // con CredFree antes de salir. Ningún puntero sale de este bloque.
        unsafe { // nosemgrep: rust.lang.security.unsafe-usage.unsafe-usage
            if CredReadW(n.as_ptr(), CRED_TYPE_GENERIC, 0, &mut p) == 0 || p.is_null() {
                return None;
            }
            let c = &*p;
            let v = std::slice::from_raw_parts(c.CredentialBlob, c.CredentialBlobSize as usize).to_vec();
            CredFree(p as *const _);
            String::from_utf8(v).ok()
        }
    }

    pub fn guardar(cuenta: &str, valor: &str) -> Result<(), String> {
        let mut n = nombre(cuenta);
        let mut usuario = ancho(cuenta);
        let mut blob = valor.as_bytes().to_vec();
        // SEGURIDAD: CREDENTIALW es una estructura C plana (sin referencias de Rust): todo en cero es un valor válido.
        let mut c: CREDENTIALW = unsafe { std::mem::zeroed() }; // nosemgrep: rust.lang.security.unsafe-usage.unsafe-usage
        c.Type = CRED_TYPE_GENERIC;
        c.TargetName = n.as_mut_ptr();
        c.UserName = usuario.as_mut_ptr();
        c.CredentialBlobSize = blob.len() as u32;
        c.CredentialBlob = blob.as_mut_ptr();
        c.Persist = CRED_PERSIST_LOCAL_MACHINE;
        // SEGURIDAD: los punteros de `c` apuntan a vectores locales que siguen vivos durante la llamada.
        if unsafe { CredWriteW(&c, 0) } == 0 { // nosemgrep: rust.lang.security.unsafe-usage.unsafe-usage
            return Err("el administrador de credenciales no guardó la llave".into());
        }
        if leer(cuenta).as_deref() == Some(valor) { Ok(()) } else { Err("el administrador de credenciales no guardó la llave".into()) }
    }

    pub fn borrar(cuenta: &str) -> bool {
        let n = nombre(cuenta);
        // SEGURIDAD: FFI con un nombre terminado en cero que vive toda la llamada.
        unsafe { CredDeleteW(n.as_ptr(), CRED_TYPE_GENERIC, 0) != 0 } // nosemgrep: rust.lang.security.unsafe-usage.unsafe-usage
    }
}

/// La llave del dueño de esta raíz: la del llavero o, la primera vez, una nueva. Su huella la registra el núcleo, que recibe la
/// llave solo por la entrada estándar.
pub fn llave_del_dueno(r: &Recursos, raiz: &Path) -> Result<String, String> {
    let cuenta = cuenta_llavero(raiz);
    if let Some(v) = llavero::leer(&cuenta) {
        return Ok(v);
    }
    let llave = llave_nueva()?;
    let mut c = orden_eco(r, Some(raiz), &["servicio", "iniciar", "--llave-stdin"]);
    let mut p = c.stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null()).spawn().map_err(|_| "no pude correr el núcleo".to_string())?;
    p.stdin.take().ok_or("sin entrada")?.write_all(llave.as_bytes()).map_err(|_| "no pude pasarle la llave al núcleo".to_string())?;
    let st = p.wait().map_err(|_| "el núcleo no respondió".to_string())?;
    if !st.success() {
        return Err("el núcleo no aceptó la llave nueva (¿ya hay otra llave del dueño en esta raíz?)".into());
    }
    llavero::guardar(&cuenta, &llave)?;
    Ok(llave)
}

fn crear_raiz(raiz: &Path) -> Result<(), String> {
    std::fs::create_dir_all(raiz).map_err(|_| "no pude crear la carpeta del equipo".to_string())?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = std::fs::set_permissions(raiz, std::fs::Permissions::from_mode(0o700));
    }
    Ok(())
}

/// `<raíz>/python` apunta al Python de esta app: el lanzador `<raíz>/kit/eco` (hooks, latido) lo usa sin nada instalado en la
/// máquina. Se rehace en cada arranque por si la app cambió de lugar. Si ahí hay una carpeta de verdad, no se toca.
#[cfg(unix)]
pub fn enlazar_python(r: &Recursos, raiz: &Path) {
    let Some(carpeta) = r.python.parent().and_then(|b| b.parent()) else { return };
    let enlace = raiz.join("python");
    match std::fs::symlink_metadata(&enlace) {
        Ok(m) if !m.file_type().is_symlink() => return,
        Ok(_) => {
            let _ = std::fs::remove_file(&enlace);
        }
        Err(_) => {}
    }
    let _ = std::os::unix::fs::symlink(carpeta, &enlace);
}

#[cfg(windows)]
pub fn enlazar_python(_r: &Recursos, _raiz: &Path) {
    // eco.cmd busca <carpeta del kit>\python\python.exe; en Windows lo resuelve la tanda (junction o copia). Sin verificar.
}

pub fn entregar_paquete(r: &Recursos, raiz: &Path) {
    if r.paquete.is_dir() && raiz.join("config.json").exists() {
        let _ = salida(orden_eco(r, Some(raiz), &["actualizar", "--desde-app", &r.paquete.display().to_string()]));
    }
}

/// Arranca `eco servicio correr` y espera el puerto que deja en servicio.json (a lo sumo 30 s).
pub fn arrancar_servicio(r: &Recursos, raiz: &Path) -> Result<(Child, u16), String> {
    let estado = raiz.join("servicio.json");
    let _ = std::fs::remove_file(&estado);
    let hijo = orden_eco(r, Some(raiz), &["servicio", "correr"]).env("ECO_APP_PADRE", std::process::id().to_string()).stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null())
        .spawn().map_err(|e| format!("no pude arrancar el servicio: {e}"))?;
    let limite = Instant::now() + Duration::from_secs(30);
    while Instant::now() < limite {
        if let Ok(txt) = std::fs::read_to_string(&estado) {
            if let Some(p) = puerto_de(&txt) {
                return Ok((hijo, p));
            }
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    Err("el servicio no dejó su puerto en 30 s".into())
}

/// `{"puerto": N, ...}` sin dependencias de JSON: solo el número que sigue a "puerto".
pub fn puerto_de(txt: &str) -> Option<u16> {
    let i = txt.find("\"puerto\"")? + 8;
    let resto = txt[i..].trim_start().strip_prefix(':')?.trim_start();
    let n: String = resto.chars().take_while(|c| c.is_ascii_digit()).collect();
    n.parse().ok().filter(|p| *p >= 1024)
}

/// Ajustes > Desinstalar (fase 9). El núcleo quita el arranque automático y cierra las sesiones (`eco desinstalar --desde-app`,
/// con la llave del dueño por la entrada estándar como prueba); después se borra la llave del llavero y el enlace al Python.
/// La carpeta del equipo queda intacta. Devuelve su ruta, para decírsela al usuario.
pub fn desinstalar(base: &Path, estado: &Estado, borrar_credenciales: bool) -> Result<PathBuf, String> {
    let r = Recursos::en(base);
    let raiz = estado.raiz.lock().unwrap().clone().ok_or("el núcleo no arrancó")?;
    let cuenta = cuenta_llavero(&raiz);
    let llave = llavero::leer(&cuenta).ok_or("no encuentro la llave del dueño")?;
    let mut args = vec!["desinstalar", "--desde-app"];
    if borrar_credenciales {
        args.push("--borrar-credenciales");
    }
    let mut p = orden_eco(&r, Some(&raiz), &args).stdin(Stdio::piped()).stdout(Stdio::null()).stderr(Stdio::null())
        .spawn().map_err(|_| "no pude correr el núcleo".to_string())?;
    p.stdin.take().ok_or("sin entrada")?.write_all(llave.as_bytes()).map_err(|_| "no pude pasarle la llave al núcleo".to_string())?;
    if !p.wait().map_err(|_| "el núcleo no respondió".to_string())?.success() {
        return Err("el núcleo no pudo desinstalar (no se tocó nada más)".into());
    }
    if let Some(mut hijo) = estado.servicio.lock().unwrap().take() {
        let _ = hijo.kill();
        let _ = hijo.wait();
    }
    llavero::borrar(&cuenta);
    let enlace = raiz.join("python");
    if std::fs::symlink_metadata(&enlace).map(|m| m.file_type().is_symlink()).unwrap_or(false) {
        let _ = std::fs::remove_file(&enlace);
    }
    Ok(raiz)
}

/// La app a la Papelera (Mac): el paquete .app que contiene al ejecutable, movido a ~/.Trash en el mismo volumen.
#[cfg(target_os = "macos")]
pub fn app_a_la_papelera() -> Result<(), String> {
    let exe = std::env::current_exe().map_err(|_| "no sé dónde está la app".to_string())?;
    let app = exe.ancestors().find(|p| p.extension().map(|e| e == "app").unwrap_or(false)).ok_or("no corre desde un .app")?;
    let papelera = PathBuf::from(std::env::var("HOME").map_err(|_| "sin HOME")?).join(".Trash");
    let mut destino = papelera.join(app.file_name().unwrap());
    if destino.exists() {
        destino = papelera.join(format!("AgentesNexo {}.app", std::process::id()));
    }
    std::fs::rename(app, &destino).map_err(|_| "no pude mover la app a la Papelera: arrástrala tú".to_string())
}

#[cfg(windows)]
pub fn app_a_la_papelera() -> Result<(), String> {
    // En Windows la quita su desinstalador (NSIS, "Agregar o quitar programas"). Sin verificar: tanda de la laptop.
    Ok(())
}

pub fn iniciar(base: &Path, estado: &Estado) -> Result<(), String> {
    let r = Recursos::en(base);
    let faltan = r.faltan();
    if !faltan.is_empty() {
        return Err(format!("faltan recursos de la app: {}", faltan.join(", ")));
    }
    let raiz = raiz_app(&r)?;
    crear_raiz(&raiz)?;
    enlazar_python(&r, &raiz);
    llave_del_dueno(&r, &raiz)?;
    entregar_paquete(&r, &raiz);
    let (hijo, puerto) = arrancar_servicio(&r, &raiz)?;
    *estado.puerto.lock().unwrap() = Some(puerto);
    *estado.raiz.lock().unwrap() = Some(raiz);
    *estado.servicio.lock().unwrap() = Some(hijo);
    Ok(())
}

#[cfg(test)]
mod pruebas {
    use super::*;

    #[test]
    fn puerto_de_servicio_json() {
        assert_eq!(puerto_de(r#"{"puerto": 54321, "host": "127.0.0.1"}"#), Some(54321));
        assert_eq!(puerto_de(r#"{"host": "127.0.0.1", "puerto":4000}"#), Some(4000));
        assert_eq!(puerto_de(r#"{"puerto": 80}"#), None);
        assert_eq!(puerto_de("basura"), None);
    }

    #[test]
    fn llave_nueva_es_hex_de_64_y_distinta() {
        let a = llave_nueva().unwrap();
        let b = llave_nueva().unwrap();
        assert_eq!(a.len(), 64);
        assert!(a.chars().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(a, b);
    }

    #[test]
    fn una_cuenta_de_llavero_por_raiz() {
        let a = cuenta_llavero(Path::new("/Users/Shared/AgentesNexo-ana/equipo"));
        assert_eq!(a, cuenta_llavero(Path::new("/Users/Shared/AgentesNexo-ana/equipo")));
        assert_ne!(a, cuenta_llavero(Path::new("/Users/Shared/AgentesNexo-ana/otro")));
        assert!(a.starts_with("dueno."));
    }
}
