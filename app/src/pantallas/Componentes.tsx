/** Página de muestra de todos los componentes, con datos de mentira. `TablaPaginada` lleva 1.000 filas del núcleo doble. */
import { useMemo, useState } from "react";
import type { Aprobacion, ParamsListado, RespuestaListado } from "../api/esquemas";
import type { Cliente } from "../api/cliente";
import { nombreVisible, AGENTES } from "../api/doble";
import { Aviso } from "../componentes/Aviso";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Campo } from "../componentes/Campo";
import { Chip } from "../componentes/Chip";
import { EstadoError } from "../componentes/EstadoError";
import { EstadoVacio } from "../componentes/EstadoVacio";
import { Barra } from "../componentes/Esqueleto";
import { Interruptor } from "../componentes/Interruptor";
import { Pestanas } from "../componentes/Pestanas";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { Tarjeta } from "../componentes/Tarjeta";
import { es } from "../textos/es";

const fechaCorta = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
const ESTADO = es.extra.estadoAprobacion;

export function Componentes({ cliente }: { cliente: Cliente }) {
  const m = es.extra.muestras;
  const [nombre, setNombre] = useState("");
  const [tocado, setTocado] = useState(false);
  const [activo, setActivo] = useState(true);
  const [chip, setChip] = useState("pendientes");
  const [pest, setPest] = useState("identidad");
  const [cajon, setCajon] = useState(false);

  const columnas: Columna<Aprobacion>[] = useMemo(() => [
    { id: "n", titulo: es.aprobaciones.columnas.pedido, celda: (r) => <span className="titulo-fila mono">{r.id}</span>, primero: "desc", principal: true, csv: (r) => r.id },
    { id: "agente", titulo: es.aprobaciones.columnas.agente, celda: (r) => nombreVisible(r.agente), csv: (r) => nombreVisible(r.agente) },
    { id: "quiere", titulo: es.aprobaciones.columnas.quiere, ordena: false, celda: (r) => <><span className="titulo-fila">{r.quiere}</span><span className="sub">{r.porque}</span></>, csv: (r) => r.quiere },
    { id: "estado", titulo: es.tareas.columnas.estado, ordena: false, celda: (r) => <span className="estado"><i className={"punto " + (r.estado === "pendiente" ? "aviso" : r.estado === "aprobada" ? "ok" : "apagado")} aria-hidden="true" />{ESTADO[r.estado]}</span>, csv: (r) => ESTADO[r.estado] },
    { id: "cuando", titulo: es.aprobaciones.columnas.cuando, der: true, primero: "desc", celda: (r) => fechaCorta.format(new Date(r.cuando)), csv: (r) => r.cuando },
  ], []);
  const filtros = useMemo(() => [
    { id: "estado", tipo: "chips" as const, titulo: es.tareas.columnas.estado, contar: true, opciones: [
      { valor: "pendiente", texto: es.aprobaciones.filtros.pendientes }, { valor: "aprobada", texto: es.aprobaciones.filtros.aprobadas }, { valor: "rechazada", texto: es.aprobaciones.filtros.rechazadas }] },
    { id: "tipo", tipo: "chips" as const, titulo: es.aprobaciones.filtros.propuestas, opciones: [
      { valor: "permiso", texto: es.aprobaciones.filtros.permisos }, { valor: "propuesta", texto: es.aprobaciones.filtros.propuestas }] },
    { id: "agente", tipo: "select" as const, titulo: es.aprobaciones.filtros.agente, opciones: AGENTES.map((a) => ({ valor: a.nombre, texto: a.visible })) },
    { id: "fecha", tipo: "select" as const, titulo: es.aprobaciones.filtros.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
  ], []);
  const cargar = (p: ParamsListado) => cliente.listar("aprobaciones", p);
  const nunca = () =>
    new Promise<RespuestaListado<Aprobacion>>(() => {});
  const falla = () => Promise.reject(new Error("muestra"));
  const nada = (p: ParamsListado) => Promise.resolve({ items: [], total: 0, pagina: 1, por_pagina: p.por_pagina } as RespuestaListado<Aprobacion>);

  return (
    <div className="muestras">
      <section className="muestra" aria-labelledby="m-tabla">
        <h2 id="m-tabla">{m.tabla}</h2>
        <TablaPaginada<Aprobacion>
          titulo={es.extra.ejemplo.tabla} columnas={columnas} filtros={filtros} cargar={cargar} idDe={(r) => r.id}
          ordenInicial="cuando:desc" placeholder={es.listados.buscar}
          lote={[{ texto: es.aprobaciones.lote.rechazar, alHacer: () => {} }]}
          exportar={{ archivo: "aprobaciones.csv" }} vacio={{ titulo: es.aprobaciones.vacio }} textoError={es.aprobaciones.error} />
      </section>

      <section className="muestra" aria-labelledby="m-botones">
        <h2 id="m-botones">{m.botones}</h2>
        <div className="muestra-fila">
          <Boton variante="principal">{es.equipo.crear.crear}</Boton>
          <Boton>{es.listados.exportar}</Boton>
          <Boton icono="mas">{es.tareas.nueva.boton}</Boton>
          <Boton variante="fantasma">{es.listados.limpiarFiltros}</Boton>
          <Boton variante="peligro">{es.equipo.menu.quitar}</Boton>
          <Boton ocupado>{es.asistente.pasos[7].accion}</Boton>
          <Boton chico>{es.aprobaciones.botones.unaVez}</Boton>
        </div>
      </section>

      <section className="muestra" aria-labelledby="m-campos">
        <h2 id="m-campos">{m.campos}</h2>
        <div className="muestra-grilla">
          <Campo etiqueta={es.extra.ejemplo.campo} apoyo={es.extra.ejemplo.campoApoyo} maxLength={40} value={nombre}
            onChange={(e) => setNombre(e.target.value)} onBlur={() => setTocado(true)}
            error={tocado && !nombre.trim() ? es.extra.ejemplo.campoError : null} />
          <div className="campo">
            <span className="etiqueta" id="m-int">{m.interruptor}</span>
            <div className="muestra-fila"><Interruptor activo={activo} alCambiar={setActivo} nombre={es.cuentas.cambioAuto.titulo} />
              <span>{activo ? es.cuentas.cambioAuto.activado : es.cuentas.cambioAuto.apagado}</span></div>
          </div>
        </div>
      </section>

      <section className="muestra" aria-labelledby="m-chips">
        <h2 id="m-chips">{m.chips}</h2>
        <div className="filtros">
          {(["pendientes", "aprobadas", "rechazadas"] as const).map((c, i) => (
            <Chip key={c} texto={es.aprobaciones.filtros[c]} activo={chip === c} cantidad={[15, 788, 197][i]} alTocar={() => setChip(c)} />
          ))}
        </div>
      </section>

      <section className="muestra" aria-labelledby="m-pest">
        <h2 id="m-pest">{m.pestanas}</h2>
        <Pestanas nombre={m.pestanas} activa={pest} alCambiar={setPest}
          pestanas={(Object.keys(es.equipo.pestanas) as (keyof typeof es.equipo.pestanas)[]).map((id) => ({
            id, texto: es.equipo.pestanas[id], contenido: <p className="apoyo panel-muestra">{es.equipo.pestanas[id]}</p>,
          }))} />
      </section>

      <section className="muestra" aria-labelledby="m-cajon">
        <h2 id="m-cajon">{m.cajon}</h2>
        <div className="muestra-fila"><Boton onClick={() => setCajon(true)}>{m.abrir}</Boton></div>
        <Cajon abierto={cajon} alCerrar={() => setCajon(false)} titulo={es.extra.ejemplo.cajonTitulo}
          pie={<><span className="estado-pie">{es.equipo.pie.sinCambios}</span><Boton onClick={() => setCajon(false)}>{es.equipo.pie.descartar}</Boton><Boton variante="principal" onClick={() => setCajon(false)}>{es.equipo.pie.guardar}</Boton></>}>
          <Campo etiqueta={es.equipo.identidad.nombre} defaultValue={es.extra.ejemplo.cajonTitulo} maxLength={40} data-foco-inicial />
        </Cajon>
      </section>

      <section className="muestra" aria-labelledby="m-tarjetas">
        <h2 id="m-tarjetas">{m.tarjetas}</h2>
        <div className="muestra-grilla">
          <Tarjeta titulo={es.extra.ejemplo.tarjetaTitulo}><p>{es.extra.ejemplo.tarjetaTexto}</p></Tarjeta>
          <Tarjeta titulo={es.cuentas.tipos.planClaude}><p>{es.cuentas.sinMedidor.texto}</p></Tarjeta>
        </div>
      </section>

      <section className="muestra" aria-labelledby="m-avisos">
        <h2 id="m-avisos">{m.avisos}</h2>
        <Aviso>{es.equipo.seDespierta}</Aviso>
        <Aviso tipo="ok">{es.equipo.confirmar.aplicados}</Aviso>
        <Aviso tipo="atencion" accion={<Boton chico>{es.aprobaciones.propuestas.revisar}</Boton>}>{es.errores.avisoCuenta}</Aviso>
        <EstadoError texto={es.errores.nucleo} alReintentar={() => {}} />
      </section>

      <section className="muestra" aria-labelledby="m-estados">
        <h2 id="m-estados">{m.estados}</h2>
        <div className="muestra-estados">
          <div className="tarjeta"><h3>{m.cargando}</h3><Barra i={0} /><Barra i={1} /><Barra i={2} /></div>
          <div className="tarjeta"><h3>{m.vacio}</h3><EstadoVacio titulo={es.tareas.vacio.titulo} /></div>
        </div>
        <TablaPaginada<Aprobacion> clave="c" titulo={m.cargando} columnas={columnas} cargar={nunca} idDe={(r) => r.id} ordenInicial="cuando:desc" vacio={{ titulo: es.aprobaciones.vacio }} />
        <TablaPaginada<Aprobacion> clave="v" titulo={m.vacio} columnas={columnas} cargar={nada} idDe={(r) => r.id} ordenInicial="cuando:desc" vacio={{ titulo: es.aprobaciones.vacio }} />
        <TablaPaginada<Aprobacion> clave="e" titulo={m.error} columnas={columnas} cargar={falla} idDe={(r) => r.id} ordenInicial="cuando:desc" vacio={{ titulo: es.aprobaciones.vacio }} textoError={es.aprobaciones.error} />
      </section>
    </div>
  );
}
