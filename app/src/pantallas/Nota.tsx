/** Cajón de una nota (DISENO 4.6): texto, de dónde vino, a quién nombra, "Editar", "Olvidar" (papelera de 30 días) y "Deshacer un cambio". */
import { useEffect, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { NotaCompleta } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Dialogo } from "../componentes/Dialogo";
import { EstadoError } from "../componentes/EstadoError";
import { useFranja } from "../componentes/Franja";
import { es, t } from "../textos/es";

const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", year: "numeric" });

export function Nota({ id, alCerrar, alCambio, cliente }: { id: string | null; alCerrar(): void; alCambio(): void; cliente: Cliente }) {
  const franja = useFranja();
  const [nota, setNota] = useState<NotaCompleta | null>(null);
  const [error, setError] = useState(false);
  const [editando, setEditando] = useState<string | null>(null);
  const [olvidar, setOlvidar] = useState(false);
  const [vuelta, setVuelta] = useState(0);
  useEffect(() => {
    if (!id) { setNota(null); return; }
    setError(false); setEditando(null);
    cliente.nota(id).then(setNota).catch(() => setError(true));
  }, [id, cliente, vuelta]);
  const guardar = async () => {
    try { await cliente.editarNota(id!, editando!); setEditando(null); setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo }); alCambio(); }
    catch { franja({ texto: es.errores.guardar }); }
  };
  return (
    <>
      <Cajon abierto={!!id} alCerrar={alCerrar} titulo={nota?.titulo ?? ""}
        pie={nota && (editando !== null
          ? <><span className="estado-pie" /><Boton onClick={() => setEditando(null)}>{es.equipo.pie.descartar}</Boton><Boton variante="principal" onClick={guardar}>{es.extra.guardarNota}</Boton></>
          : <><span className="estado-pie" /><Boton variante="fantasma" onClick={async () => { await cliente.deshacerNota(id!); setVuelta((v) => v + 1); franja({ texto: es.equipo.deshacer.listo }); }}>{es.equipo.memoria.deshacerCambio}</Boton>
              <Boton variante="peligro" onClick={() => setOlvidar(true)}>{es.equipo.memoria.olvidar}</Boton><Boton onClick={() => setEditando(nota.texto)}>{es.equipo.memoria.editar}</Boton></>)}>
        {error && <EstadoError texto={es.errores.carga} alReintentar={() => setVuelta((v) => v + 1)} />}
        {nota && (
          <>
            {nota.origen === "conversacion" && <span className="marca-tipo">{es.memoria.busqueda.conversacion}</span>}
            {editando !== null
              ? <div className="campo"><label htmlFor="nota-texto">{es.extra.textoNota}</label><textarea id="nota-texto" className="entrada nota-editor" value={editando} maxLength={200000} onChange={(e) => setEditando(e.target.value)} data-foco-inicial /></div>
              : <pre className="tarjeta texto-crudo nota-texto">{nota.texto}</pre>}
            <dl className="datos">
              <dt>{es.memoria.columnas.origen}</dt>
              <dd>{nota.vino ? t(es.equipo.origen.anoto, { agente: nota.vino.quien, fecha: fecha.format(new Date(nota.fecha)) }) + " · " + (nota.vino.desde === "conversacion" ? es.equipo.origen.conversacion : es.equipo.origen.archivo) + " · " + nota.vino.ref : "—"}</dd>
              {!!nota.nombra?.length && <><dt>{es.equipo.origen.nombra}</dt><dd>{nota.nombra.join(", ")}</dd></>}
            </dl>
          </>
        )}
      </Cajon>
      <Dialogo abierto={olvidar} texto={es.equipo.olvidar.pregunta} si={es.equipo.olvidar.si} no={es.equipo.olvidar.no} peligro alCancelar={() => setOlvidar(false)}
        alAceptar={async () => {
          setOlvidar(false);
          try {
            await cliente.olvidarNota(id!); const nid = id!; alCerrar(); alCambio();
            franja({ texto: es.equipo.deshacer.listo, deshacer: () => { void cliente.recuperarNota(nid).then(alCambio); } });
          } catch { franja({ texto: es.errores.guardar }); }
        }} />
    </>
  );
}
