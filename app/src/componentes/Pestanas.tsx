import { useLayoutEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

interface Pestana { id: string; texto: string; contenido: ReactNode }
interface Props { pestanas: Pestana[]; activa: string; alCambiar: (id: string) => void; nombre: string }

/** Pestañas con el patrón tablist: flechas, Inicio y Fin. El subrayado se desliza con transform (transitions-dev, tabs sliding). */
export function Pestanas({ pestanas, activa, alCambiar, nombre }: Props) {
  const lista = useRef<HTMLDivElement>(null);
  const [marca, setMarca] = useState({ x: 0, w: 0 });
  useLayoutEffect(() => {
    const b = lista.current?.querySelector<HTMLElement>(`[data-id="${CSS.escape(activa)}"]`);
    if (b) setMarca({ x: b.offsetLeft, w: b.offsetWidth });
  }, [activa, pestanas.length]);

  function tecla(e: KeyboardEvent) {
    const i = pestanas.findIndex((p) => p.id === activa);
    const n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? pestanas.length - 1 : null;
    if (n === null) return;
    e.preventDefault();
    const sig = pestanas[(n + pestanas.length) % pestanas.length];
    alCambiar(sig.id);
    lista.current?.querySelector<HTMLElement>(`[data-id="${CSS.escape(sig.id)}"]`)?.focus();
  }
  const actual = pestanas.find((p) => p.id === activa) ?? pestanas[0];
  return (
    <div className="grupo-pestanas">
      <div className="pestanas" role="tablist" aria-label={nombre} ref={lista} onKeyDown={tecla}>
        {pestanas.map((p) => (
          <button key={p.id} type="button" role="tab" data-id={p.id} id={"tab-" + p.id} aria-controls={"panel-" + p.id}
            aria-selected={p.id === actual.id} tabIndex={p.id === actual.id ? 0 : -1} onClick={() => alCambiar(p.id)}>
            {p.texto}
          </button>
        ))}
        <span className="subrayado" aria-hidden="true" style={{ width: marca.w + "px", transform: `translateX(${marca.x}px)` }} />
      </div>
      <div role="tabpanel" id={"panel-" + actual.id} aria-labelledby={"tab-" + actual.id} tabIndex={0} key={actual.id}>{actual.contenido}</div>
    </div>
  );
}
