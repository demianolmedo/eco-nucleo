/**
 * Conciencia de la máquina: lo que Nexo sabe del equipo. Pestaña de la ficha del coordinador, solo con la isla (NexOS).
 * El interruptor "Nexo mira el equipo" y "Borrar lo anotado" se confirman en la isla (verificación por retorno): la app
 * no cambia nada sola. La bitácora sigue la regla de listados (GET /v1/maquina). Dirección: #/nexo/equipo.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../../api/cliente";
import { TEMAS_MAQUINA, type AjustesMaquina, type EventoMaquina, type ParamsListado } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { Dialogo } from "../../componentes/Dialogo";
import { EstadoError } from "../../componentes/EstadoError";
import { useFranja } from "../../componentes/Franja";
import { Interruptor } from "../../componentes/Interruptor";
import { TablaPaginada, type Columna } from "../../componentes/TablaPaginada";
import { es, t } from "../../textos/es";

const M = es.maquina;
type Hecho = Promise<void>;
type Pedido = () => Hecho;
const PUNTO = { info: "apagado", novedad: "ok", aviso: "aviso" } as const;
const hora = (seg: number) => new Date(seg * 1000).toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export function EquipoMaquina({ cliente }: { cliente: Cliente }) {
  const franja = useFranja();
  const [aj, setAj] = useState<AjustesMaquina | null>(null);
  const [error, setError] = useState(false);
  const [vuelta, setVuelta] = useState(0);
  const [ocupado, setOcupado] = useState(false);
  const [preguntar, setPreguntar] = useState(false);
  const leer = useCallback(() => { setError(false); cliente.maquinaAjustes().then(setAj).catch(() => setError(true)); }, [cliente]);
  useEffect(leer, [leer, vuelta]);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("maquina", p), [cliente]);

  async function enLaIsla(f: Pedido, aviso: string) {
    setOcupado(true);
    try { await f(); franja({ texto: aviso }); }
    catch (e) { const m = String((e as Error).message); franja({ texto: m === "cancelado" ? M.cancelado : t(M.fallo, { motivo: m }) }); }
    finally { setOcupado(false); setVuelta((v) => v + 1); }
  }
  const borrar = (que: "todo") => void enLaIsla(() => cliente.borrarEquipo(que), M.borrado);

  const columnas: Columna<EventoMaquina>[] = useMemo(() => [
    { id: "que", titulo: M.columnas.que, principal: true, ordena: false, csv: (e) => e.que,
      celda: (e) => (
        <div className="capacidad">
          <span className="estado"><i className={"punto " + PUNTO[e.grav]} aria-hidden="true" /><span className="titulo-fila">{e.que}</span></span>
          {e.n && <span className="sub">{t(M.repetido, { n: e.n })}</span>}
        </div>
      ) },
    { id: "tema", titulo: M.columnas.tema, csv: (e) => M.temas[e.tema], celda: (e) => <span className="marca-tipo">{M.temas[e.tema]}</span> },
    { id: "cuando", titulo: M.columnas.cuando, der: true, csv: (e) => e.cuando,
      celda: (e) => <span className="cifra">{hora(e.t)}</span> },
  ], []);

  if (error) return <EstadoError texto={M.noSePudo} alReintentar={leer} />;
  return (
    <div className="grupo-campos equipo-maquina" data-maquina>
      <p className="apoyo">{M.explica}</p>
      <section className="sub-seccion" aria-labelledby="et-maq-mira">
        <div className="muestra-fila fila-mira">
          <Interruptor id="maq-mira" activo={!!aj?.activo} nombre={M.mira} deshabilitado={!aj || ocupado}
            alCambiar={(v) => void enLaIsla(() => cliente.mirarEquipo(v), v ? M.prendido : M.apagado)} />
          <div className="texto">
            <h3 className="titulo-seccion" id="et-maq-mira">{M.mira}</h3>
            <span className="apoyo">{!aj ? "" : aj.activo ? M.miraSi : M.miraNo}{aj ? " · " + (aj.dias ? t(M.ocupa, { dias: aj.dias, mb: aj.ocupa_mb.toLocaleString("es") }) : M.nada) : ""}</span>
          </div>
        </div>
      </section>
      <section className="sub-seccion" aria-labelledby="et-maq-nombres">
        <div className="muestra-fila fila-mira">
          <Interruptor id="maq-nombres" activo={aj?.nombres_archivos !== false} nombre={M.nombres} deshabilitado={!aj || ocupado}
            alCambiar={(v) => void enLaIsla(() => cliente.nombresArchivos(v), M.nombresListo)} />
          <div className="texto">
            <h3 className="titulo-seccion" id="et-maq-nombres">{M.nombres}</h3>
            <span className="apoyo">{aj?.nombres_archivos === false ? M.nombresNo : M.nombresSi}</span>
          </div>
        </div>
        {aj?.al_motor && <p className="apoyo al-motor" data-al-motor><b>{M.alMotor}:</b> {aj.al_motor.texto}</p>}
      </section>
      {aj && aj.pendientes.length > 0 && (
        <section className="sub-seccion" aria-labelledby="et-maq-pend">
          <h3 className="titulo-seccion" id="et-maq-pend">{M.pendientes}</h3>
          <ul className="formas">
            {aj.pendientes.map((p) => (
              <li key={p.clave}><i className={"punto " + PUNTO[p.grav]} aria-hidden="true" />
                <span>{p.que}<span className="apoyo"> · {t(M.veces, { n: p.veces })}{p.primera ? " · " + t(M.desde, { cuando: hora(p.primera) }) : ""}</span></span></li>
            ))}
          </ul>
        </section>
      )}
      <section className="sub-seccion" aria-labelledby="et-maq-bit">
        <h3 className="titulo-seccion" id="et-maq-bit">{M.bitacora}</h3>
        <TablaPaginada<EventoMaquina> clave="mq" titulo={M.bitacora} columnas={columnas} cargar={cargar} idDe={(e) => e.id}
          ordenInicial="cuando:desc" placeholder={M.buscar} vuelta={vuelta}
          filtros={[
            { id: "tema", tipo: "chips", contar: true, titulo: M.columnas.tema, opciones: TEMAS_MAQUINA.map((x) => ({ valor: x, texto: M.temas[x] })) },
            { id: "grav", tipo: "chips", contar: true, titulo: M.columnas.grav, opciones: (["aviso", "novedad", "info"] as const).map((x) => ({ valor: x, texto: M.grav[x] })) },
          ]}
          vacio={{ titulo: aj && !aj.dias ? M.vacioTodo : M.vacio }} />
        {aj && aj.dias > 0 && (
          <div className="acciones-fin">
            <span className="apoyo">{M.queda}</span>
            <Boton variante="peligro" disabled={ocupado} onClick={() => setPreguntar(true)}>{M.borrar}</Boton>
          </div>
        )}
      </section>
      <Dialogo abierto={preguntar} peligro texto={M.confirmarTodo} si={M.borrarTodo} no={es.equipo.pausar.no}
        alCancelar={() => setPreguntar(false)} alAceptar={() => { setPreguntar(false); borrar("todo"); }} />
    </div>
  );
}
