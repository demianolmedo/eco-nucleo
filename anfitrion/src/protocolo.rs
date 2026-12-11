//! Protocolo del anfitrión (ver PROTOCOLO.md): una línea JSON por pedido y una por respuesta.
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

pub const VERSION_PROTOCOLO: u32 = 1;
/// Tope de una línea de pedido (E14): un pegado grande cabe; algo más grande se rechaza sin leerlo entero.
pub const LINEA_MAX: usize = 1024 * 1024;

#[derive(Deserialize)]
#[serde(tag = "pedido", rename_all = "lowercase", deny_unknown_fields)]
pub enum Pedido {
    Nueva {
        nombre: String,
        orden: Vec<String>,
        #[serde(default)]
        entorno: BTreeMap<String, String>,
        cwd: Option<String>,
        ancho: Option<u16>,
        alto: Option<u16>,
    },
    Existe { nombre: String },
    Matar { nombre: String },
    Capturar { nombre: String, #[serde(default)] colores: bool },
    Pegar { nombre: String, texto: String },
    Teclas { nombre: String, teclas: Vec<String> },
    Lista,
    Pid { nombre: String },
    Salud,
    Apagar,
}

#[derive(Serialize, Default)]
pub struct Respuesta {
    pub ok: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub existe: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub texto: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub sesiones: Option<Vec<String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pid: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub version: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub protocolo: Option<u32>,
}

impl Respuesta {
    pub fn bien() -> Self {
        Respuesta { ok: true, ..Default::default() }
    }
    pub fn mal(e: impl Into<String>) -> Self {
        Respuesta { ok: false, error: Some(e.into()), ..Default::default() }
    }
}

/// Nombre de sesión: el mismo patrón que el núcleo (eco-<agente>), sin nada que se pueda interpretar.
pub fn nombre_valido(n: &str) -> bool {
    !n.is_empty() && n.len() <= 64 && n.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'_')
}

/// Teclas con nombre neutro (las mismas de comun/sesiones.py).
pub fn tecla(nombre: &str, cursor_de_aplicacion: bool) -> Option<&'static [u8]> {
    Some(match (nombre, cursor_de_aplicacion) {
        ("enter", _) => b"\r",
        ("esc", _) => b"\x1b",
        ("ctrl-c", _) => b"\x03",
        ("ctrl-d", _) => b"\x04",
        ("tab", _) => b"\t",
        ("arriba", false) => b"\x1b[A",
        ("abajo", false) => b"\x1b[B",
        ("arriba", true) => b"\x1bOA",
        ("abajo", true) => b"\x1bOB",
        _ => return None,
    })
}
