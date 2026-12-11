/** Grupo de opciones como tarjetas grandes, con semántica de radio y flechas del teclado. */
import { useRef, type ReactNode } from "react";

interface Opcion { valor: string; titulo: string; sub?: string; estado?: ReactNode; apagada?: boolean }
export function OpcionesGrandes({ nombre, valor, opciones, alElegir, compactas }: { nombre: string; valor: string; opciones: Opcion[]; alElegir(v: string): void; compactas?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const activas = opciones.filter((o) => !o.apagada);
  function tecla(ev: React.KeyboardEvent) {
    const d = ev.key === "ArrowRight" || ev.key === "ArrowDown" ? 1 : ev.key === "ArrowLeft" || ev.key === "ArrowUp" ? -1 : 0;
    if (!d) return;
    ev.preventDefault();
    const i = activas.findIndex((o) => o.valor === valor);
    const sig = activas[(i + d + activas.length) % activas.length];
    alElegir(sig.valor);
    ref.current?.querySelector<HTMLElement>(`[data-valor="${sig.valor}"]`)?.focus();
  }
  return (
    <div className={"opciones-grandes" + (compactas ? " compactas" : "")} role="radiogroup" aria-label={nombre} ref={ref} onKeyDown={tecla}>
      {opciones.map((o) => (
        <button key={o.valor} type="button" role="radio" className="opcion-grande" data-valor={o.valor} aria-checked={o.valor === valor}
          tabIndex={o.valor === valor ? 0 : -1} disabled={o.apagada} aria-disabled={o.apagada || undefined} onClick={() => alElegir(o.valor)}>
          <b>{o.titulo}</b>
          {o.sub && <span>{o.sub}</span>}
          {o.estado && <span className="estado">{o.estado}</span>}
        </button>
      ))}
    </div>
  );
}
