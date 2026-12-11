/** Paso 6, preguntas (fase 11b): una sola pantalla; las de texto con un campo corto, las de elegir con chips. Solo el nombre es obligatorio. */
import { Campo } from "../../componentes/Campo";
import type { Plantilla } from "../../api/esquemas";

export function Paso6Preguntas({ plantilla, respuestas, alCambiar }: { plantilla: Plantilla; respuestas: Record<string, string>; alCambiar(r: Record<string, string>): void }) {
  const poner = (k: string, v: string) => alCambiar({ ...respuestas, [k]: v });
  return (
    <div className="preguntas">
      {plantilla.preguntas.map((q) => q.tipo === "texto" ? (
        <Campo key={q.clave} etiqueta={q.texto} maxLength={q.max} value={respuestas[q.clave] ?? ""} required={q.obligatoria} aria-required={q.obligatoria || undefined}
          data-pregunta={q.clave} onChange={(ev) => poner(q.clave, ev.target.value.replace(/[\r\n]+/g, " "))} />
      ) : (
        <div className="campo" key={q.clave} role="radiogroup" aria-label={q.texto} data-pregunta={q.clave}>
          <span className="etiqueta">{q.texto}</span>
          <div className="chips">
            {q.opciones!.map((o) => (
              <button key={o} type="button" role="radio" className="chip" aria-checked={respuestas[q.clave] === o} onClick={() => poner(q.clave, o)}>{o}</button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
