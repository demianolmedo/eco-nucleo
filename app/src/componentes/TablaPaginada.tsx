/**
 * TablaPaginada: el ÚNICO componente de listado de la app (encargo fase 2). Cumple R2 entera:
 * paginación (25 por defecto, 10 en ventana chica; 10/25/50/100; contador; primera, anterior, siguiente, última, ir a),
 * buscador con espera de 260 ms sin tildes ni mayúsculas (lo resuelve el núcleo), filtros en chips con cantidad y "Limpiar filtros",
 * orden por columna con aria-sort, estado en la URL (pagina, por_pagina, buscar, orden y cada filtro, con prefijo `clave`),
 * cargando con esqueleto del mismo alto, vacío con causa y acción, error con reintento, lote, exportar CSV
 * y, en ventana chica, tarjetas, filtros en hoja inferior y paginación compacta.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { ParamsListado, RespuestaListado } from "../api/esquemas";
import { cambiarParams, useUbicacion } from "../rutas";
import { es, miles, t } from "../textos/es";
import { useEspera, useVentanaChica } from "../util/ganchos";
import { aCSV, descargar } from "../util/texto";
import { Boton } from "./Boton";
import { Buscador } from "./Buscador";
import { Cajon } from "./Cajon";
import { EstadoError } from "./EstadoError";
import { EstadoVacio } from "./EstadoVacio";
import { FilasEsqueleto, TarjetasEsqueleto } from "./Esqueleto";
import { Filtros, type DefFiltro } from "./Filtros";
import { Paginacion } from "./Paginacion";

export interface Columna<T> {
  id: string; titulo: string; celda: (f: T) => ReactNode;
  ordena?: boolean; der?: boolean; primero?: "asc" | "desc"; principal?: boolean;
  /** El encabezado queda solo para lectores de pantalla (columnas de acción). */
  tituloOculto?: boolean;
  /** En ventana chica, va arriba a la derecha de la tarjeta y sin etiqueta (por ejemplo, el menú de acciones). */
  arriba?: boolean;
  /** Valor para el CSV (si falta, la columna no se exporta). */
  csv?: (f: T) => string | number;
}

export interface PropsTabla<T> {
  clave?: string;
  titulo: string;
  columnas: Columna<T>[];
  filtros?: DefFiltro[];
  cargar: (p: ParamsListado) =>
    Promise<RespuestaListado<T>>;
  idDe: (f: T) => string;
  ordenInicial: string;
  placeholder?: string;
  lote?: { texto: string; alHacer: (ids: string[]) => void }[];
  exportar?: { archivo: string };
  vacio: { titulo: string; accion?: { texto: string; alHacer: () => void } };
  textoError?: string;
  /** Al cambiar, vuelve a pedir la página actual sin vaciar la tabla (después de una acción o de "{n} nuevas"). */
  vuelta?: number;
  /** Se llama con cada respuesta del núcleo (por ejemplo, para leer `busqueda`). */
  alCargar?(r: RespuestaListado<T>): void;
}

/** Esqueleto de 8 filas de 40 px (DISENO 4.4), con el encabezado real: no salta al llegar los datos. */
const FILAS_ESQUELETO = 8;

