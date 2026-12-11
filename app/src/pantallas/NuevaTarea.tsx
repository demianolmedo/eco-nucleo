/** "+ Tarea" (DISENO 4.5): qué hay que hacer, quién y cuándo (ahora, repetir cada día o cada semana a una hora, o una vez: recordatorio). */
import { useState } from "react";
import type { Cliente } from "../api/cliente";
import { AGENTES } from "../api/doble";
import { NuevaTarea as EsquemaNueva } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Campo } from "../componentes/Campo";
import { useFranja } from "../componentes/Franja";
import { es } from "../textos/es";

const CUANDO = [["ahora", es.tareas.nueva.ahora], ["repetir", es.tareas.nueva.repetir], ["una-vez", es.extra.unaVezCuando]] as const;

export function NuevaTarea({ abierta, alCerrar, alCreada, cliente }: { abierta: boolean; alCerrar(): void; alCreada(): void; cliente: Cliente }) {
  const franja = useFranja();
  const [que, setQue] = useState("");
  const [quien, setQuien] = useState<string>(AGENTES[0].nombre);
  const [cuando, setCuando] = useState<"ahora" | "repetir" | "una-vez">("ahora");
  const [repetir, setRepetir] = useState<"cada-dia" | "cada-semana">("cada-dia");
  const [hora, setHora] = useState("09:00");
  const [fecha, setFecha] = useState(new Date(Date.now() + 864e5).toISOString().slice(0, 10));
  const [error, setError] = useState(false);
  const [guardando, setGuardando] = useState(false);
  async function crear() {
    const v = EsquemaNueva.safeParse({ titulo: que, agente: quien, cuando, ...(cuando === "repetir" ? { repetir, hora } : cuando === "una-vez" ? { hora, fecha } : {}) });
    if (!v.success) { setError(true); return; }
    setGuardando(true);
    try { await cliente.crearTarea(v.data); setQue(""); setError(false); franja({ texto: es.equipo.deshacer.listo }); alCreada(); alCerrar(); }
    catch { franja({ texto: es.errores.guardar }); } finally { setGuardando(false); }
  }
  return (
    <Cajon abierto={abierta} alCerrar={alCerrar} titulo={es.tareas.nueva.boton}
      pie={<><span className="estado-pie" /><Boton onClick={alCerrar}>{es.equipo.pausar.no}</Boton><Boton variante="principal" ocupado={guardando} onClick={crear}>{es.tareas.nueva.crear}</Boton></>}>
      <div className="grupo-campos">
        <Campo etiqueta={es.tareas.nueva.que} multilinea maxLength={300} value={que} data-foco-inicial error={error && !que.trim() ? es.tareas.nueva.que : null}
          onChange={(e) => setQue((e.target as unknown as HTMLTextAreaElement).value)} />
        <div className="campo">
          <label htmlFor="t-quien">{es.tareas.nueva.quien}</label>
          <select id="t-quien" className="entrada" value={quien} onChange={(e) => setQuien(e.target.value)}>{AGENTES.map((a) => <option key={a.nombre} value={a.nombre}>{a.visible}</option>)}</select>
        </div>
        <div className="campo">
          <span className="etiqueta" id="t-cuando">{es.tareas.nueva.cuando}</span>
          <div className="opciones" role="radiogroup" aria-labelledby="t-cuando">
            {CUANDO.map(([v, txt]) => <button key={v} type="button" className="opcion" role="radio" aria-checked={cuando === v} onClick={() => setCuando(v)}>{txt}</button>)}
          </div>
        </div>
        {cuando === "repetir" && (
          <div className="opciones" role="radiogroup" aria-label={es.tareas.nueva.repetir}>
            <button type="button" className="opcion" role="radio" aria-checked={repetir === "cada-dia"} onClick={() => setRepetir("cada-dia")}>{es.tareas.nueva.cadaDia}</button>
            <button type="button" className="opcion" role="radio" aria-checked={repetir === "cada-semana"} onClick={() => setRepetir("cada-semana")}>{es.tareas.nueva.cadaSemana}</button>
          </div>
        )}
        {cuando !== "ahora" && (
          <div className="fila-2">
            {cuando === "una-vez" && <Campo etiqueta={es.extra.fecha} type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} />}
            <Campo etiqueta={es.actividad.columnas.hora} type="time" value={hora} onChange={(e) => setHora(e.target.value)} />
          </div>
        )}
      </div>
    </Cajon>
  );
}
