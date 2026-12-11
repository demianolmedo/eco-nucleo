import { useEffect, useRef, useState, useSyncExternalStore } from "react";

/** true si la ventana mide 759 px o menos (DISENO 2.4: barra inferior, tarjetas, 10 filas). */
export function useVentanaChica(): boolean {
  return useMedia("(max-width: 759px)");
}
export function useMedia(consulta: string): boolean {
  return useSyncExternalStore(
    (f) => { const m = window.matchMedia(consulta); m.addEventListener("change", f); return () => m.removeEventListener("change", f); },
    () => window.matchMedia(consulta).matches,
    () => false,
  );
}

/** Valor que se actualiza recién cuando deja de cambiar por `ms` milisegundos. */
export function useEspera<T>(valor: T, ms: number): T {
  const [v, setV] = useState(valor);
  useEffect(() => { const id = setTimeout(() => setV(valor), ms); return () => clearTimeout(id); }, [valor, ms]);
  return v;
}

// Safari (WebKit) no le da el foco a un botón al hacerle clic: guardamos el último control tocado
// para poder devolverle el foco al cerrar un cajón.
let ultimoTocado: HTMLElement | null = null;
if (typeof document !== "undefined") {
  document.addEventListener("pointerdown", (e) => {
    ultimoTocado = (e.target as HTMLElement | null)?.closest?.("button, a[href], input, select, textarea") as HTMLElement | null;
  }, true);
}

/** Foco atrapado dentro de `ref` mientras `activo`; devuelve el foco al cerrar. */
export function useAtraparFoco(ref: React.RefObject<HTMLElement | null>, activo: boolean) {
  const antes = useRef<Element | null>(null);
  useEffect(() => {
    if (!activo) return;
    antes.current = document.activeElement && document.activeElement !== document.body ? document.activeElement : ultimoTocado;
    const el = ref.current;
    const inicial = el?.querySelector<HTMLElement>("[data-foco-inicial]") ?? el?.querySelector<HTMLElement>("h2[tabindex='-1']") ?? el;
    // si el foco ya entró al cajón (el dueño o una prueba ya está navegando adentro), no se lo quitamos
    requestAnimationFrame(() => { if (!el?.contains(document.activeElement)) inicial?.focus(); });
    function tecla(e: KeyboardEvent) {
      if (e.key !== "Tab" || !el) return;
      const f = Array.from(el.querySelectorAll<HTMLElement>('a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])')).filter((x) => x.offsetParent !== null);
      if (!f.length) return;
      const primero = f[0], ultimo = f[f.length - 1];
      if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus(); }
      else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus(); }
    }
    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("keydown", tecla);
      const a = antes.current as HTMLElement | null;
      if (a && typeof a.focus === "function") a.focus();
    };
  }, [activo, ref]);
}