export function TablaPaginada<T>(p: PropsTabla<T>) {
  const { params } = useUbicacion();
  const chica = useVentanaChica();
  const k = p.clave ? p.clave + "_" : "";
  const filtros = p.filtros ?? [];

  // ---- estado leído de la URL ----
  const porDefecto = chica ? 10 : 25;
  const leidoN = Number(params.get(k + "por_pagina"));
  const porPagina = ([10, 25, 50, 100] as const).find((n) => n === leidoN) ?? porDefecto;
  const pagina = Math.max(1, Math.min(100000, parseInt(params.get(k + "pagina") ?? "1", 10) || 1));
  const buscarURL = params.get(k + "buscar") ?? "";
  const ordenURL = params.get(k + "orden");
  const orden = ordenURL && /^[a-z_]+:(asc|desc)$/.test(ordenURL) && p.columnas.some((c) => c.ordena !== false && c.id === ordenURL.split(":")[0]) ? ordenURL : p.ordenInicial;
  const valores = useMemo(() => {
    const v: Record<string, string> = {};
    for (const f of filtros) { const x = params.get(k + f.id); if (x && f.opciones.some((o) => o.valor === x)) v[f.id] = x; }
    return v;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.toString()]);

  // ---- buscador con espera de 260 ms ----
  const [texto, setTexto] = useState(buscarURL);
  const esperado = useEspera(texto, 260);
  const ultimoEscrito = useRef(buscarURL);
  useEffect(() => { if (buscarURL !== ultimoEscrito.current) { ultimoEscrito.current = buscarURL; setTexto(buscarURL); } }, [buscarURL]);
  useEffect(() => {
    const q = esperado.trim();
    if (q === buscarURL) return;
    ultimoEscrito.current = q;
    cambiarParams({ [k + "buscar"]: q, [k + "pagina"]: null }); // buscar vuelve a la página 1
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [esperado]);

  // ---- carga ----
  const [res, setRes] = useState<RespuestaListado<T> | null>(null);
  const [estado, setEstado] = useState<"cargando" | "listo" | "error">("cargando");
  const [intento, setIntento] = useState(0);
  const clavePedido = JSON.stringify([pagina, porPagina, buscarURL, orden, valores, intento, p.vuelta ?? 0]);
  useEffect(() => {
    let vigente = true;
    setEstado((e) => (e === "error" ? "cargando" : e));
    p.cargar({ pagina, por_pagina: porPagina, buscar: buscarURL, orden, filtros: valores })
      .then((r) => {
        if (!vigente) return;
        setRes(r); setEstado("listo"); p.alCargar?.(r);
        if (r.pagina !== pagina) cambiarParams({ [k + "pagina"]: r.pagina > 1 ? r.pagina : null }); // pedimos más allá del final
      })
      .catch(() => { if (vigente) setEstado("error"); });
    return () => { vigente = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clavePedido]);

  // ---- selección (lote) ----
  const [seleccion, setSeleccion] = useState<Set<string>>(new Set());
  const [hoja, setHoja] = useState(false);
  const [aviso, setAviso] = useState("");

  const ir = useCallback((n: number) => cambiarParams({ [k + "pagina"]: n > 1 ? n : null }), [k]);
  const tamano = (n: number) => {
    const primera = (pagina - 1) * porPagina; // la primera fila visible sigue a la vista
    cambiarParams({ [k + "por_pagina"]: n === porDefecto ? null : n, [k + "pagina"]: Math.floor(primera / n) + 1 > 1 ? Math.floor(primera / n) + 1 : null });
  };
  const filtrar = (id: string, v: string | null) => cambiarParams({ [k + id]: v, [k + "pagina"]: null });
  const limpiarTodo = () => {
    const c: Record<string, null> = { [k + "buscar"]: null, [k + "pagina"]: null };
    for (const f of filtros) c[k + f.id] = null;
    setTexto(""); ultimoEscrito.current = ""; cambiarParams(c);
  };
  const ordenar = (c: Columna<T>) => {
    const [campo, dir] = orden.split(":");
    const nuevo = campo === c.id ? `${c.id}:${dir === "asc" ? "desc" : "asc"}` : `${c.id}:${c.primero ?? "asc"}`;
    cambiarParams({ [k + "orden"]: nuevo === p.ordenInicial ? null : nuevo, [k + "pagina"]: null });
  };
  async function exportar() {
    if (!res || !p.exportar) return;
    const cols = p.columnas.filter((c) => c.csv);
    const filas: T[] = [];
    const paginas = Math.ceil(res.total / 100);
    for (let i = 1; i <= paginas; i++) {
      const r = await p.cargar({ pagina: i, por_pagina: 100, buscar: buscarURL, orden, filtros: valores });
      filas.push(...r.items);
    }
    descargar(p.exportar.archivo, aCSV(cols.map((c) => c.titulo), filas.map((f) => cols.map((c) => c.csv!(f)))));
    setAviso(t(es.listados.exportados, { n: miles(filas.length) }));
  }

  const hayFiltro = Object.keys(valores).length > 0 || !!buscarURL;
  const items = res?.items ?? [];
  const ids = items.map(p.idDe);
  const todosPagina = ids.length > 0 && ids.every((i) => seleccion.has(i));
  const nCol = p.columnas.length + (p.lote ? 1 : 0);
  const ariaSort = (c: Columna<T>) => {
    if (c.ordena === false) return undefined;
    const [campo, dir] = orden.split(":");
    return campo === c.id ? (dir === "asc" ? "ascending" : "descending") : "none";
  };
  const opcionesOrden = p.columnas.filter((c) => c.ordena !== false).flatMap((c) => [
    { v: c.id + ":asc", texto: t(es.extra.ordenAsc, { col: c.titulo }) },
    { v: c.id + ":desc", texto: t(es.extra.ordenDesc, { col: c.titulo }) },
  ]);

  // ---- cuerpo ----
  let cuerpo: ReactNode;
  if (estado === "error") {
    cuerpo = <EstadoError texto={p.textoError ?? es.errores.carga} alReintentar={() => setIntento((i) => i + 1)} />;
  } else if (estado === "cargando" && !res && chica) {
    cuerpo = <TarjetasEsqueleto filas={FILAS_ESQUELETO} />;
  } else if (res && res.total === 0) {
    cuerpo = hayFiltro
      ? <EstadoVacio titulo={es.listados.vacioFiltro} accion={{ texto: es.listados.limpiarFiltros, alHacer: limpiarTodo, principal: false }} />
      : <EstadoVacio titulo={p.vacio.titulo} accion={p.vacio.accion} />;
  } else if (chica) {
    const prin = p.columnas.find((c) => c.principal) ?? p.columnas[0];
    cuerpo = (
      <ul className="tabla-tarjetas" aria-label={p.titulo}>
        {items.map((f) => {
          const id = p.idDe(f);
          return (
            <li key={id} data-id={id} className={seleccion.has(id) ? "sel" : undefined}>
              <div className="tarjeta-arriba">
                {p.lote && <input type="checkbox" checked={seleccion.has(id)} aria-label={t(es.extra.seleccionar, { id })}
                  onChange={(e) => setSeleccion((s) => { const n = new Set(s); if (e.target.checked) n.add(id); else n.delete(id); return n; })} />}
                <span className="prim">{prin.celda(f)}</span>
                {p.columnas.filter((c) => c.arriba).map((c) => <span key={c.id}>{c.celda(f)}</span>)}
              </div>
              {p.columnas.filter((c) => c !== prin && !c.arriba).map((c) => <div key={c.id} className="dato"><span>{c.titulo}</span><span>{c.celda(f)}</span></div>)}
            </li>
          );
        })}
      </ul>
    );
  } else {
    const esqueleto = estado === "cargando" && !res;
    cuerpo = (
      <div className="marco-tabla">
        <table className="tabla" aria-busy={estado === "cargando" || undefined}>
          <caption className="solo-lector">{p.titulo}</caption>
          <thead>
            <tr>
              {p.lote && (
                <th className="col-check" scope="col">
                  <input type="checkbox" checked={todosPagina} aria-label={es.extra.seleccionarPagina}
                    onChange={(e) => setSeleccion((s) => { const n = new Set(s); ids.forEach((i) => (e.target.checked ? n.add(i) : n.delete(i))); return n; })} />
                </th>
              )}
              {p.columnas.map((c) => (
                <th key={c.id} scope="col" className={c.der ? "der" : undefined} aria-sort={ariaSort(c)} data-col={c.id}>
                  {c.ordena === false ? (c.tituloOculto ? <span className="solo-lector">{c.titulo}</span> : c.titulo) : (
                    <button type="button" className="orden" onClick={() => ordenar(c)}>
                      {c.titulo}<svg className="flecha" viewBox="0 0 10 10" aria-hidden="true"><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" strokeWidth="1.5" /></svg>
                    </button>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {esqueleto && <FilasEsqueleto filas={FILAS_ESQUELETO} columnas={nCol} />}
            {items.map((f) => {
              const id = p.idDe(f);
              return (
                <tr key={id} data-id={id} className={seleccion.has(id) ? "sel" : undefined}>
                  {p.lote && (
                    <td className="col-check">
                      <input type="checkbox" checked={seleccion.has(id)} aria-label={t(es.extra.seleccionar, { id })}
                        onChange={(e) => setSeleccion((s) => { const n = new Set(s); if (e.target.checked) n.add(id); else n.delete(id); return n; })} />
                    </td>
                  )}
                  {p.columnas.map((c) => <td key={c.id} className={[c.der && "der num", c.principal && "prim"].filter(Boolean).join(" ") || undefined}>{c.celda(f)}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    );
  }

  const filtrosUI = <Filtros filtros={filtros} valores={valores} conteos={res?.conteos} alCambiar={filtrar} />;
  return (
    <section className="listado" aria-label={p.titulo} data-total={res?.total ?? ""}>
      <div className="barra-listado">
        <Buscador valor={texto} alCambiar={setTexto} placeholder={p.placeholder} />
        {chica && (filtros.length > 0 || opcionesOrden.length > 0) && <Boton icono="filtro" onClick={() => setHoja(true)}>{es.extra.filtros}</Boton>}
        <span className="separa" />
        {hayFiltro && !chica && <Boton variante="fantasma" className="limpiar-filtros" onClick={limpiarTodo}>{es.listados.limpiarFiltros}</Boton>}
        {p.exportar && <Boton icono="exportar" onClick={exportar} disabled={!res?.total}>{es.listados.exportar}</Boton>}
      </div>
      {!chica && filtros.length > 0 && filtrosUI}
      {p.lote && seleccion.size > 0 && (
        <div className="lote">
          <span className="num">{t(es.aprobaciones.lote.seleccionados, { n: miles(seleccion.size) })}</span>
          {p.lote.map((l) => <Boton key={l.texto} chico onClick={() => { l.alHacer([...seleccion]); setSeleccion(new Set()); setIntento((i) => i + 1); }}>{l.texto}</Boton>)}
          <Boton chico variante="fantasma" onClick={() => setSeleccion(new Set())}>{es.extra.quitarSeleccion}</Boton>
        </div>
      )}
      {cuerpo}
      {res && res.total > 0 && estado !== "error" && (
        <Paginacion pagina={res.pagina} porPagina={porPagina} total={res.total} compacta={chica} alIr={ir} alCambiarTamano={tamano} />
      )}
      <p className="solo-lector" role="status">{aviso}</p>
      {chica && (
        <Cajon forma="hoja" abierto={hoja} alCerrar={() => setHoja(false)} titulo={es.extra.filtros}
          pie={<><Boton variante="fantasma" onClick={() => { limpiarTodo(); setHoja(false); }}>{es.listados.limpiarFiltros}</Boton><Boton variante="principal" onClick={() => setHoja(false)}>{es.extra.listo}</Boton></>}>
          {filtrosUI}
          {opcionesOrden.length > 0 && (
            <label className="chip desplegable">
              <span className="solo-lector">{es.extra.orden}</span>
              <select value={orden} onChange={(e) => cambiarParams({ [k + "orden"]: e.target.value === p.ordenInicial ? null : e.target.value, [k + "pagina"]: null })}>
                {opcionesOrden.map((o) => <option key={o.v} value={o.v}>{o.texto}</option>)}
              </select>
            </label>
          )}
        </Cajon>
      )}
    </section>
  );
}
