//! Sesiones con nombre: un proceso en una seudoterminal, con su pantalla virtual (vt100).
//! Nunca se registra el entorno de un proceso ni lo que se le teclea: por ahí pasan llaves.
use crate::{pantalla, protocolo};
use portable_pty::{native_pty_system, Child, CommandBuilder, MasterPty, PtySize};
use std::collections::{BTreeMap, HashMap};
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

pub const ANCHO: u16 = 200;
pub const ALTO: u16 = 50;
/// Tope de sesiones a la vez (E14). El núcleo ya pone despiertos_max; esto es la red de seguridad.
pub const SESIONES_MAX: usize = 64;

pub struct Sesion {
    parser: Arc<Mutex<vt100::Parser>>,
    escritor: Mutex<Box<dyn Write + Send>>,
    hijo: Mutex<Box<dyn Child + Send + Sync>>,
    _master: Mutex<Box<dyn MasterPty + Send>>,
    pub pid: Option<u32>,
    viva: Arc<AtomicBool>,
}

#[derive(Clone, Default)]
pub struct Sesiones {
    mapa: Arc<Mutex<HashMap<String, Arc<Sesion>>>>,
    /// Momento (segundos) en que quedó sin sesiones; 0 si tiene alguna.
    pub vacio_desde: Arc<std::sync::atomic::AtomicU64>,
}

pub fn segundos() -> u64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0)
}

fn registrar(linea: &str) {
    // Solo eventos (nombre de sesión, pid, errores). Nunca entorno, órdenes ni texto tecleado.
    eprintln!("{} anfitrion: {}", ahora(), linea);
}

pub fn ahora() -> String {
    let s = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
    format!("t={}", s)
}

impl Sesiones {
    fn viva(&self, nombre: &str) -> Option<Arc<Sesion>> {
        let mut m = self.mapa.lock().unwrap();
        match m.get(nombre) {
            Some(s) if s.viva.load(Ordering::SeqCst) => Some(s.clone()),
            Some(_) => {
                m.remove(nombre);
                None
            }
            None => None,
        }
    }

    pub fn nueva(&self, nombre: &str, orden: &[String], entorno: &BTreeMap<String, String>, cwd: Option<&str>, ancho: u16, alto: u16) -> Result<u32, String> {
        if !protocolo::nombre_valido(nombre) {
            return Err("nombre de sesión no válido".into());
        }
        if orden.is_empty() || orden.len() > 64 || orden.iter().any(|a| a.contains('\0')) {
            return Err("la orden es una lista de 1 a 64 argumentos".into());
        }
        if entorno.len() > 200 || entorno.iter().any(|(k, v)| k.is_empty() || k.contains('=') || k.contains('\0') || v.contains('\0')) {
            return Err("entorno no válido".into());
        }
        if self.viva(nombre).is_some() {
            return Err("ya existe una sesión con ese nombre".into());
        }
        if self.lista().len() >= SESIONES_MAX {
            return Err("tope de sesiones".into());
        }
        let (ancho, alto) = (ancho.clamp(20, 500), alto.clamp(5, 200));
        let par = native_pty_system()
            .openpty(PtySize { rows: alto, cols: ancho, pixel_width: 0, pixel_height: 0 })
            .map_err(|e| format!("openpty: {}", e))?;
        let mut cmd = CommandBuilder::new(&orden[0]);
        for a in &orden[1..] {
            cmd.arg(a);
        }
        cmd.env_clear();
        for (k, v) in entorno {
            cmd.env(k, v);
        }
        if !entorno.contains_key("TERM") {
            cmd.env("TERM", "xterm-256color");
        }
        // S1 (fase 1): portable-pty arranca en HOME si no se le da la carpeta
        let dir = cwd.map(std::path::PathBuf::from).or_else(|| std::env::current_dir().ok()).ok_or("sin carpeta de trabajo")?;
        cmd.cwd(dir);
        let hijo = par.slave.spawn_command(cmd).map_err(|e| format!("no arrancó el proceso: {}", e))?;
        drop(par.slave);
        let pid = hijo.process_id();
        let parser = Arc::new(Mutex::new(vt100::Parser::new(
            std::num::NonZero::new(alto).unwrap(),
            std::num::NonZero::new(ancho).unwrap(),
            0,
        )));
        let mut lector = par.master.try_clone_reader().map_err(|e| format!("reader: {}", e))?;
        let escritor = par.master.take_writer().map_err(|e| format!("writer: {}", e))?;
        let viva = Arc::new(AtomicBool::new(true));
        let s = Arc::new(Sesion {
            parser: parser.clone(),
            escritor: Mutex::new(escritor),
            hijo: Mutex::new(hijo),
            _master: Mutex::new(par.master),
            pid,
            viva: viva.clone(),
        });
        self.mapa.lock().unwrap().insert(nombre.to_string(), s);
        let (n2, mapa) = (nombre.to_string(), self.mapa.clone());
        std::thread::spawn(move || {
            let mut buf = [0u8; 16384];
            loop {
                match lector.read(&mut buf) {
                    Ok(0) | Err(_) => break,
                    Ok(n) => parser.lock().unwrap().process(&buf[..n]),
                }
            }
            viva.store(false, Ordering::SeqCst);
            let mut m = mapa.lock().unwrap();
            if m.get(&n2).map(|s| !s.viva.load(Ordering::SeqCst)).unwrap_or(false) {
                m.remove(&n2);
            }
            registrar(&format!("sesión {} terminó", n2));
        });
        registrar(&format!("sesión {} abierta (pid {})", nombre, pid.unwrap_or(0)));
        Ok(pid.unwrap_or(0))
    }

