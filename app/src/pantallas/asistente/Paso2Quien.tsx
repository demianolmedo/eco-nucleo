/** Paso 2: quién les va a escribir. Con "También mi equipo", la nota y el paso 5 ofrece primero la clave. */
import { es } from "../../textos/es";
import { OpcionesGrandes } from "./OpcionesGrandes";
import type { PropsPaso } from "./tipos";

export function Paso2Quien({ e, cambiar }: PropsPaso) {
  const T = es.asistente.paso2;
  return (
    <>
      <OpcionesGrandes nombre={es.asistente.pasos[1].titular} valor={e.quien} alElegir={(v) => cambiar({ quien: v as "yo" | "equipo" })}
        opciones={[{ valor: "yo", titulo: T.soloYo }, { valor: "equipo", titulo: T.equipo }]} />
      {e.quien === "equipo" && <p className="nota" role="status"><i className="punto azul" aria-hidden="true" />{T.nota}</p>}
    </>
  );
}
