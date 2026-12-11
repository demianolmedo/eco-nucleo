/**
 * Equipo (DISENO 4.2): la pantalla principal. Mapa o Lista, contador de despiertos, "Agente" (ficha en borrador),
 * menú de cada agente (Editar, Pausar o Reanudar, Duplicar, Quitar) con "Deshacer", ficha como cajón y estados en vivo.
 * El estado de la vista vive en la URL: `vista=lista`, `agente=<n>`, `pestana=<p>`, `borrador=nuevo`.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Cliente } from "../api/cliente";
import { Ficha as EsquemaFicha, type AccionAgente, type Equipo as TEquipo, type Ficha as TFicha } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Dialogo } from "../componentes/Dialogo";
import { EstadoError } from "../componentes/EstadoError";
import { EstadoVacio } from "../componentes/EstadoVacio";
import { useFranja } from "../componentes/Franja";
import { Menu, type ItemMenu } from "../componentes/Menu";
import { ListaEquipo } from "../mapa/ListaEquipo";
import { Mapa, paraElMapa, type ApiMapa } from "../mapa/Mapa";
import type { Pestana } from "../mapa/puesto";
import { cambiarParams, irA, useUbicacion, armarHash, COORDINADOR } from "../rutas";
import { es, t } from "../textos/es";
import { useMedia, useVentanaChica } from "../util/ganchos";
import { fichaVacia, leerBorradorLocal } from "./ficha/borrador";
import { Ficha, PESTANAS, PESTANAS_FICHA, type PestanaFicha } from "./ficha/Ficha";
import { necesitaAlDueno, textoResumen } from "./resumenEquipo";

function temaActual(): "claro" | "oscuro" {
  const m = document.documentElement.getAttribute("data-modo");
  if (m === "claro" || m === "oscuro") return m;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro";
}

export function Equipo({ cliente }: { cliente: Cliente }) {
  const { params } = useUbicacion();
  const chica = useVentanaChica();
  useMedia("(prefers-color-scheme: dark)");
  const franja = useFranja();
  const mapa = useRef<ApiMapa>(null);
  const [equipo, setEquipo] = useState<TEquipo | null>(null);
  const [error, setError] = useState(false);
  const [vuelta, setVuelta] = useState(0);
  const [vueltaFicha, setVueltaFicha] = useState(0);
  const [ficha, setFicha] = useState<TFicha | null>(null);
  // NexOS, pedido 8: el borrador que dejó un agente para otro que ya existe, cargado sobre su ficha (cambios sin guardar)
  const [sugerido, setSugerido] = useState<{ agente: string; ficha: TFicha } | null>(null);
  const [menu, setMenu] = useState<{ id: string; ancla: HTMLElement } | null>(null);
  const [confirmar, setConfirmar] = useState<{ id: string; accion: AccionAgente } | null>(null);
  const [tema, setTema] = useState(temaActual);
  const [isla, setIsla] = useState(false);   // C2: con isla, la ficha muestra la pestaña Capacidades
  useEffect(() => { cliente.estado().then((e) => setIsla(!!e.isla)).catch(() => {}); }, [cliente]);
  const pendientes = useRef<{ de: string; para: string }[]>([]);

  const vista = chica || params.get("vista") === "lista" ? "lista" : "mapa";
  const agenteAbierto = params.get("agente");
  const borrador = params.get("borrador");
  const pestanaURL = params.get("pestana") as PestanaFicha | null;
  const pestanaFicha: PestanaFicha = pestanaURL && PESTANAS_FICHA.includes(pestanaURL) ? pestanaURL : "identidad";
  const pestana: Pestana = PESTANAS.includes(pestanaFicha as Pestana) ? pestanaFicha as Pestana : "identidad";   // el mapa no conoce "equipo"

  const recargar = useCallback(() => {
    setError(false);
    cliente.equipo().then((e) => { setEquipo(e); setVuelta((v) => v + 1); }).catch(() => setError(true));
  }, [cliente]);
  useEffect(recargar, [recargar]);

  // el modo claro u oscuro redibuja la figura con sus tonos
  useEffect(() => {
    const o = new MutationObserver(() => setTema(temaActual()));
    o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-modo"] });
    return () => o.disconnect();
  }, []);

  // ---- eventos en vivo (SSE): estado de cada agente, mensajes a2a, uso del cerebro ----
  useEffect(() => cliente.eventos((e) => {
    if (e.tipo === "agente.estado") setEquipo((q) => q && { ...q, agentes: q.agentes.map((a) => (a.nombre === e.agente ? { ...a, estado: e.estado } : a)) });
    else if (e.tipo === "a2a.mensaje") {
      setEquipo((q) => q && { ...q, agentes: q.agentes.map((a) => {
        if (a.nombre !== e.de) return a;
        const ya = a.enlaces.find((x) => x.a === e.para);
        return { ...a, enlaces: ya ? a.enlaces.map((x) => (x.a === e.para ? { ...x, mensajes_hoy: x.mensajes_hoy + 1, ultimo: e.asunto } : x)) : [...a.enlaces, { a: e.para, mensajes_hoy: 1, ultimo: e.asunto }] };
      }) });
      pendientes.current.push({ de: e.de, para: e.para });
    } else if ((e.tipo === "cerebro.busqueda" || e.tipo === "cerebro.nota") && e.agente) mapa.current?.cerebro(e.agente, e.tipo === "cerebro.busqueda" ? "busqueda" : "nota");
    // solo cuando el plan ya cambió algo: "propuesto" o "aprobado" no tocan el equipo (y recargar cerraría la hoja del plan)
    else if (e.tipo === "plan.avance" && (!e.fase || e.fase === "aplicado" || e.fase === "deshecho")) recargar();
    // pedido 8: un agente creado o cambiado desde la isla, la voz o el MCP aparece en el mapa sin recargar
    else if (e.tipo === "agente.creado" || e.tipo === "agente.cambiado") recargar();
  }), [cliente, recargar]);
  // después de dibujar, el paquete naranja viaja por la línea del mensaje (si la línea es nueva, ya quedó dibujada)
  useEffect(() => {
    const id = requestAnimationFrame(() => { const xs = pendientes.current.splice(0); xs.forEach((m) => mapa.current?.mensaje(m.de, m.para)); });
    return () => cancelAnimationFrame(id);
  });

  // ---- ficha: cargar la del agente abierto o el borrador ----
  useEffect(() => {
    if (agenteAbierto) { setFicha(null); cliente.ficha(agenteAbierto).then(setFicha).catch(() => setFicha(null)); }
    else if (borrador?.startsWith("de-")) {
      // pedido 8 (#/equipo/<agente>/borrador): el borrador de un agente. Si es para uno que existe, se abre su ficha con los
      // cambios cargados; si es para uno nuevo, el borrador de "Nuevo agente" ya completo. Guardar arma el plan de siempre.
      const n = borrador.slice(3);
      setFicha(null);
      cliente.borradorDe(n).then(async (b) => {
        if (!b) { cambiarParams({ borrador: null }); return; }
        if (b.tipo === "ficha") {
          const f = await cliente.ficha(n);
          setSugerido({ agente: n, ficha: conCambios(f, b.cambios) });
          cambiarParams({ agente: n, borrador: null });
        } else setFicha(conCambios({ ...fichaVacia(), nombre: n }, b.cambios));
      }).catch(() => setFicha(null));
    }
    else if (borrador) setFicha(leerBorradorLocal(borrador) ?? fichaVacia());
    else setFicha(null);
  }, [agenteAbierto, borrador, cliente, vueltaFicha]);

  const agentes = equipo?.agentes ?? [];
  // #/nexo/<pestaña>: el coordinador, con su nombre real (la dirección queda como la de cualquier ficha)
  useEffect(() => {
    if (agenteAbierto !== COORDINADOR || !equipo) return;
    const c = equipo.agentes.find((a) => a.rol === "coordinador") ?? equipo.agentes[0];
    if (c) window.history.replaceState(null, "", armarHash("equipo", (() => { const q = new URLSearchParams(params); q.set("agente", c.nombre); return q; })()));
    if (c) window.dispatchEvent(new HashChangeEvent("hashchange"));
  }, [agenteAbierto, equipo, params]);
  const { dibujados, mas } = useMemo(() => paraElMapa(agentes), [agentes]);
  const despiertos = agentes.filter((a) => !["dormido", "pausa", "detenido"].includes(a.estado)).length;
  const max = equipo?.despiertos_max ?? 4;
  const aPedido = equipo?.modo === "apedido";   // NexOS: el encabezado cuenta estados (la app de escritorio sigue con despiertos)
  const abrir = (id: string, p: Pestana = "identidad") => cambiarParams({ agente: id, pestana: p === "identidad" ? null : p, borrador: null });
  const crear = () => cambiarParams({ borrador: "nuevo", agente: null, pestana: null });
  const cerrar = () => { setSugerido(null); cambiarParams({ agente: null, borrador: null, pestana: null }); };

  async function hacer(id: string, accion: AccionAgente) {
    try {
      const plan = await cliente.accionAgente(id, accion);
      await cliente.aprobar(plan.plan.huella); // el dueño ya confirmó (o la acción no pide confirmar)
      if (accion === "quitar" && agenteAbierto === id) cerrar();
      recargar();
      franja({ texto: es.equipo.deshacer.listo, deshacer: () => { void cliente.deshacer().then(recargar); } });
    } catch { franja({ texto: es.errores.guardar }); }
  }
  function itemsMenu(id: string): ItemMenu[] {
    const a = agentes.find((x) => x.nombre === id); if (!a) return [];
    const pausado = a.estado === "pausa";
    return [
      { texto: es.equipo.menu.editar, alElegir: () => abrir(id) },
      { texto: pausado ? es.equipo.menu.reanudar : es.equipo.menu.pausar, alElegir: () => (pausado ? void hacer(id, "reanudar") : setConfirmar({ id, accion: "pausar" })) },
      { texto: es.equipo.menu.duplicar, alElegir: () => void hacer(id, "duplicar") },
      { texto: es.equipo.menu.quitar, peligro: true, separado: true, alElegir: () => setConfirmar({ id, accion: "quitar" }) },
    ];
  }
  const nombreDe = (id: string) => agentes.find((a) => a.nombre === id)?.nombre_visible ?? id;
  const textoConfirmar = confirmar ? t(confirmar.accion === "pausar" ? es.equipo.pausar.pregunta : es.equipo.quitar.pregunta, { nombre: nombreDe(confirmar.id) }) : "";

  return (
    <div className="equipo">
      <div className="equipo-barra">
        <div className="segmentado" role="radiogroup" aria-label={es.extra.vista}>
          {(["mapa", "lista"] as const).map((v) => (
            <button key={v} type="button" role="radio" aria-checked={vista === v} disabled={chica && v === "mapa"}
              onClick={() => cambiarParams({ vista: v === "mapa" ? null : "lista" })}>{es.equipo.vistas[v]}</button>
          ))}
        </div>
        {aPedido ? (
          <span className="despiertos resumen-equipo" role="status" data-resumen>
            <i className={"punto " + (necesitaAlDueno(agentes) ? "aviso" : "ok")} aria-hidden="true" />
            <span>{textoResumen(agentes)}</span>
          </span>
        ) : (
          <span className="despiertos" role="status">
            <span className="pastillas" aria-hidden="true">{Array.from({ length: max }, (_, i) => <i key={i} className={i < despiertos ? undefined : "libre"} />)}</span>
            <span>{t(es.equipo.despiertos, { n: despiertos, max })}</span>
          </span>
        )}
        <span className="separa" />
        <Boton variante="principal" icono="mas" onClick={crear} data-nuevo-agente>{es.equipo.acciones.agente}</Boton>
      </div>
      {error && <EstadoError texto={es.errores.nucleo} alReintentar={recargar} />}
      {equipo && agentes.length === 0 && vista === "mapa" && <EstadoVacio titulo={es.equipo.vacio.titulo} accion={{ texto: es.equipo.vacio.accion, alHacer: crear }} />}
      {vista === "mapa" && (equipo ? agentes.length > 0 : !error) && (
        <Mapa ref={mapa} agentes={equipo ? dibujados : []} tema={tema} semantico={equipo?.cerebro?.semantico} cargando={!equipo} atenuado={error}
          abierto={agenteAbierto} pestana={pestana} sitioBorrador={!!borrador} mas={mas}
          alMas={() => cambiarParams({ vista: "lista" })} alAbrir={(id) => abrir(id)} alMenu={(id, b) => setMenu({ id, ancla: b })}
          alCerebro={() => irA("memoria")} alLinea={(a, b) => irA("actividad", new URLSearchParams({ par: `${a}-${b}` }))} />
      )}
      {vista === "lista" && <ListaEquipo cliente={cliente} vuelta={vuelta} aPedido={aPedido} alAbrir={(id) => abrir(id)} alMenu={(id, b) => setMenu({ id, ancla: b })} alCrear={crear} />}

      <Ficha abierta={!!(agenteAbierto || borrador) && !!ficha} modo={borrador ? "borrador" : "editar"} inicial={ficha} claveBorrador={borrador ?? "nuevo"}
        sugerido={sugerido && sugerido.agente === agenteAbierto && ficha?.nombre === agenteAbierto ? sugerido.ficha : null}
        agente={agentes.find((a) => a.nombre === agenteAbierto) ?? null} pestana={pestanaFicha}
        alPestana={(p) => cambiarParams({ pestana: p === "identidad" ? null : p })} alCerrar={cerrar} alAplicado={() => { setSugerido(null); recargar(); setVueltaFicha((v) => v + 1); }}
        cliente={cliente} totalAgentes={agentes.length} isla={isla}
        hayOtroCoordinador={agentes.some((a) => a.rol === "coordinador" && a.nombre !== agenteAbierto)}
        alMenu={(b) => agenteAbierto && setMenu({ id: agenteAbierto, ancla: b })} />
      {menu && <Menu ancla={menu.ancla} nombre={es.extra.menuAgente} items={itemsMenu(menu.id)} alCerrar={() => setMenu(null)} />}
      <Dialogo abierto={!!confirmar} texto={textoConfirmar} peligro={confirmar?.accion === "quitar"}
        si={confirmar?.accion === "pausar" ? es.equipo.pausar.si : es.equipo.quitar.si} no={es.equipo.pausar.no}
        alCancelar={() => setConfirmar(null)} alAceptar={() => { const c = confirmar!; setConfirmar(null); void hacer(c.id, c.accion); }} />
    </div>
  );
}

/** NexOS, pedido 8: aplica los cambios de un borrador del MCP (forma de PUT /v1/agentes/{n}/ficha) sobre una ficha. Si el
 * resultado no es una ficha válida, queda la ficha sin cambios. */
function conCambios(f: TFicha, c: Record<string, unknown>): TFicha {
  const obj = (x: unknown) => (x && typeof x === "object" && !Array.isArray(x) ? (x as Record<string, unknown>) : {});
  const r: Record<string, unknown> = { ...f, identidad: { ...f.identidad, ...obj(c.identidad) }, rol: { ...f.rol, ...obj(c.rol) } };
  for (const k of ["herramientas", "escritura", "nivel"] as const) if (c[k] !== undefined) r[k] = c[k];
  if (typeof c.nombre === "string") r.nombre = c.nombre;
  if (obj(c.canal).via) r.canal = { ...f.canal, via: obj(c.canal).via };
  const v = EsquemaFicha.safeParse(r);
  return v.success ? v.data : f;
}
