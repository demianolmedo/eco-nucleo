/** Paso 4: tres renglones que se tildan según la etapa que informa el núcleo. Sin barra de porcentaje falsa. */
import { Icono } from "../../componentes/Icono";
import { es } from "../../textos/es";
import { renglonesInstalacion } from "./maquina";
import type { PropsPaso } from "./tipos";

export function Paso4Instalar({ instalacion }: PropsPaso) {
  const T = es.asistente.paso4;
  const marcas = renglonesInstalacion(instalacion);
  return (
    <ul className="renglones" aria-live="polite">
      {[T.descargando, T.firma, T.listo].map((r, i) => (
        <li key={r} className={marcas[i] || undefined} data-renglon={i + 1}><span className="marca-paso" aria-hidden="true"><Icono nombre="listo" /></span>{r}</li>
      ))}
    </ul>
  );
}
