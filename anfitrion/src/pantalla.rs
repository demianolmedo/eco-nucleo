//! Pantalla virtual: lo que devolvía `tmux capture-pane -p` (texto) o `-p -e` (con secuencias de color SGR).
use vt100::Screen;

/// Texto de la pantalla, una línea por fila, sin espacios al final (como capture-pane).
pub fn texto(s: &Screen) -> String {
    let (filas, cols) = s.size();
    let (filas, cols) = (u16::from(filas), u16::from(cols));
    let mut out = String::new();
    for f in 0..filas {
        let linea: String = s.contents_between(f, 0, f, cols);
        out.push_str(linea.trim_end());
        out.push('\n');
    }
    out
}

fn sgr(c: &vt100::Cell) -> String {
    let mut p: Vec<String> = Vec::new();
    if c.bold() { p.push("1".into()); }
    if c.dim() { p.push("2".into()); }
    if c.italic() { p.push("3".into()); }
    if c.underline() { p.push("4".into()); }
    if c.inverse() { p.push("7".into()); }
    match c.fgcolor() {
        vt100::Color::Default => {}
        vt100::Color::Idx(i) if i < 8 => p.push(format!("{}", 30 + i)),
        vt100::Color::Idx(i) if i < 16 => p.push(format!("{}", 90 + i - 8)),
        vt100::Color::Idx(i) => p.push(format!("38;5;{}", i)),
        vt100::Color::Rgb(r, g, b) => p.push(format!("38;2;{};{};{}", r, g, b)),
    }
    p.join(";")
}

/// Con colores: cada cambio de atributos se marca con `ESC[0m` y el SGR nuevo, como `capture-pane -e`.
/// El núcleo lo usa para quitar la sugerencia tenue (`ESC[2m ... ESC[0m`) del cuadro de entrada.
pub fn con_colores(s: &Screen) -> String {
    let (filas, cols) = s.size();
    let (filas, cols) = (u16::from(filas), u16::from(cols));
    let mut out = String::new();
    for f in 0..filas {
        let mut linea = String::new();
        let mut actual = String::new();
        let mut fin_util = 0usize;
        let mut celdas: Vec<(String, String)> = Vec::new();
        for c in 0..cols {
            if let Some(cel) = s.cell(f, c) {
                if cel.is_wide_continuation() { continue; }
                let t = if cel.has_contents() { cel.contents().to_string() } else { " ".to_string() };
                celdas.push((sgr(cel), t));
            }
        }
        for (i, (a, t)) in celdas.iter().enumerate() {
            if t.trim() != "" || !a.is_empty() { fin_util = i + 1; }
        }
        for (a, t) in celdas.into_iter().take(fin_util) {
            if a != actual {
                linea.push_str("\x1b[0m");
                if !a.is_empty() { linea.push_str(&format!("\x1b[{}m", a)); }
                actual = a;
            }
            linea.push_str(&t);
        }
        if !actual.is_empty() { linea.push_str("\x1b[0m"); }
        out.push_str(linea.trim_end_matches(' '));
        out.push('\n');
    }
    out
}
