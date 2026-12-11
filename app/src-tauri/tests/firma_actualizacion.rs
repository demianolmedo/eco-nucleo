//! Fase 9: el actualizador instala solo un paquete firmado con la llave del canal. Aquí se comprueba la misma verificación
//! que hace tauri-plugin-updater (minisign, ed25519; la firma va en base64 dentro de latest.json) con la llave pública de
//! tauri.conf.json: el paquete bueno pasa, el alterado y el firmado con otra llave no.
//!
//! Los archivos los arma `empaquetado/canal/probar-firma.sh` (firma con la llave de PRUEBA, que vive fuera del repositorio)
//! y los pasa en ECO_FIRMA_DIR. Sin esa variable la prueba se salta y lo dice.
use base64::Engine;
use minisign_verify::{PublicKey, Signature};
use std::path::PathBuf;

fn pubkey() -> PublicKey {
    let conf: String = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/tauri.conf.json")).unwrap();
    let i = conf.find("\"pubkey\"").unwrap();
    let v = conf[i + 8..].split('"').nth(1).unwrap();
    let texto = String::from_utf8(base64::engine::general_purpose::STANDARD.decode(v).unwrap()).unwrap();
    PublicKey::decode(&texto).unwrap()
}

fn verifica(datos: &[u8], firma_b64: &str) -> bool {
    let Ok(txt) = base64::engine::general_purpose::STANDARD.decode(firma_b64.trim()) else { return false };
    let Ok(txt) = String::from_utf8(txt) else { return false };
    let Ok(sig) = Signature::decode(&txt) else { return false };
    pubkey().verify(datos, &sig, false).is_ok()
}

#[test]
fn bueno_pasa_alterado_y_ajeno_no() {
    let Some(dir) = std::env::var_os("ECO_FIRMA_DIR").map(PathBuf::from) else {
        eprintln!("saltada: falta ECO_FIRMA_DIR (la arma empaquetado/canal/probar-firma.sh)");
        return;
    };
    let leer = |n: &str| std::fs::read(dir.join(n)).unwrap();
    let firma = String::from_utf8(leer("bueno.tar.gz.sig")).unwrap();
    let ajena = String::from_utf8(leer("ajeno.tar.gz.sig")).unwrap();
    let bueno = verifica(&leer("bueno.tar.gz"), &firma);
    let alterado = verifica(&leer("alterado.tar.gz"), &firma);
    let otra_llave = verifica(&leer("bueno.tar.gz"), &ajena);
    println!("paquete bueno: {}; alterado: {}; firmado con otra llave: {}",
             if bueno { "aceptado" } else { "RECHAZADO" }, if alterado { "ACEPTADO" } else { "rechazado" }, if otra_llave { "ACEPTADO" } else { "rechazado" });
    assert!(bueno && !alterado && !otra_llave);
}
