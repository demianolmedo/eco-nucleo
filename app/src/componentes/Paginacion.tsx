import { useState } from "react";
import { TAMANOS_PAGINA } from "../api/esquemas";
import { es, miles, t } from "../textos/es";
import { Boton } from "./Boton";

interface Props {
  pagina: number; porPagina: number; total: number; compacta: boolean;
  alIr: (p: number) => void; alCambiarTamano: (n: number) => void;
}

/** Contador "1-25 de 1.234", selector 10/25/50/100, primera, anterior, siguiente, última e "Ir a". En ventana chica, compacta. */
export function Paginacion({ pagina, porPagina, total, compacta, alIr, alCambiarTamano }: Props) {
  const [ir, setIr] = useState("");
  const pmax = Math.max(1, Math.ceil(total / porPagina));
  const desde = total ? (pagina - 1) * porPagina + 1 : 0;
  const hasta = Math.min(total, pagina * porPagina);
  const contador = t(es.listados.contador, { desde: miles(desde), hasta: miles(hasta), total: miles(total) });
  if (compacta) {
    return (
      <nav className="paginacion" aria-label={es.extra.paginas}>
        <span className="compacta-fila">
          <Boton disabled={pagina <= 1} onClick={() => alIr(pagina - 1)}>{es.listados.anterior}</Boton>
          <span className="num" data-contador-chico>{t(es.listados.compacta, { n: miles(pagina), total: miles(pmax) })}</span>
          <Boton disabled={pagina >= pmax} onClick={() => alIr(pagina + 1)}>{es.listados.siguiente}</Boton>
        </span>
        <span className="solo-lector" data-contador aria-live="polite">{contador}</span>
      </nav>
    );
  }
  return (
    <nav className="paginacion" aria-label={es.extra.paginas}>
      <span className="conteo" data-contador aria-live="polite">{contador}</span>
      <span className="tam" role="group" aria-label={es.extra.porPagina}>
        {TAMANOS_PAGINA.map((n) => (
          <button key={n} type="button" aria-pressed={n === porPagina} onClick={() => alCambiarTamano(n)}>{n}</button>
        ))}
      </span>
      <span className="pasos">
        <Boton soloIcono icono="primera" aria-label={es.listados.primera} disabled={pagina <= 1} onClick={() => alIr(1)} />
        <Boton soloIcono icono="anterior" aria-label={es.listados.anterior} disabled={pagina <= 1} onClick={() => alIr(pagina - 1)} />
        <span className="num" data-pagina>{t(es.listados.pagina, { n: miles(pagina), total: miles(pmax) })}</span>
        <Boton soloIcono icono="siguiente" aria-label={es.listados.siguiente} disabled={pagina >= pmax} onClick={() => alIr(pagina + 1)} />
        <Boton soloIcono icono="ultima" aria-label={es.listados.ultima} disabled={pagina >= pmax} onClick={() => alIr(pmax)} />
        <input className="entrada ir" inputMode="numeric" placeholder={es.listados.irA} aria-label={es.listados.irA} value={ir}
          onChange={(e) => setIr(e.target.value.replace(/\D/g, "").slice(0, 6))}
          onKeyDown={(e) => { if (e.key === "Enter") { const n = parseInt(ir, 10); if (n >= 1) { alIr(Math.min(n, pmax)); setIr(""); } } }} />
      </span>
    </nav>
  );
}
