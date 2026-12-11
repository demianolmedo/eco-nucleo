//! Ventana de la app. La fase 2 abrió el marco; la fase 9 le suma el núcleo adentro y las actualizaciones firmadas.
//! - Navegación limitada a la app: cualquier otra dirección se corta y, si es https, se abre en el navegador del sistema.
//! - El título de la ventana sale de `productName` (que se genera desde `app/src/marca.ts`).
//! - Fase 9 (nucleo.rs): al arrancar, el Python embebido corre el núcleo; la llave del dueño vive en el llavero del sistema y
//!   la ventana la pide por `nucleo_llave` (solo por invoke, nunca en un registro). El servicio se cierra con la app.
//! - Actualizaciones: el actualizador oficial de Tauri verifica la firma del paquete antes de instalar. Solo se busca o se
//!   instala cuando la ventana lo pide (Ajustes): ninguna consulta de red sola al arrancar.

mod nucleo;

use serde::Serialize;
use tauri::{Manager, RunEvent, State, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_updater::UpdaterExt;
use tauri_plugin_opener::OpenerExt;
use tauri::Url;

/// Solo se navega dentro de la app empaquetada (o del servidor de desarrollo en 127.0.0.1:1420).
fn es_de_la_app(u: &Url) -> bool {
    match u.scheme() {
        "tauri" => u.host_str() == Some("localhost"),
        "http" | "https" => matches!(
            (u.host_str(), u.port()),
            (Some("tauri.localhost"), _) | (Some("127.0.0.1"), Some(1420)) | (Some("localhost"), Some(1420))
        ),
        _ => false,
    }
}

#[derive(Serialize)]
struct Conexion {
    puerto: Option<u16>,
    arrancando: bool,
    error: Option<String>,
}

/// El puerto del servicio local (127.0.0.1). Mientras arranca, `arrancando: true`.
#[tauri::command]
fn nucleo_conexion(estado: State<'_, nucleo::Estado>) -> Conexion {
    let puerto = *estado.puerto.lock().unwrap();
    let error = estado.error.lock().unwrap().clone();
    Conexion { puerto, arrancando: puerto.is_none() && error.is_none(), error }
}

/// La llave del dueño, leída del llavero en el momento. Solo por invoke a la ventana de la app; nunca se registra.
#[tauri::command]
fn nucleo_llave(estado: State<'_, nucleo::Estado>) -> Result<String, String> {
    let raiz = estado.raiz.lock().unwrap().clone().ok_or("el núcleo todavía no arrancó")?;
    nucleo::llavero::leer(&nucleo::cuenta_llavero(&raiz)).ok_or_else(|| "no encuentro la llave del dueño en el llavero".to_string())
}

#[derive(Serialize)]
struct Version {
    version: String,
    notas: Option<String>,
}

/// Pregunta al canal de versiones (el único destino de red nuestro) si hay una versión nueva. Solo cuando la ventana lo pide.
#[tauri::command]
async fn actualizacion_buscar(app: tauri::AppHandle) -> Result<Option<Version>, String> {
    let u = app.updater().map_err(|_| "el actualizador no está configurado".to_string())?;
    match u.check().await {
        Ok(Some(v)) => Ok(Some(Version { version: v.version.clone(), notas: v.body.clone() })),
        Ok(None) => Ok(None),
        Err(_) => Err("no pude hablar con el canal de versiones".into()),
    }
}

/// Baja, verifica la firma (si no es válida no instala nada) e instala; después reinicia la app. El núcleo nuevo que trae la
/// versión lo entrega `eco actualizar --desde-app` al arrancar, con su prueba y su vuelta atrás.
#[tauri::command]
async fn actualizacion_instalar(app: tauri::AppHandle) -> Result<(), String> {
    let u = app.updater().map_err(|_| "el actualizador no está configurado".to_string())?;
    let Some(v) = u.check().await.map_err(|_| "no pude hablar con el canal de versiones".to_string())? else {
        return Err("no hay una versión nueva".into());
    };
    v.download_and_install(|_, _| {}, || {}).await.map_err(|_| "la versión no se instaló (firma inválida o descarga cortada)".to_string())?;
    app.restart();
}

#[derive(Serialize)]
struct Desinstalado {
    carpeta: String,
    app_en_papelera: bool,
}

/// Ajustes > Desinstalar: quita el arranque automático y la llave del dueño, y manda la app a la Papelera. La carpeta del
/// equipo se conserva y se devuelve su ruta para mostrársela al usuario. La app se cierra a los 3 s.
#[tauri::command]
fn app_desinstalar(app: tauri::AppHandle, estado: State<'_, nucleo::Estado>, borrar_credenciales: bool) -> Result<Desinstalado, String> {
    let base = app.path().resource_dir().map_err(|_| "no encuentro los recursos de la app".to_string())?;
    let carpeta = nucleo::desinstalar(&base, &estado, borrar_credenciales)?;
    let app_en_papelera = nucleo::app_a_la_papelera().is_ok();
    let h = app.clone();
    std::thread::spawn(move || {
        std::thread::sleep(std::time::Duration::from_secs(3));
        h.exit(0);
    });
    Ok(Desinstalado { carpeta: carpeta.display().to_string(), app_en_papelera })
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(nucleo::Estado::default())
        .invoke_handler(tauri::generate_handler![nucleo_conexion, nucleo_llave, actualizacion_buscar, actualizacion_instalar, app_desinstalar])
        .setup(|app| {
            let manejador_nucleo = app.handle().clone();
            std::thread::spawn(move || {
                let estado = manejador_nucleo.state::<nucleo::Estado>();
                let r = manejador_nucleo.path().resource_dir().map_err(|_| "no encuentro los recursos de la app".to_string())
                    .and_then(|base| nucleo::iniciar(&base, &estado));
                if let Err(e) = r {
                    *estado.error.lock().unwrap() = Some(e);
                    return;
                }
                // solo la prueba de humo del paquete (empaquetado/mac/humo.sh): llavero de prueba y la orden explícita. No toca
                // la Papelera ni la carpeta del usuario.
                if std::env::var_os("ECO_APP_LLAVERO").is_some() && std::env::var_os("ECO_APP_HUMO_DESINSTALAR").is_some() {
                    std::thread::sleep(std::time::Duration::from_secs(8));
                    if let Ok(base) = manejador_nucleo.path().resource_dir() {
                        let _ = nucleo::desinstalar(&base, &estado, false);
                    }
                }
            });
            let titulo = app.config().product_name.clone().unwrap_or_default();
            let manejador = app.handle().clone();
            WebviewWindowBuilder::new(app, "principal", WebviewUrl::App("index.html".into()))
                .title(titulo)
                .inner_size(1280.0, 800.0)
                .min_inner_size(480.0, 600.0)
                .on_navigation(move |u| {
                    if es_de_la_app(u) {
                        return true;
                    }
                    if u.scheme() == "https" {
                        let _ = manejador.opener().open_url(u.as_str(), None::<&str>);
                    }
                    false
                })
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("no se pudo abrir la ventana");
    app.run(|app, ev| {
        if let RunEvent::Exit = ev {
            // el servicio del núcleo se cierra con la app (los agentes siguen con su latido, que es una tarea del sistema)
            if let Some(mut hijo) = app.state::<nucleo::Estado>().servicio.lock().unwrap().take() {
                let _ = hijo.kill();
                let _ = hijo.wait();
            }
        }
    });
}

#[cfg(test)]
mod pruebas {
    use super::*;
    #[test]
    fn solo_navega_dentro_de_la_app() {
        assert!(es_de_la_app(&Url::parse("tauri://localhost/index.html").unwrap()));
        assert!(es_de_la_app(&Url::parse("http://tauri.localhost/#/tareas").unwrap()));
        assert!(es_de_la_app(&Url::parse("http://127.0.0.1:1420/").unwrap()));
        assert!(!es_de_la_app(&Url::parse("https://ejemplo.com/").unwrap()));
        assert!(!es_de_la_app(&Url::parse("http://127.0.0.1:8080/").unwrap()));
        assert!(!es_de_la_app(&Url::parse("file:///etc/passwd").unwrap()));
    }
}
