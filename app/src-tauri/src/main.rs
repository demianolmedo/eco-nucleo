// En Windows, sin ventana de consola en la versión final.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    agentesnexo_app_lib::run()
}
