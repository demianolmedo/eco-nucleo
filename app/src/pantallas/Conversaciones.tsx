/**
 * Conversaciones (decisión del dueño del 10-dic: la isla muestra las últimas 5 y "Ver todo" abre esto): el historial
 * completo de lo que se le pidió a cada agente, por la isla, Telegram, la app o la voz, con su estado. Respondidos,
 * fallidos, los que pidieron permiso y los que recibieron "Ahora no". Una sola lista con la regla de listados
 * (TablaPaginada: paginación, buscador, filtros por agente, canal, estado y fecha, orden y estados). Al abrir una, la
 * conversación completa con su historia. Direcciones: #/conversaciones, ?cv_agente=<agente> y ?id=<conversación>.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { Conversacion, ConversacionDetalle, ParamsListado } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { EstadoError } from "../componentes/EstadoError";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { cambiarParams, useUbicacion } from "../rutas";
import { es, t } from "../textos/es";

const C = es.conversaciones;
const PUNTO: Record<Conversacion["estado"], string> = { hecho: "ok", fallo: "error", pide_permiso: "aviso", ahora_no: "apagado", cancelado: "apagado" };
const hora = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "");

export function Conversaciones({ cliente }: { cliente: Cliente }) {
  const { params } = useUbicacion();
  const abierta = params.get("id");
  const [agentes, setAgentes] = useState<{ nombre: string; nombre_visible: string }[]>([]);
  useEffect(() => { cliente.equipo().then((e) => setAgentes(e.agentes.map((a) => ({ nombre: a.nombre, nombre_visible: a.nombre_visible })))).catch(() => {}); }, [cliente]);
  const cargar = useCallback((p: ParamsListado) => cliente.listar("conversaciones", p), [cliente]);
  // el enlace de la isla (?cv_agente=) vale antes de que lleguen los agentes: la tabla solo acepta valores de sus opciones
  const agenteURL = params.get("cv_agente");
  const opcionesAgente = agentes.length ? agentes.map((a) => ({ valor: a.nombre, texto: a.nombre_visible }))
    : agenteURL && /^[a-z0-9-]{1,40}$/.test(agenteURL) ? [{ valor: agenteURL, texto: agenteURL }] : [];
  const columnas: Columna<Conversacion>[] = useMemo(() => [
    { id: "pedido_corto", titulo: C.columnas.pedido, principal: true, ordena: false, csv: (c) => c.pedido_corto,
      celda: (c) => (
        <div className="capacidad">
          <button type="button" className="enlace titulo-fila texto-pedido" onClick={() => cambiarParams({ id: c.id })}>{c.pedido_corto || C.sinTexto}</button>
          {c.error && <span className="sub">{c.error}</span>}
        </div>
      ) },
    { id: "agente", titulo: C.columnas.agente, csv: (c) => c.nombre_visible, celda: (c) => c.nombre_visible },
    { id: "canal", titulo: C.columnas.canal, ordena: false, csv: (c) => C.canales[c.canal], celda: (c) => <span className="marca-tipo">{C.canales[c.canal]}</span> },
    { id: "estado", titulo: C.columnas.estado, csv: (c) => C.estados[c.estado],
      celda: (c) => <span className="estado"><i className={"punto " + PUNTO[c.estado]} aria-hidden="true" />{C.estados[c.estado]}</span> },
    { id: "cuando", titulo: C.columnas.cuando, der: true, csv: (c) => c.cuando ?? "", celda: (c) => <span className="cifra">{hora(c.cuando)}</span> },
  ], []);
  const opciones = <T extends string>(o: Record<T, string>) => (Object.keys(o) as T[]).map((valor) => ({ valor, texto: o[valor] }));
  return (
    <div className="cascaron conversaciones">
      <p className="apoyo capacidades-cabeza">{C.explica}</p>
      <TablaPaginada<Conversacion> clave="cv" titulo={es.marco.secciones.conversaciones} columnas={columnas} cargar={cargar} idDe={(c) => c.id}
        ordenInicial="cuando:desc" placeholder={C.buscar} exportar={{ archivo: "conversaciones" }}
        filtros={[
          { id: "canal", tipo: "chips", contar: true, titulo: C.columnas.canal, opciones: opciones(C.canales) },
          { id: "estado", tipo: "chips", contar: true, titulo: C.columnas.estado, opciones: opciones(C.estados) },
          { id: "agente", tipo: "select", titulo: C.columnas.agente, opciones: opcionesAgente },
          { id: "fecha", tipo: "select", titulo: es.extra.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
        ]}
        vacio={{ titulo: C.vacio }} />
      <CajonConversacion cliente={cliente} id={abierta} alCerrar={() => cambiarParams({ id: null })} />
    </div>
  );
}

function CajonConversacion({ cliente, id, alCerrar }: { cliente: Cliente; id: string | null; alCerrar(): void }) {
  const [c, setC] = useState<ConversacionDetalle | null>(null);
  const [error, setError] = useState(false);
  const [intento, setIntento] = useState(0);
  useEffect(() => {
    setC(null); setError(false);
    if (!id) return;
    let vivo = true;
    cliente.conversacion(id).then((x) => { if (vivo) setC(x); }).catch(() => { if (vivo) setError(true); });
    return () => { vivo = false; };
  }, [cliente, id, intento]);
  return (
    <Cajon abierto={!!id} alCerrar={alCerrar} titulo={c ? t(C.titulo, { agente: c.nombre_visible }) : C.cargando}
      pie={<><span className="estado-pie" /><Boton onClick={alCerrar}>{es.extra.cerrar}</Boton></>}>
      {error && <EstadoError texto={C.noSePudo} alReintentar={() => setIntento((i) => i + 1)} />}
      {c && (
        <div className="programa-detalle conversacion" data-conversacion={c.id}>
          <p className="apoyo">{[C.canales[c.canal], hora(c.cuando), c.motor && c.motor !== "directo" ? t(C.motor, { motor: c.motor }) : c.motor === "directo" ? C.directo : null].filter(Boolean).join(" · ")}</p>
          <section aria-labelledby="et-cv-pedido">
            <h3 className="titulo-seccion" id="et-cv-pedido">{C.pidio}</h3>
            <p className="burbuja">{c.pedido}</p>
          </section>
          <section aria-labelledby="et-cv-resp">
            <h3 className="titulo-seccion" id="et-cv-resp">{C.respondio}</h3>
            {c.respuesta ? <p className="burbuja respuesta">{c.respuesta}</p> : <p className="apoyo">{c.error ?? C.sinRespuesta[c.estado]}</p>}
            {c.pasos.length > 0 && <ul className="formas">{c.pasos.map((p, i) => <li key={i}><i className="punto ok" aria-hidden="true" /><span>{p}</span></li>)}</ul>}
          </section>
          {c.historia.length > 1 && (
            <section aria-labelledby="et-cv-historia">
              <h3 className="titulo-seccion" id="et-cv-historia">{C.historia}</h3>
              <ul className="formas">{c.historia.map((h, i) => <li key={i}><i className={"punto " + PUNTO[h.estado]} aria-hidden="true" /><span>{C.estados[h.estado]} · {hora(h.cuando)}</span></li>)}</ul>
            </section>
          )}
        </div>
      )}
    </Cajon>
  );
}