    pub fn existe(&self, nombre: &str) -> bool {
        self.viva(nombre).is_some()
    }

    pub fn matar(&self, nombre: &str) -> bool {
        let s = self.mapa.lock().unwrap().remove(nombre);
        match s {
            Some(s) => {
                let mut h = s.hijo.lock().unwrap();
                let _ = h.kill();
                let _ = h.wait();
                s.viva.store(false, Ordering::SeqCst);
                registrar(&format!("sesión {} cerrada", nombre));
                true
            }
            None => false,
        }
    }

    pub fn matar_todas(&self) {
        for n in self.lista() {
            self.matar(&n);
        }
    }

    pub fn capturar(&self, nombre: &str, colores: bool) -> Option<String> {
        let s = self.viva(nombre)?;
        let p = s.parser.lock().unwrap();
        Some(if colores { pantalla::con_colores(p.screen()) } else { pantalla::texto(p.screen()) })
    }

    fn escribir(&self, nombre: &str, datos: &[u8]) -> Result<(), String> {
        let s = self.viva(nombre).ok_or("no existe esa sesión")?;
        let mut w = s.escritor.lock().unwrap();
        w.write_all(datos).and_then(|_| w.flush()).map_err(|_| "la sesión ya no recibe".to_string())
    }

    /// Pega el texto de una vez: con corchetes si el programa los pidió (modo 2004), como `tmux paste-buffer -p`. Sin Enter.
    pub fn pegar(&self, nombre: &str, texto: &str) -> Result<(), String> {
        let s = self.viva(nombre).ok_or("no existe esa sesión")?;
        let corchetes = s.parser.lock().unwrap().screen().bracketed_paste();
        let mut datos = Vec::with_capacity(texto.len() + 12);
        if corchetes {
            datos.extend_from_slice(b"\x1b[200~");
        }
        // como tmux: los saltos de línea del texto pegado van como \r
        datos.extend(texto.bytes().map(|b| if b == b'\n' { b'\r' } else { b }));
        if corchetes {
            datos.extend_from_slice(b"\x1b[201~");
        }
        self.escribir(nombre, &datos)
    }

    pub fn teclas(&self, nombre: &str, teclas: &[String]) -> Result<(), String> {
        let s = self.viva(nombre).ok_or("no existe esa sesión")?;
        let app = s.parser.lock().unwrap().screen().application_cursor();
        let mut datos = Vec::new();
        for t in teclas {
            datos.extend_from_slice(protocolo::tecla(t, app).ok_or("tecla desconocida")?);
        }
        self.escribir(nombre, &datos)
    }

    pub fn lista(&self) -> Vec<String> {
        let mut m = self.mapa.lock().unwrap();
        m.retain(|_, s| s.viva.load(Ordering::SeqCst));
        let mut v: Vec<String> = m.keys().cloned().collect();
        v.sort();
        v
    }

    pub fn pid(&self, nombre: &str) -> Option<u32> {
        self.viva(nombre).and_then(|s| s.pid)
    }
}
