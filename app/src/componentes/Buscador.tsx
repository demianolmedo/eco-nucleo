import { useEffect, useRef } from "react";
import { es } from "../textos/es";
import { Icono } from "./Icono";

interface Props { valor: string; alCambiar: (v: string) => void; placeholder?: string }

/** Buscador con el atajo "/" y botón "Limpiar". La espera (260 ms) la pone quien lo usa. */
export function Buscador({ valor, alCambiar, placeholder = es.listados.buscar }: Props) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    function tecla(e: KeyboardEvent) {
      if (e.key !== "/" || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, select, [contenteditable='true']")) return;
      // solo el primer buscador visible de la pantalla responde al atajo
      const primero = Array.from(document.querySelectorAll<HTMLInputElement>("input[data-buscador]")).find((x) => x.offsetParent !== null);
      if (primero !== ref.current) return;
      e.preventDefault();
      ref.current?.focus();
    }
    document.addEventListener("keydown", tecla);
    return () => document.removeEventListener("keydown", tecla);
  }, []);
  return (
    <label className="buscador">
      <span className="solo-lector">{es.listados.buscar}</span>
      <Icono nombre="buscar" />
      <input ref={ref} className="entrada" type="search" data-buscador placeholder={placeholder} autoComplete="off" spellCheck={false} maxLength={200}
        value={valor} onChange={(e) => alCambiar(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Escape" && valor) { e.stopPropagation(); alCambiar(""); } }} />
      {valor
        ? <button type="button" className="limpiar" onClick={() => { alCambiar(""); ref.current?.focus(); }}>{es.listados.limpiar}</button>
        : <kbd className="atajo" aria-hidden="true">/</kbd>}
    </label>
  );
}
