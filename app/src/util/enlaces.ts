/**
 * Navegación limitada a la app: un enlace a otro sitio nunca se abre dentro de la ventana.
 * En Tauri se abre en el navegador del sistema (plugin opener, solo https). En el modo web (NexOS), en otra ventana del navegador.
 * En las pruebas (ni Tauri ni modo web), se bloquea.
 * Rust también corta cualquier navegación externa (src-tauri/src/lib.rs, on_navigation).
 */
export function esExterno(href: string): boolean {
  try { return new URL(href, window.location.href).origin !== window.location.origin; } catch { return true; }
}

export function abrirEnlacesAfuera(): void {
  document.addEventListener("click", (e) => {
    const a = (e.target as HTMLElement | null)?.closest?.("a[href]") as HTMLAnchorElement | null;
    if (!a || !esExterno(a.href)) return;
    e.preventDefault();
    const url = new URL(a.href);
    if (url.protocol !== "https:") return;
    if ("__TAURI_INTERNALS__" in window) {
      void import("@tauri-apps/plugin-opener").then((m) => m.openUrl(url.toString()));
    } else if (document.querySelector('meta[name="eco-servicio"]')) {
      window.open(url.toString(), "_blank", "noopener,noreferrer");   // modo web (NexOS): en otra ventana del navegador
    }
  });
}
