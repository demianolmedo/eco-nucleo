/**
 * Paso 1. Además de "Empezar" (abajo), el recorrido de prueba (fase 11b): un botón secundario "Ver demostración" con su
 * línea de apoyo. No es un paso del asistente y no mueve los puntos de avance.
 */
import { Boton } from "../../componentes/Boton";
import { irA } from "../../rutas";
import { es } from "../../textos/es";
import type { PropsPaso } from "./tipos";

export function Paso1Bienvenida({ e }: PropsPaso) {
  const R = es.asistente.recorrido;
  return (
    <div className="ver-demo">
      <Boton onClick={() => irA("recorrido", new URLSearchParams({ contestado: e.quien_contestado ? "1" : "0" }))}>{R.ver}</Boton>
      <span className="apoyo">{R.verApoyo}</span>
    </div>
  );
}
