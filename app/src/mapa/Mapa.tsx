/**
 * Mapa del equipo (DISENO 4.2 y 5). Dos capas: la figura (SVG sin texto, `figura.ts`) y la interfaz (HTML: rótulos como
 * botones reales, globo de las líneas, foco). Un solo mapa montado: se destruye al desmontar. Pausa fuera de vista.
 */
import { forwardRef, useCallback, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from "react";
import type { AgenteEquipo } from "../api/esquemas";
import { Icono } from "../componentes/Icono";
import { es, t } from "../textos/es";
import type { EnlaceAgente } from "./conectores";
import { crearFigura, vivirFigura, type Figura } from "./figura";
import type { AgenteMapa, Pestana } from "./puesto";

export const TEXTO_ESTADO: Record<AgenteEquipo["estado"], string> = {
  trabajando: es.equipo.estados.trabajando, esperando: es.equipo.estados.esperando, "esperando-respuesta": es.equipo.esperandoRespuesta,
  "pide-permiso": es.equipo.estados.pidePermiso, dormido: es.equipo.estados.dormido, pausa: es.equipo.estados.pausa,
  "sin-cupo": es.equipo.estados.sinCupo, detenido: es.equipo.estados.detenido,
  listo: es.equipo.estados.listo, "sin-conexion": es.equipo.estados.sinConexion,
};
export const PUNTO_ESTADO: Record<AgenteEquipo["estado"], string> = {
  trabajando: "acento", esperando: "azul", "esperando-respuesta": "azul", "pide-permiso": "aviso", dormido: "apagado",
  pausa: "apagado", "sin-cupo": "aviso", detenido: "error", listo: "ok", "sin-conexion": "error",
};
export function metaAgente(a: AgenteEquipo): string {
  const canal = a.canal.tipo === "telegram" ? es.equipo.canal.telegram : es.equipo.rotulo.sinCanal;
  return canal + " · " + t(es.equipo.rotulo.herramientas, { n: a.herramientas.length });
}
export function aMapa(a: AgenteEquipo): AgenteMapa {
  // a pedido: "listo" se dibuja como el que espera en su puesto (despierto, sin trabajar) y "sin-conexion" como detenido
  const e = a.estado === "esperando-respuesta" || a.estado === "listo" ? "esperando" : a.estado === "sin-conexion" ? "detenido" : a.estado;
  return { id: a.nombre, nombre: a.nombre_visible, estado: e, coordinador: a.rol === "coordinador", conCanal: a.canal.tipo === "telegram", herramientas: a.herramientas.length };
}

export interface ApiMapa { mensaje(de: string, para: string): boolean; cerebro(id: string, tipo: "busqueda" | "nota"): void; despertar(id: string): void }
interface Props {
  agentes: AgenteEquipo[];             // ya recortados a 12, despiertos primero
  tema: "claro" | "oscuro";
  semantico?: boolean;
  abierto: string | null;
  pestana: Pestana;
  sitioBorrador: boolean;
  modo?: "app" | "demo";
  cargando?: boolean;
  atenuado?: boolean;
  alAbrir(id: string): void;
  alMenu?(id: string, boton: HTMLButtonElement): void;
  alCerebro?(): void;
  alLinea?(a: string, b: string): void;
  sinLlegada?: boolean;
  /** Agentes que no entran en el mapa (más de 12): rótulo "{n} más" que lleva a la Lista. */
  mas?: number;
  alMas?(): void;
  /** Fase 11b (recorrido de prueba): un guion mueve la figura. Sin bucles propios ni llegada automática; con datos reales no se usa. */
  guion?: boolean;
  /** Fase 11b: entrega la figura dibujada (y null al destruirla) para que el guion arme su línea de tiempo con sus piezas. */
  alFigura?(f: Figura | null): void;
  /** Fase 11b (recorrido): estado que muestran los rótulos (texto y punto), sin tocar la figura ni redibujarla. Con datos reales no se usa. */
  estadosRotulo?: Record<string, AgenteEquipo["estado"]>;
}

/** Los 12 que dibuja el mapa (DISENO 4.2): primero los despiertos, después los últimos que trabajaron. */
export function paraElMapa(agentes: AgenteEquipo[]): { dibujados: AgenteEquipo[]; mas: number } {
  const dorm = (a: AgenteEquipo) => (a.estado === "dormido" || a.estado === "pausa" || a.estado === "detenido" ? 1 : 0);
  const orden = [...agentes].sort((x, y) => dorm(x) - dorm(y) || Date.parse(y.ultima_vez ?? "1970-01-01T00:00:00Z") - Date.parse(x.ultima_vez ?? "1970-01-01T00:00:00Z"));
  return { dibujados: orden.slice(0, 12), mas: Math.max(0, agentes.length - 12) };
}

/** Clave de estructura: si cambia, se vuelve a dibujar la figura (sin repetir la llegada). Los estados vivos no la cambian. */
function estructura(ag: AgenteEquipo[], tema: string) {
  const pares = ag.flatMap((a) => a.enlaces.filter((e) => e.mensajes_hoy > 0).map((e) => [a.nombre, e.a].sort().join("-") + ":" + (e.mensajes_hoy >= 15 ? 3 : e.mensajes_hoy >= 5 ? 2 : 1)));
  return JSON.stringify([tema, ag.map((a) => [a.nombre, a.rol, a.canal.tipo, Math.min(3, a.herramientas.length)]), [...new Set(pares)].sort()]);
}
function estadosDe(ag: AgenteEquipo[]) { return JSON.stringify(ag.map((a) => [a.nombre, a.estado])); }

export const Mapa = forwardRef<ApiMapa, Props>(function Mapa(p, ref) {
  const lienzo = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const F = useRef<Figura | null>(null);
  const soltar = useRef<(() => void) | null>(null);
  const dibujado = useRef(false);
  const [lugares, setLugares] = useState<Record<string, [number, number]>>({});
  const [cerebroEn, setCerebroEn] = useState<[number, number] | null>(null);
  const [sitioEn, setSitioEn] = useState<[number, number] | null>(null);
  const [compacto, setCompacto] = useState(false);
  const [foco, setFoco] = useState<string | null>(null);
  const [globo, setGlobo] = useState<{ x: number; y: number; texto: string } | null>(null);
  const abiertoRef = useRef(p.abierto);
  abiertoRef.current = p.abierto;
  const props = useRef(p); props.current = p;

  const clave = estructura(p.agentes, p.tema);
  const claveEstados = estadosDe(p.agentes);

  const ubicar = useCallback(() => {
    const f = F.current; if (!f) return;
    const l: Record<string, [number, number]> = {};
    for (const [id, s] of Object.entries(f.est)) { const q = f.enPantalla(s.ancla); l[id] = [q[0], q[1] + (s.lado === "abajo" ? 6 : 0)]; }
    setLugares(l);
    setCerebroEn(f.cer.ancla ? (() => { const q = f.enPantalla(f.cer.ancla); return [q[0], q[1] + 4] as [number, number]; })() : null);
    const m = f.marcas[0]?.uvSitio;
    setSitioEn(m ? (() => { const w = [(m[0] + m[1]) / 2 + 1.7, (m[1] - m[0]) / 2 + 1.7, 0]; const q = f.enPantalla(w); return [q[0], q[1] + 4] as [number, number]; })() : null);
    setCompacto(f.escala() < 0.62 || Object.keys(f.est).length > 6);
  }, []);

  // ---- dibujar (y volver a dibujar si cambia la estructura) ----
  useLayoutEffect(() => {
    const s = svg.current!, esc = lienzo.current!;
    soltar.current?.();
    const agentes = props.current.agentes.map(aMapa);
    const enlaces: EnlaceAgente[] = props.current.agentes.map((a) => ({ nombre: a.nombre, enlaces: a.enlaces }));
    const f = crearFigura(s, { modo: props.current.modo ?? "app", tema: props.current.tema, agentes, enlaces, semantico: props.current.semantico });
    F.current = f;
    soltar.current = vivirFigura(f, { escenario: esc, sinLlegada: dibujado.current || props.current.sinLlegada, quieto: props.current.cargando || props.current.guion, bloqueado: () => !!abiertoRef.current });
    dibujado.current = true;
    props.current.alFigura?.(f);
    // líneas: globo con quiénes, cuántos mensajes hoy y el último asunto; tocarla abre Actividad filtrada
    const nombre = (id: string) => props.current.agentes.find((a) => a.nombre === id)?.nombre_visible ?? id;
    const mostrar = (ev: PointerEvent, texto: string) => { const r = esc.getBoundingClientRect(); setGlobo({ x: ev.clientX - r.left, y: ev.clientY - r.top, texto }); };
    for (const l of f.lineas) {
      const ch = l.charla;
      const texto = `${nombre(ch.a)} · ${nombre(ch.b)} · ${t(es.equipo.lineas.mensajes, { n: ch.hoy })}` + (ch.asunto ? ` · ${t(es.equipo.lineas.ultimo, { asunto: ch.asunto })}` : "");
      l.toque.addEventListener("pointermove", (ev: PointerEvent) => mostrar(ev, texto));
      l.toque.addEventListener("pointerleave", () => setGlobo(null));
      l.toque.addEventListener("click", (ev: Event) => { ev.stopPropagation(); props.current.alLinea?.(ch.a, ch.b); });
    }
    for (const [id, l] of Object.entries(f.alCerebro) as [string, { toque: SVGElement }][]) {
      l.toque.addEventListener("pointermove", (ev: Event) => mostrar(ev as PointerEvent, `${es.equipo.lineas.cerebro} · ${nombre(id)}`));
      l.toque.addEventListener("pointerleave", () => setGlobo(null));
    }
    const alFoco = (e: Event) => setFoco((e as CustomEvent).detail);
    s.addEventListener("piezas:foco", alFoco);
    requestAnimationFrame(ubicar);
    return () => { s.removeEventListener("piezas:foco", alFoco); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave]);

  // ---- soltar al desmontar ----
  useEffect(() => () => { props.current.alFigura?.(null); soltar.current?.(); soltar.current = null; F.current = null; }, []);

  // ---- estados vivos: despertar anima; otros cambios redibujan sin llegada ----
  const estadosAntes = useRef(claveEstados);
  useEffect(() => {
    if (estadosAntes.current === claveEstados) return;
    const antes = new Map<string, string>(JSON.parse(estadosAntes.current));
    estadosAntes.current = claveEstados;
    const f = F.current; if (!f) return;
    let redibujar = false;
    for (const a of p.agentes) {
      const e0 = antes.get(a.nombre);
      if (e0 === a.estado) continue;
      if (e0 === "dormido" && a.estado === "trabajando") f.despertar(a.nombre);
      else redibujar = true;
    }
    if (redibujar) { soltar.current?.(); const s = svg.current!; const agentes = p.agentes.map(aMapa); const enlaces = p.agentes.map((a) => ({ nombre: a.nombre, enlaces: a.enlaces }));
      const nf = crearFigura(s, { modo: p.modo ?? "app", tema: p.tema, agentes, enlaces, semantico: p.semantico }); F.current = nf;
      soltar.current = vivirFigura(nf, { escenario: lienzo.current!, sinLlegada: true, bloqueado: () => !!abiertoRef.current }); requestAnimationFrame(ubicar); }
  }, [claveEstados, p.agentes, p.modo, p.tema, p.semantico, ubicar]);

  // ---- ficha abierta: el puesto se despieza y la pieza de la pestaña se marca en naranja ----
  useEffect(() => {
    const f = F.current; if (!f) return;
    f.abrir(p.abierto, p.pestana);
    if (p.abierto) f.enfocar(p.abierto); else f.enfocar(null);
    f.marcarSitio(p.sitioBorrador ? 0 : null);
  }, [p.abierto, p.pestana, p.sitioBorrador, clave]);

  // con la ficha abierta, el mapa se corre y se achica un poco para que el puesto abierto quede en el centro de lo libre (solo transform)
  useEffect(() => {
    const el = lienzo.current, f = F.current; if (!el || !f || !(p.abierto || p.sitioBorrador)) return;
    const r = el.getBoundingClientRect(), libre = Math.min(r.right, window.innerWidth - 520) - r.left, sc = 0.85;
    let punto: [number, number] | null = null;
    if (p.abierto && f.est[p.abierto]) punto = f.enPantalla([f.est[p.abierto].xy[0], f.est[p.abierto].xy[1], 1]);
    else if (f.marcas[0]) { const m = f.marcas[0].uvSitio; punto = f.enPantalla([(m[0] + m[1]) / 2, (m[1] - m[0]) / 2, 0]); }
    el.style.setProperty("--tx", Math.round(punto ? libre / 2 - punto[0] * sc : 0) + "px");
    el.style.setProperty("--ty", Math.round(((1 - sc) * r.height) / 2) + "px");
    el.style.setProperty("--escala-cajon", String(sc));
  }, [p.abierto, p.sitioBorrador, lugares]);

  useEffect(() => {
    const el = lienzo.current!; const ro = new ResizeObserver(ubicar); ro.observe(el);
    return () => ro.disconnect();
  }, [ubicar]);

  useImperativeHandle(ref, () => ({
    mensaje: (de, para) => F.current?.mensaje(de, para) ?? false,
    cerebro: (id, tipo) => F.current?.cerebroUso(id, tipo),
    despertar: (id) => F.current?.despertar(id),
  }), []);

  const resumen = t(es.extra.mapaResumen, { n: p.agentes.length }) + " " + p.agentes.map((a) => `${a.nombre_visible}: ${TEXTO_ESTADO[a.estado].toLowerCase()}`).join("; ") + ".";
  const enfocar = (id: string | null) => { if (!abiertoRef.current) F.current?.enfocar(id); };

  return (
    <div className={["lienzo", p.abierto || p.sitioBorrador ? "cajon-abierto" : "", p.cargando ? "cargando" : "", p.atenuado ? "atenuado" : "", foco ? "foco-agente" : "", compacto ? "compacto" : ""].filter(Boolean).join(" ")} ref={lienzo}>
      <div className="escena">
        <svg className="figura" ref={svg} role="img" aria-label={resumen}
          onClick={(ev) => {
            const pz = (ev.target as Element).closest(".pz") as SVGGElement | null; if (!pz) return;
            const g = pz.dataset.grupo; if (g === "cerebro") p.alCerebro?.(); else if (g && p.agentes.some((a) => a.nombre === g)) p.alAbrir(g);
          }} />
        <div className="rotulos">
          {p.agentes.map((a0) => {
            const a = p.estadosRotulo?.[a0.nombre] ? { ...a0, estado: p.estadosRotulo[a0.nombre] } : a0;
            const lugar = lugares[a.nombre]; if (!lugar) return null;
            const ladoR = F.current?.est[a.nombre]?.lado;
            return (
              <div key={a.nombre} data-agente={a.nombre} role="group" aria-label={`${a.nombre_visible}, ${TEXTO_ESTADO[a.estado]}`}
                className={["rotulo", a.estado === "dormido" ? "dormido" : "", ladoR === "derecha" ? "a-la-derecha" : ladoR === "izquierda" ? "a-la-izquierda" : "", foco === a.nombre ? "foco" : "", p.abierto === a.nombre ? "abierto" : ""].filter(Boolean).join(" ")}
                style={{ left: lugar[0] + "px", top: lugar[1] + "px" }}
                onPointerEnter={() => enfocar(a.nombre)} onPointerLeave={() => enfocar(null)} onFocus={() => enfocar(a.nombre)} onBlur={() => enfocar(null)}>
                <span className="nombre">
                  <button type="button" className="enlace-rotulo" onClick={() => p.alAbrir(a.nombre)}>{a.nombre_visible}</button>
                  {p.alMenu && <button type="button" className="mas" aria-haspopup="menu" aria-label={es.extra.masAcciones + ": " + a.nombre_visible} onClick={(e) => p.alMenu!(a.nombre, e.currentTarget)}><Icono nombre="puntos" /></button>}
                </span>
                <span className="que">{a.funcion}</span>
                <span className="estado"><i className={"punto " + PUNTO_ESTADO[a.estado]} aria-hidden="true" />{TEXTO_ESTADO[a.estado]}</span>
                <span className="meta">{metaAgente(a)}</span>
                {a.en_respaldo && <span className="marca-tipo">{es.cuentas.mapa}</span>}
              </div>
            );
          })}
          {cerebroEn && (
            <button type="button" className="rotulo cerebro" style={{ left: cerebroEn[0] + "px", top: cerebroEn[1] + "px" }} onClick={() => p.alCerebro?.()}>
              <span className="nombre">{es.equipo.lineas.cerebro}</span>
            </button>
          )}
          {p.sitioBorrador && sitioEn && (
            <div className="rotulo sitio" style={{ left: sitioEn[0] + "px", top: sitioEn[1] + "px" }}><span className="nombre">{es.equipo.crear.borrador}</span></div>
          )}
        </div>
      </div>
      {!!p.mas && (
        <button type="button" className="rotulo mas-agentes" aria-label={p.mas === 1 ? es.extra.masAgente : t(es.extra.masAgentes, { n: p.mas })} onClick={() => p.alMas?.()}>
          <span className="nombre">{t(es.equipo.mas, { n: p.mas })}</span>
        </button>
      )}
      <div className={"globo" + (globo ? " visible" : "")} role="tooltip" style={globo ? { left: globo.x + "px", top: globo.y + "px" } : undefined}>{globo?.texto}</div>
      <div className="leyenda" aria-hidden="true">
        <span><svg viewBox="0 0 26 6"><path d="M1 3h24" className="ley-punteada" /></svg>{es.extra.leyendaAgentes}</span>
        <span><svg viewBox="0 0 26 6"><path d="M1 3h24" className="ley-continua" /></svg>{es.extra.leyendaCerebro}</span>
      </div>
    </div>
  );
});
