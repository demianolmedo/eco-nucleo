import { useEffect, useId, useRef } from "react";
import { createPortal } from "react-dom";
import { useAtraparFoco } from "../util/ganchos";
import { Boton } from "./Boton";

interface Props { abierto: boolean; texto: string; si: string; no: string; peligro?: boolean; alAceptar(): void; alCancelar(): void }

/** Confirmación en una línea (pausar, quitar, olvidar, descartar). La abre la persona; nunca aparece sola. */
export function Dialogo({ abierto, texto, si, no, peligro, alAceptar, alCancelar }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useAtraparFoco(ref, abierto);
  useEffect(() => {
    if (!abierto) return;
    const t = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); alCancelar(); } };
    document.addEventListener("keydown", t, true);
    return () => document.removeEventListener("keydown", t, true);
  }, [abierto, alCancelar]);
  return createPortal(
    <>
      <div className={"velo velo-dialogo" + (abierto ? " abierto" : "")} onClick={alCancelar} aria-hidden="true" />
      <div ref={ref} className={"dialogo" + (abierto ? " abierto" : "")} role="alertdialog" aria-modal="true" aria-describedby={id} aria-hidden={!abierto} inert={!abierto}>
        <p id={id}>{texto}</p>
        <div className="hoja-pie">
          <Boton onClick={alCancelar} data-foco-inicial>{no}</Boton>
          <Boton variante={peligro ? "peligro" : "principal"} onClick={alAceptar}>{si}</Boton>
        </div>
      </div>
    </>,
    document.body,
  );
}
