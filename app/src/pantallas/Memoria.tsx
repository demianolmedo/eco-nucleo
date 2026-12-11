/**
 * Memoria (DISENO 4.6): el cerebro de la empresa a la vista. Tres pestañas (De la empresa, Por agente, Personas y empresas).
 * Búsqueda por palabras y, si se activa, por significado (S11: embeddinggemma, 621 MB, local). Si el buscador por significado
 * no responde, la búsqueda sigue por palabras y lo dice. Las conversaciones salen marcadas y después de las notas.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import { AGENTES, nombreVisible } from "../api/doble";
import type { Ajustes, Entidad, Nota as TNota, ParamsListado, RespuestaListado, Significado } from "../api/esquemas";
import { Aviso } from "../componentes/Aviso";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Dialogo } from "../componentes/Dialogo";
import { useFranja } from "../componentes/Franja";
import { Pestanas } from "../componentes/Pestanas";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { cambiarParams, useUbicacion } from "../rutas";
import { es, t } from "../textos/es";
import { Nota } from "./Nota";

const fecha = new Intl.DateTimeFormat("es", { day: "2-digit", month: "short" });
const CARPETAS = (["por-ordenar", "proyectos", "areas", "recursos", "archivo", "diario"] as const).map((c) => ({ valor: c, texto: es.memoria.carpetas[({ "por-ordenar": "porOrdenar", proyectos: "proyectos", areas: "areas", recursos: "recursos", archivo: "archivo", diario: "diario" } as const)[c]] }));
const TEMAS = ["ventas", "clientes", "precios", "proveedores", "cobranza", "equipo", "procesos"].map((x) => ({ valor: x, texto: x }));

export function Memoria({ cliente }: { cliente: Cliente }) {
  const { params } = useUbicacion();
  const franja = useFranja();
  const vista = (["empresa", "agente", "personas"] as const).find((v) => v === params.get("vista")) ?? "empresa";
  const agenteVista = params.get("de") ?? AGENTES[0].nombre;
  const [vuelta, setVuelta] = useState(0);
  const [sig, setSig] = useState<Significado | null>(null);
  const [aj, setAj] = useState<Ajustes | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const [busqueda, setBusqueda] = useState<RespuestaListado<TNota>["busqueda"]>();
  const [agregar, setAgregar] = useState(false);
  const notaAbierta = params.get("nota");
  useEffect(() => { cliente.significado().then(setSig).catch(() => setSig(null)); cliente.ajustes().then(setAj).catch(() => setAj(null)); }, [cliente]);

  const cargarNotas = useCallback((p: ParamsListado) => cliente.listar("notas", { ...p, filtros: { ...p.filtros, vista, ...(vista === "agente" ? { agente: agenteVista } : {}), ...(sig?.activo ? { modo: "significado" } : {}) } }), [cliente, vista, agenteVista, sig?.activo]);
  const cargarEntidades = useCallback((p: ParamsListado) => cliente.listar("entidades", p), [cliente]);
  const columnas: Columna<TNota>[] = useMemo(() => [
    { id: "titulo", titulo: es.extra.nota, principal: true, celda: (n) => <><button type="button" className="enlace titulo-fila" onClick={() => cambiarParams({ nota: n.id })}>{n.titulo}</button>{n.origen === "conversacion" && <span className="marca-tipo" data-conversacion>{es.memoria.busqueda.conversacion}</span>}</>, csv: (n) => n.titulo },
    { id: "carpeta", titulo: es.memoria.columnas.carpeta, celda: (n) => CARPETAS.find((c) => c.valor === n.carpeta)?.texto ?? n.carpeta, csv: (n) => n.carpeta },
    { id: "tema", titulo: es.memoria.columnas.tema, celda: (n) => n.tema, csv: (n) => n.tema },
    { id: "quien", titulo: es.memoria.columnas.quien, ordena: false, celda: (n) => nombreVisible(n.quien), csv: (n) => nombreVisible(n.quien) },
    { id: "fecha", titulo: es.extra.fecha, der: true, primero: "desc", celda: (n) => fecha.format(new Date(n.fecha)), csv: (n) => n.fecha },
  ], []);
  const colEntidades: Columna<Entidad>[] = useMemo(() => [
    { id: "nombre", titulo: es.extra.nombres, principal: true, celda: (e) => e.nombre, csv: (e) => e.nombre },
    { id: "tipo", titulo: es.equipo.rol.tipo, ordena: false, celda: (e) => es.extra.tipoEntidad[e.tipo], csv: (e) => e.tipo },
    { id: "notas", titulo: es.extra.notasDe, der: true, primero: "desc", celda: (e) => e.notas, csv: (e) => e.notas },
  ], []);
  const filtros = [
    { id: "carpeta", tipo: "select" as const, titulo: es.memoria.columnas.carpeta, opciones: CARPETAS },
    { id: "tema", tipo: "select" as const, titulo: es.memoria.columnas.tema, opciones: TEMAS },
    { id: "quien", tipo: "select" as const, titulo: es.memoria.columnas.quien, opciones: AGENTES.map((a) => ({ valor: a.nombre, texto: a.visible })) },
    { id: "fecha", tipo: "select" as const, titulo: es.extra.fecha, opciones: [{ valor: "hoy", texto: es.extra.fechas.hoy }, { valor: "7", texto: es.extra.fechas.siete }, { valor: "30", texto: es.extra.fechas.treinta }] },
  ];
  const lineaBusqueda = (
    <div className="linea-busqueda" role="status">
      {sig?.activo
        ? (busqueda?.modo_usado === "palabras" && busqueda.motivo ? <Aviso tipo="atencion">{es.memoria.busqueda.soloPalabras}</Aviso> : <span className="apoyo">{es.extra.significadoActivo}</span>)
        : <span className="apoyo">{es.memoria.busqueda.palabras} · {es.memoria.busqueda.significado}: <button type="button" className="enlace" onClick={() => setConfirmar(true)}>{es.memoria.busqueda.activar}</button></span>}
    </div>
  );
  const tablaNotas = (clave: string) => (
    <TablaPaginada<TNota> key={clave + vista + agenteVista} clave={clave} titulo={es.marco.secciones.memoria} columnas={columnas} cargar={cargarNotas} idDe={(n) => n.id}
      ordenInicial="fecha:desc" filtros={filtros} vuelta={vuelta} alCargar={(r) => setBusqueda(r.busqueda)}
      exportar={{ archivo: "memoria.csv" }} vacio={{ titulo: es.memoria.vacio.titulo, accion: { texto: es.memoria.vacio.accion, alHacer: () => setAgregar(true) } }} />
  );
  return (
    <div className="cascaron">
      <div className="barra-pantalla">
        <span className="separa" />
        {aj?.obsidian && <Boton>{es.memoria.obsidian}</Boton>}
        <Boton variante="principal" icono="mas" onClick={() => setAgregar(true)}>{es.memoria.agregar}</Boton>
      </div>
      <Pestanas nombre={es.marco.secciones.memoria} activa={vista} alCambiar={(v) => cambiarParams({ vista: v === "empresa" ? null : v })}
        pestanas={[
          { id: "empresa", texto: es.memoria.pestanas.empresa, contenido: <div className="grupo-campos">{lineaBusqueda}{vista === "empresa" && tablaNotas("e")}</div> },
          { id: "agente", texto: es.memoria.pestanas.agente, contenido: (
            <div className="grupo-campos">
              <div className="campo campo-corto"><label htmlFor="m-de">{es.memoria.columnas.quien}</label>
                <select id="m-de" className="entrada" value={agenteVista} onChange={(e) => cambiarParams({ de: e.target.value })}>{AGENTES.map((a) => <option key={a.nombre} value={a.nombre}>{a.visible}</option>)}</select></div>
              {lineaBusqueda}{vista === "agente" && tablaNotas("a")}
            </div>
          ) },
          { id: "personas", texto: es.memoria.pestanas.personas, contenido: vista === "personas" ? (
            <TablaPaginada<Entidad> clave="p" titulo={es.memoria.pestanas.personas} columnas={colEntidades} cargar={cargarEntidades} idDe={(e) => e.id} ordenInicial="nombre:asc"
              filtros={[{ id: "tipo", tipo: "chips", titulo: es.equipo.rol.tipo, contar: true, opciones: [{ valor: "persona", texto: es.extra.tipoEntidad.persona }, { valor: "empresa", texto: es.extra.tipoEntidad.empresa }] }]}
              exportar={{ archivo: "personas-y-empresas.csv" }} vacio={{ titulo: es.memoria.vacio.titulo }} />
          ) : null },
        ]} />
      <Nota id={notaAbierta} alCerrar={() => cambiarParams({ nota: null })} alCambio={() => setVuelta((v) => v + 1)} cliente={cliente} />
      <Agregar abierto={agregar} alCerrar={() => setAgregar(false)} alHecho={() => { setVuelta((v) => v + 1); franja({ texto: es.memoria.agregarNota.ordena }); }} cliente={cliente} />
      <Dialogo abierto={confirmar} texto={t(es.memoria.busqueda.instala, { tamano: `${sig?.tamano_mb ?? 621} MB` })} si={es.extra.confirmarSignificado} no={es.equipo.pausar.no}
        alCancelar={() => setConfirmar(false)}
        alAceptar={async () => { setConfirmar(false); try { setSig(await cliente.activarSignificado(true)); setVuelta((v) => v + 1); } catch { franja({ texto: es.errores.guardar }); } }} />
    </div>
  );
}

/** "Agregar": soltar un archivo o pegar un texto (DISENO 7.6). Va a "Por ordenar" y un agente lo ordena. */
function Agregar({ abierto, alCerrar, alHecho, cliente }: { abierto: boolean; alCerrar(): void; alHecho(): void; cliente: Cliente }) {
  const [texto, setTexto] = useState("");
  const [archivo, setArchivo] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function enviar() {
    try {
      if (archivo) {
        if (archivo.size > 5 * 1024 * 1024) { setError(es.extra.archivoPesado); return; }
        const b = new Uint8Array(await archivo.arrayBuffer());
        let bin = ""; for (let i = 0; i < b.length; i += 0x8000) bin += String.fromCharCode(...b.subarray(i, i + 0x8000));
        await cliente.agregarNota({ nombre_archivo: archivo.name, contenido_base64: btoa(bin) });
      } else await cliente.agregarNota({ texto });
      setTexto(""); setArchivo(null); setError(null); alHecho(); alCerrar();
    } catch { setError(es.errores.guardar); }
  }
  return (
    <Cajon abierto={abierto} alCerrar={alCerrar} titulo={es.memoria.agregar}
      pie={<><span className="estado-pie">{es.memoria.agregarNota.ordena}</span><Boton onClick={alCerrar}>{es.equipo.pausar.no}</Boton><Boton variante="principal" disabled={!texto.trim() && !archivo} onClick={enviar}>{es.memoria.agregar}</Boton></>}>
      <div className="grupo-campos">
        <p className="apoyo">{es.memoria.agregarNota.soltar}</p>
        <label className="zona-soltar" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) setArchivo(f); }}>
          <span>{archivo ? archivo.name : es.extra.agregarArchivo}</span>
          <input type="file" className="solo-lector" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
        </label>
        <div className="campo"><label htmlFor="ag-texto">{es.extra.agregarTexto}</label><textarea id="ag-texto" className="entrada" rows={6} maxLength={200000} value={texto} onChange={(e) => setTexto(e.target.value)} /></div>
        {error && <span className="apoyo error-campo" role="alert">{error}</span>}
      </div>
    </Cajon>
  );
}
