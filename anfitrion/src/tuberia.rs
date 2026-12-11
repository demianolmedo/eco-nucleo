//! Conducto en Windows: tubería con nombre que solo acepta al usuario (descriptor de seguridad con su SID) y sin
//! clientes remotos (PIPE_REJECT_REMOTE_CLIENTS). Sin verificar en una máquina Windows (fase 4: falta máquina).
use crate::sesiones::Sesiones;
use std::io::{Read, Write};
use std::ptr::null_mut;
use windows_sys::Win32::Foundation::{CloseHandle, GetLastError, LocalFree, ERROR_PIPE_CONNECTED, HANDLE, INVALID_HANDLE_VALUE};
use windows_sys::Win32::Security::Authorization::{ConvertSidToStringSidW, ConvertStringSecurityDescriptorToSecurityDescriptorW, SDDL_REVISION_1};
use windows_sys::Win32::Security::{GetTokenInformation, TokenUser, PSECURITY_DESCRIPTOR, SECURITY_ATTRIBUTES, TOKEN_QUERY, TOKEN_USER};
use windows_sys::Win32::Storage::FileSystem::{FlushFileBuffers, ReadFile, WriteFile, FILE_FLAG_FIRST_PIPE_INSTANCE, PIPE_ACCESS_DUPLEX};
use windows_sys::Win32::System::Pipes::{
    ConnectNamedPipe, CreateNamedPipeW, DisconnectNamedPipe, PIPE_READMODE_BYTE, PIPE_REJECT_REMOTE_CLIENTS, PIPE_TYPE_BYTE,
    PIPE_UNLIMITED_INSTANCES, PIPE_WAIT,
};
use windows_sys::Win32::System::Threading::{GetCurrentProcess, OpenProcessToken};

fn ancho(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

/// SID del usuario del proceso, como texto (S-1-5-21-...).
fn sid_del_usuario() -> Result<String, String> {
    unsafe {
        let mut token: HANDLE = null_mut();
        if OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) == 0 {
            return Err("OpenProcessToken".into());
        }
        let mut largo = 0u32;
        GetTokenInformation(token, TokenUser, null_mut(), 0, &mut largo);
        let mut buf = vec![0u8; largo as usize];
        let ok = GetTokenInformation(token, TokenUser, buf.as_mut_ptr() as *mut _, largo, &mut largo);
        CloseHandle(token);
        if ok == 0 {
            return Err("GetTokenInformation".into());
        }
        let tu = &*(buf.as_ptr() as *const TOKEN_USER);
        let mut texto: *mut u16 = null_mut();
        if ConvertSidToStringSidW(tu.User.Sid, &mut texto) == 0 {
            return Err("ConvertSidToStringSidW".into());
        }
        let mut n = 0;
        while *texto.add(n) != 0 {
            n += 1;
        }
        let s = String::from_utf16_lossy(std::slice::from_raw_parts(texto, n));
        LocalFree(texto as *mut _);
        Ok(s)
    }
}

struct Tubo(HANDLE);
unsafe impl Send for Tubo {}

impl Read for Tubo {
    fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
        let mut leidos = 0u32;
        let ok = unsafe { ReadFile(self.0, buf.as_mut_ptr(), buf.len() as u32, &mut leidos, null_mut()) };
        if ok == 0 {
            return Ok(0); // el cliente cerró
        }
        Ok(leidos as usize)
    }
}

impl Write for Tubo {
    fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
        let mut escritos = 0u32;
        let ok = unsafe { WriteFile(self.0, buf.as_ptr(), buf.len() as u32, &mut escritos, null_mut()) };
        if ok == 0 {
            return Err(std::io::Error::last_os_error());
        }
        Ok(escritos as usize)
    }
    fn flush(&mut self) -> std::io::Result<()> {
        unsafe { FlushFileBuffers(self.0) };
        Ok(())
    }
}

pub fn servir(conducto: &str, ses: Sesiones) -> Result<(), String> {
    if !conducto.starts_with(r"\\.\pipe\") {
        return Err(r"en Windows el conducto es \\.\pipe\<nombre>".into());
    }
    let sddl = format!("D:P(A;;GA;;;{})", sid_del_usuario()?); // solo el usuario; sin herencia
    let mut sd: PSECURITY_DESCRIPTOR = null_mut();
    if unsafe { ConvertStringSecurityDescriptorToSecurityDescriptorW(ancho(&sddl).as_ptr(), SDDL_REVISION_1, &mut sd, null_mut()) } == 0 {
        return Err("no pude armar el descriptor de seguridad".into());
    }
    let sa = SECURITY_ATTRIBUTES { nLength: std::mem::size_of::<SECURITY_ATTRIBUTES>() as u32, lpSecurityDescriptor: sd, bInheritHandle: 0 };
    let nombre = ancho(conducto);
    let mut primera = true;
    let activas = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
    eprintln!("{} anfitrion: atendiendo (pid {})", crate::sesiones::ahora(), std::process::id());
    loop {
        let modo = PIPE_ACCESS_DUPLEX | if primera { FILE_FLAG_FIRST_PIPE_INSTANCE } else { 0 };
        let h = unsafe {
            CreateNamedPipeW(nombre.as_ptr(), modo, PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
                             PIPE_UNLIMITED_INSTANCES, 65536, 65536, 0, &sa)
        };
        if h == INVALID_HANDLE_VALUE {
            return Err(if primera { "ya hay un anfitrión en esa tubería o no se pudo crear".into() } else { "CreateNamedPipeW".into() });
        }
        primera = false;
        let conectado = unsafe { ConnectNamedPipe(h, null_mut()) } != 0 || unsafe { GetLastError() } == ERROR_PIPE_CONNECTED;
        if !conectado {
            unsafe { CloseHandle(h) };
            continue;
        }
        if crate::tomar_cupo(&activas).is_none() {
            let mut t = Tubo(h);
            let _ = t.write_all(b"{\"ok\":false,\"error\":\"demasiadas conexiones\"}\n");
            unsafe {
                DisconnectNamedPipe(h);
                CloseHandle(h);
            }
            continue;
        }
        let (ses2, act2) = (ses.clone(), activas.clone());
        let tubo = Tubo(h);
        std::thread::spawn(move || {
            let h = tubo.0;
            let apagar = crate::conversar(&ses2, tubo);
            act2.fetch_sub(1, std::sync::atomic::Ordering::SeqCst);
            unsafe {
                DisconnectNamedPipe(h);
                CloseHandle(h);
            }
            if apagar {
                ses2.matar_todas();
                std::process::exit(0);
            }
        });
    }
}
