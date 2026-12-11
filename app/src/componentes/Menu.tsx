import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

export interface ItemMenu { texto: string; alElegir(): void; peligro?: boolean; separado?: boolean }
interface Props { ancla: HTMLElement | null; items: ItemMenu[]; alCerrar(): void; nombre: string }

/** Menú desplegable (role="menu"): flechas, Inicio, Fin, Esc y foco devuelto al botón (transitions-dev, menu dropdown). */
export function Menu({ ancla, items, alCerrar, nombre }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);
  useLayoutEffect(() => {
    if (!ancla) return;
    const r = ancla.getBoundingClientRect();
    setPos({ top: Math.min(r.bottom + 4, window.innerHeight - 40 * items.length - 16), left: Math.max(8, Math.min(r.right - 180, window.innerWidth - 188)) });
    requestAnimationFrame(() => ref.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus());
  }, [ancla, items.length]);
  useEffect(() => {
    if (!ancla) return;
    const fuera = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node) && e.target !== ancla) cerrar(); };
    document.addEventListener("pointerdown", fuera, true);
    return () => document.removeEventListener("pointerdown", fuera, true);
  });
  function cerrar() { alCerrar(); ancla?.focus(); }
  function tecla(e: React.KeyboardEvent) {
    const bs = Array.from(ref.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? []);
    const i = bs.indexOf(document.activeElement as HTMLElement);
    const n = e.key === "ArrowDown" ? i + 1 : e.key === "ArrowUp" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? bs.length - 1 : null;
    if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); cerrar(); return; }
    if (n !== null) { e.preventDefault(); bs[(n + bs.length) % bs.length]?.focus(); }
  }
  if (!ancla) return null;
  return createPortal(
    <div ref={ref} className={"menu" + (pos ? " abierto" : "")} role="menu" aria-label={nombre} onKeyDown={tecla} style={pos ? { top: pos.top + "px", left: pos.left + "px" } : undefined}>
      {items.map((it) => (
        <div key={it.texto} role="none">
          {it.separado && <hr />}
          <button type="button" role="menuitem" className={it.peligro ? "peligro" : undefined} tabIndex={-1} onClick={() => { alCerrar(); it.alElegir(); }}>{it.texto}</button>
        </div>
      ))}
    </div>,
    document.body,
  );
}
