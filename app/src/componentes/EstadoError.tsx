import { es } from "../textos/es";
import { Boton } from "./Boton";

/** Error en una línea, qué pasó, con "Reintentar" (DISENO 7.8). */
export function EstadoError({ texto, alReintentar }: { texto: string; alReintentar: () => void }) {
  return (
    <div className="aviso-error" role="alert">
      <i className="punto" aria-hidden="true" />
      <p>{texto}</p>
      <Boton chico onClick={alReintentar}>{es.errores.reintentar}</Boton>
    </div>
  );
}
