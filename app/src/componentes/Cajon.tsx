import { useEffect, useId, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { es } from "../textos/es";
import { useAtraparFoco } from "../util/ganchos";
import { Boton } from "./Boton";

interface Props {
  abierto: boolean; alCerrar: () => void; titulo: string; children: ReactNode; pie?: ReactNode;
  /** "lateral": cajón de 520 px desde la derecha. "hoja": hoja inferior (filtros en ventana chica). */
  forma?: "lateral" | "hoja";
  /** Lo que va en la misma fila que el título (foto, estado, menú). */
  cabecera?: ReactNode;
  /** Lo que va después del título, antes de cerrar (estado y menú). */
  cabeceraFin?: ReactNode;
}

/** Cajón: atrapa el foco, lo devuelve al cerrar, se cierra con Esc y con el velo. Solo transform y opacity (DISENO 2.3). */
export function Cajon({ abierto, alCerrar, titulo, children, pie, forma = "lateral", cabecera, cabeceraFin }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const idT = useId();
  useAtraparFoco(ref, abierto);
  useEffect(() => {
    if (!abierto) return;
    const tecla = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); alCerrar(); } };
    document.addEventListener("keydown", tecla);
    return () => document.removeEventListener("keydown", tecla);
  }, [abierto, alCerrar]);
  const clase = forma === "hoja" ? "hoja hoja-pagina" + (abierto ? " abierta" : "") : "cajon" + (abierto ? " abierto" : "");
  return createPortal(
    <>
      <div className={"velo" + (abierto ? " abierto" : "")} onClick={alCerrar} aria-hidden="true" />
      <div ref={ref} className={clase} role="dialog" aria-modal="true" aria-labelledby={idT} aria-hidden={!abierto} inert={!abierto}>
        <div className="cajon-cabeza">
          {cabecera && <div className="cabecera-extra">{cabecera}</div>}
          <div className="ficha-nombre"><h2 id={idT} tabIndex={-1}>{titulo}</h2></div>
          {cabeceraFin && <div className="cabecera-extra">{cabeceraFin}</div>}
          <Boton variante="fantasma" soloIcono icono="cerrar" aria-label={es.extra.cerrar} onClick={alCerrar} />
        </div>
        <div className="cajon-cuerpo">{children}</div>
        {pie && <div className="cajon-pie">{pie}</div>}
      </div>
    </>,
    document.body,
  );
}
