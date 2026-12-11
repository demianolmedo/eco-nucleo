/* eslint-disable @typescript-eslint/no-explicit-any */
/**
 * Figura del mapa del equipo (DISENO 5): capa de figura en SVG, sin texto. Port de `maqueta/js/mapa.js` (aprobada) a módulos.
 * Skill elementos-complejos, receta 1 (SVG isométrico + GSAP, motor `piezas-iso.js`). Niveles de cada pieza:
 *   pz = llegar y despiece de la línea maestra; wk = trabajo; pt = estado, puntero y despiece de la ficha.
 * Lista de piezas (antes de dibujar), con N agentes visibles (hasta 12):
 *   base: base-capa-1, base-capa-2, base-losa, base-borde, base-marca-1..4 (sitios libres)      = 4 + sitios
 *   cerebro: cerebro-base, cerebro-estante-1..3, cerebro-carpeta-1..4, cerebro-luz, cerebro-lupa = 10
 *   puestos: 9 a 13 cada uno (ver puesto.ts)
 *   conectores: linea-a-b por par que se habló (punteada, 3 grosores) + paquete naranja por línea
 *               linea-cerebro-x por agente (continua y fina) + paquete azul por agente
 * Con 1 agente: 12 + 10 + 8 + 1 + 1 = 32 o más. Con 4 (demo): 85.
 */
import { gsap, motor } from "./motor/cargar";
import { charlasDe, type Charla, type EnlaceAgente } from "./conectores";
import { CEREBRO, posiciones, sitiosLibres, xy, type UV } from "./posiciones";
import { armarPuesto, desdeDe, LADO, type AgenteMapa, type Pestana, type Puesto } from "./puesto";

// Tonos de la figura por modo. Oscuro = los del motor ("Noche"); claro = "Porcelana", con el mismo naranja.
const TONOS: Record<"claro" | "oscuro", Record<string, string[]>> = {
  oscuro: { azul: ["#7FB0E6", "#4F86C6", "#3A6AA3", "rgba(220,235,250,.6)"] },
  claro: {
    noche: ["#E7EBF1", "#D5DCE6", "#C4CDDA", "rgba(24,33,47,.16)"],
    acero: ["#CBD6E4", "#B0C1D5", "#9AAEC6", "rgba(24,33,47,.26)"],
    acero2: ["#A4BAD6", "#86A2C4", "#6F8DB2", "rgba(24,33,47,.3)"],
    vidrio: ["#FFFFFF", "#E8EDF3", "#D6DEE8", "rgba(24,33,47,.3)"],
    papel: ["#FFFFFF", "#F0F2F6", "#DFE4EB", "rgba(24,33,47,.34)"],
    azul: ["#8DB4DD", "#5F8FC2", "#4A78AB", "rgba(24,33,47,.3)"],
  },
};
/** El naranja de la figura (base, sombra y luz) sale del token --acento: si una instalación cambia la paleta (NexOS, 10g), la
 * figura la sigue. Con el acento de siempre da casi los mismos tres tonos de antes (#F97316, #C2570C y #FDA65B). */
function naranjaDe(css: CSSStyleDeclaration): string[] {
  const rgb = aRgb(css.getPropertyValue("--acento").trim()) ?? [249, 115, 22];
  const mezcla = (c: number[], k: number) => rgb.map((x, i) => Math.round(x + (c[i] - x) * k));
  const hex = (c: number[]) => "#" + c.map((x) => x.toString(16).padStart(2, "0")).join("");
  return [hex(rgb), hex(mezcla([0, 0, 0], 0.22)), hex(mezcla([255, 255, 255], 0.3))];
}
function aRgb(color: string): number[] | null {
  if (!color) return null;
  const el = document.createElement("span");
  el.style.color = color;
  document.body.appendChild(el);
  const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(getComputedStyle(el).color);
  el.remove();
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}

export interface OpcionesFigura {
  /** "demo": la línea maestra trae el trabajo y un despiece (verificar.py). "app": el trabajo lo mueven los estados reales. */
  modo: "app" | "demo";
  tema: "claro" | "oscuro";
  agentes: AgenteMapa[];
  enlaces: EnlaceAgente[];
  semantico?: boolean;
  /** Agente abierto en la demo (su puesto se despieza y resalta la pestaña Memoria). */
  demoAbre?: string;
}

export type Figura = ReturnType<typeof crearFigura>;

export function crearFigura(svg: SVGSVGElement, o: OpcionesFigura) {
  const reducido = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const css = getComputedStyle(document.documentElement);
  const colorAzul = css.getPropertyValue("--azul").trim() || "#7FB0E6";
  const colorTexto2 = css.getPropertyValue("--texto-2").trim() || "#A9B4C4";
  const NARANJA = naranjaDe(css);
  const oscuro = o.tema === "oscuro";
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  const E = motor()(svg, { escala: 26, origen: [600, 120], tonos: TONOS[o.tema] });
  const D = E.D;
  let desde: number[] | null = null;
  const op = (x: any = {}) => { if (desde && !x.desde) x.desde = desde; return x; };
  const c = (n: string, g: string, p: number[], t: number[], x?: any) => E.caja(n, g, p, t, op(x));
  const cil = (n: string, g: string, b: number[], r: number, h: number, x?: any) => E.cil(n, g, b, r, h, op(x));

  const agentes = o.agentes.slice(0, 12);
  const pos = posiciones(agentes.length);
  const est: Record<string, Puesto & { uvP: UV }> = {};
  const cxy = xy(CEREBRO);
  const charlas: Charla[] = charlasDe(o.enlaces, new Set(agentes.map((a) => a.id)));

  // ---------- Base: se ajusta a los puestos (2 capas, losa, borde y marcas de los sitios libres) ----------
  const puntos = [...pos, CEREBRO, ...sitiosLibres(agentes.length)].map(xy);
  const minX = Math.min(...puntos.map((p) => p[0])) - LADO / 2 - 1.5, maxX = Math.max(...puntos.map((p) => p[0])) + LADO / 2 + 1.5;
  const minY = Math.min(...puntos.map((p) => p[1])) - LADO / 2 - 1.5, maxY = Math.max(...puntos.map((p) => p[1])) + LADO / 2 + 1.5;
  const W = maxX - minX, H = maxY - minY;
  desde = [0, 0, -3];
  c("base-capa-2", "base", [minX + 1.2, minY + 1.2, -1.25], [W - 2.4, H - 2.4, 0.45], { tono: "noche", exp: [0, 0, -2.4] });
  c("base-capa-1", "base", [minX + 0.6, minY + 0.6, -0.8], [W - 1.2, H - 1.2, 0.45], { tono: "noche", exp: [0, 0, -1.4] });
  c("base-losa", "base", [minX, minY, -0.35], [W, H, 0.35], { tono: "noche", exp: [0, 0, -0.6] });
  E.linea("base-borde", "base", [[minX + 0.3, minY + 0.3, 0.01], [maxX - 0.3, minY + 0.3, 0.01], [maxX - 0.3, maxY - 0.3, 0.01], [minX + 0.3, maxY - 0.3, 0.01], [minX + 0.3, minY + 0.3, 0.01]], { color: oscuro ? "rgba(159,176,200,.22)" : "rgba(24,33,47,.14)", grosor: 1, desde: [0, 0, -3] });
  const sitios = sitiosLibres(agentes.length);
  const marcas = sitios.map((uv, i) => {
    const q = xy(uv), m = 1.7;
    const p = E.linea("base-marca-" + (i + 1), "base", [[q[0] - m, q[1] - m, 0.02], [q[0] + m, q[1] - m, 0.02], [q[0] + m, q[1] + m, 0.02], [q[0] - m, q[1] + m, 0.02], [q[0] - m, q[1] - m, 0.02]], { punteada: true, color: oscuro ? "rgba(159,176,200,.28)" : "rgba(24,33,47,.2)", grosor: 1.2, desde: [0, 0, -3] });
    p.pz.classList.add("marca"); p.uvSitio = uv;
    return p;
  });

  // ---------- Conectores: punteadas entre agentes y continuas al cerebro (se dibujan al final) ----------
  desde = null;
  agentes.forEach((a, i) => { est[a.id] = { uvP: pos[i] } as any; });
  const centro = (id: string) => { const q = xy(est[id].uvP); return [q[0], q[1], 0.32]; };
  function ruta(a: string, b: string) {
    const A = est[a].uvP, B = est[b].uvP, mid = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2];
    const pasa = Math.abs(mid[0] - CEREBRO[0]) < 3 && Math.abs(mid[1] - CEREBRO[1]) < 3;
    const pts = [centro(a)];
    if (pasa) {
      if (A[0] === B[0]) { const d = Math.sign(B[1] - A[1]) || 1; pts.push([...xy([6, A[1] + 7 * d]), 0.32], [...xy([6, B[1] - 7 * d]), 0.32]); } // de atrás hacia adelante: rodea por la derecha
      else { const d = Math.sign(B[0] - A[0]) || 1; pts.push([...xy([A[0] + 7 * d, 17]), 0.32], [...xy([B[0] - 7 * d, 17]), 0.32]); } // de lado a lado: por detrás del cerebro, hacia adentro
    }
    pts.push(centro(b));
    return pts;
  }
  const lineas: any[] = [];
  for (const ch of charlas) {
    const p = E.linea("linea-" + ch.a + "-" + ch.b, "conectores", ruta(ch.a, ch.b), { punteada: true, color: colorAzul, grosor: [0, 1.2, 2, 3][ch.nivel], llega: false, exp: [0, 0, 0.4] });
    p.pz.classList.add("linea-ag"); p.charla = ch;
    const toque = E.linea("", "", p.puntos.map((q: number[]) => [q[0], q[1], q[2]]), { en: p, grosor: 16 }); // zona de toque, no cuenta como pieza
    toque.forma.setAttribute("class", "toque"); p.toque = toque.forma;
    lineas.push(p);
  }
  const alCerebro: Record<string, any> = {};
  for (const a of agentes) {
    const p = E.linea("linea-cerebro-" + a.id, "conectores", [centro(a.id), [cxy[0], cxy[1], 0.36]], { color: colorTexto2, grosor: 1, llega: false, exp: [0, 0, 0.4] });
    p.forma.setAttribute("stroke-opacity", "0.55"); p.pz.classList.add("linea-ce");
    const toque = E.linea("", "", p.puntos, { en: p, grosor: 16 }); toque.forma.setAttribute("class", "toque");
    p.toque = toque.forma; p.agente = a.id;
    alCerebro[a.id] = p;
  }

  // ---------- Puestos y cerebro, de atrás hacia adelante ----------
  const cer: any = {};
  function cerebro() {
    desde = [0, 0, 7];
    E.correr([cxy[0] - LADO / 2, cxy[1] - LADO / 2, 0]);
    cer.base = c("cerebro-base", "cerebro", [0, 0, 0], [4, 4, 0.35], { tono: "acero" });
    cer.estantes = [0, 1, 2].map((i) => c("cerebro-estante-" + (i + 1), "cerebro", [0.45, 0.55, 0.35 + i * 0.55], [1.35, 2.9, 0.5], { tono: "azul" }));
    cer.carpetas = [0, 1, 2, 3].map((i) => c("cerebro-carpeta-" + (i + 1), "cerebro", [0.6, 0.72 + i * 0.66, 2.0], [0.95, 0.42, 0.62], { tono: i === 1 ? "vidrio" : "papel" }));
    cer.luz = cil("cerebro-luz", "cerebro", [3.25, 0.75, 0.35], 0.2, 0.55, { tono: o.semantico ? "azul" : "noche" });
    cer.lupa = cil("cerebro-lupa", "cerebro", [2.85, 2.2, 0.35], 0.42, 0.12, { tono: "vidrio" });
    c("", "", [3.05, 2.85, 0.37], [0.12, 0.6, 0.08], { tono: "acero2", en: cer.lupa });
    cer.ancla = E.L(LADO, LADO, 0);
  }
  const orden = agentes.map((a, i) => ({ a, uv: pos[i] as UV, cerebro: false })).concat([{ a: null as any, uv: CEREBRO, cerebro: true }])
    .sort((x, y) => x.uv[1] - y.uv[1] || x.uv[0] - y.uv[0]);
  for (const s of orden) {
    if (s.cerebro) { cerebro(); continue; }
    desde = desdeDe(s.uv);
    est[s.a.id] = Object.assign(armarPuesto(E, s.a, s.uv, op, agentes.length > 5), { uvP: s.uv });
  }

  // ---------- Lo que viaja (capa del aire): un paquete naranja por línea y uno azul por agente ----------
  E.correr(); desde = null;
  const paquete = (nombre: string, tono: string, linea: any) => {
    const q = linea.puntos[0];
    const p = c(nombre, "conectores", [q[0] - 0.17, q[1] - 0.17, 0.4], [0.34, 0.34, 0.34], { tono, aire: true, llega: false, exp: [0, 0, 1.2] });
    p.linea = linea; return p;
  };
  lineas.forEach((l) => { l.paquete = paquete("paquete-" + l.charla.a + "-" + l.charla.b, "naranja", l); });
  Object.values(alCerebro).forEach((l: any) => { l.paquete = paquete("paquete-cerebro-" + l.agente, "azul", l); });

  // ---------- Trabajo de un puesto según su estado real (nada se mueve en uno que espera, salvo el visor) ----------
  function trabajoPuesto(s: Puesto, tl: any, t0: number) {
    const p = s.p, e = s.a.estado;
    if (e === "dormido" || e === "pausa" || e === "detenido" || e === "sin-cupo") return;
    const parpadeo = (t: number) => tl.to(p.visor.wk, { opacity: 0.2, duration: 0.1, yoyo: true, repeat: 1, ease: "none" }, t0 + t);
    parpadeo(1.2);
    if (e === "trabajando") {
      parpadeo(2.6);
      const giro = D([0.1, -0.1, 0]);
      tl.to([p.cabeza.wk, p.visor.wk], { x: giro.x, y: giro.y, duration: 0.35, yoyo: true, repeat: 1, ease: "sine.inOut" }, t0 + 0.6);
      const sale = D([0.55, 0, 0]);
      tl.to(p.ficheroCajon.wk, { x: sale.x, y: sale.y, duration: 0.35, ease: "power2.out" }, t0 + 1.0).to(p.ficheroCajon.wk, { x: 0, y: 0, duration: 0.35, ease: "power2.inOut" }, t0 + 2.0);
      if (p.utiles[0]) tl.to(p.utiles[0].wk, { y: D([0, 0, 0.4]).y, duration: 0.3, yoyo: true, repeat: 1, ease: "power2.out" }, t0 + 1.5);
      if (p.utiles[1]) tl.to(p.utiles[1].wk, { y: D([0, 0, 0.3]).y, duration: 0.25, yoyo: true, repeat: 1, ease: "power2.out" }, t0 + 2.3);
      if (p.onda) for (const t of [0.2, 1.9]) tl.fromTo(p.onda.forma, { opacity: 0, scale: 0.4, transformOrigin: "50% 50%" }, { opacity: 0.9, scale: 1.5, duration: 0.6, ease: "power1.out" }, t0 + t).to(p.onda.forma, { opacity: 0, duration: 0.3 }, t0 + t + 0.6);
    }
    if (e === "pide-permiso") tl.to(p.compuerta.wk, { y: D([0, 0, 0.22]).y, duration: 0.3, yoyo: true, repeat: 3, ease: "sine.inOut" }, t0 + 0.4);
  }
  /** Un paquete recorre su línea. `ida`: de a hacia b (o del agente al cerebro). */
  function viaje(tl: any, l: any, t: number, dur: number, ida: boolean) {
    const u = { u: 0 }, pk = l.paquete;
    tl.set(pk.pz, { opacity: 1 }, t)
      .fromTo(u, { u: 0 }, { u: 1, duration: dur, ease: "power1.inOut", immediateRender: false, onUpdate: () => { const q = l.en(ida ? u.u : 1 - u.u); gsap.set(pk.wk, { x: q.x, y: q.y }); } }, t)
      .set(pk.pz, { opacity: 0 }, t + dur);
  }
  function lupa(tl: any, t: number) { const y1 = D([0, -1.5, 0.9]); tl.to(cer.lupa.wk, { keyframes: [{ x: y1.x, y: y1.y, duration: 0.35 }, { x: 0, y: 0, duration: 0.35, delay: 0.25 }], ease: "power2.inOut" }, t); }
  function carpeta(tl: any, t: number) { const s2 = D([0.7, 0, 0.15]); tl.to(cer.carpetas[1].wk, { x: s2.x, y: s2.y, duration: 0.3, ease: "power2.out" }, t).to(cer.carpetas[1].wk, { x: 0, y: 0, duration: 0.3, ease: "power2.inOut" }, t + 0.5); }
  /** Demo (verificar.py): todos los paquetes y el cerebro trabajan una vez. */
  function trabajoDemo(tl: any, t0: number) {
    lineas.forEach((l, i) => viaje(tl, l, t0 + 0.3 + i * 0.35, 1.1, i % 2 === 0));
    Object.values(alCerebro).forEach((l: any, i) => { const t = t0 + 0.8 + i * 0.4; viaje(tl, l, t, 0.8, true); if (i % 2 === 0) lupa(tl, t + 0.8); else carpeta(tl, t + 0.8); });
  }

  // ---------- Estado de cada puesto en el nivel pt (sube si trabaja, baja si duerme) ----------
  let foco: string | null = null, abierto: string | null = null;
  const base = (s: Puesto) => (s.a.estado === "trabajando" ? D([0, 0, 0.3]) : s.a.estado === "dormido" ? D([0, 0, -0.3]) : { x: 0, y: 0 });
  function colocar(s: Puesto, dur: number) {
    const b = base(s), sube = foco === s.a.id && abierto !== s.a.id ? D([0, 0, 0.28]) : { x: 0, y: 0 }, abre = abierto === s.a.id;
    s.todas.forEach((k, i) => {
      const x = b.x + sube.x + (abre ? k.expPx.x : 0), y = b.y + sube.y + (abre ? k.expPx.y : 0);
      if (dur === 0) gsap.set(k.pt, { x, y }); else gsap.to(k.pt, { x, y, duration: dur, delay: abre ? i * 0.012 : 0, ease: "power3.out", overwrite: true });
    });
  }
  function recostar(s: Puesto) {
    const p = s.p, oc = E.P(s.xy[0] - LADO / 2 + 2.1, s.xy[1] - LADO / 2 + 2.1, 0.3);
    gsap.set(p.cuerpo.wk, { scaleY: 0.5, svgOrigin: oc[0] + " " + oc[1] });
    const cab = D([0.55, 0.25, -0.75]); gsap.set([p.cabeza.wk, p.visor.wk], { x: cab.x, y: cab.y });
    s.todas.forEach((k) => k.pz.classList.add("dormido"));
  }

  const ARMADO = 3.4;
  const tl = E.armar({
    dur: 10, llegan: [0, 2.6], separan: [6.4, 7.5], unen: [7.9, 8.9],
    trabajo(tl: any) {
      [...lineas, ...Object.values(alCerebro)].forEach((l: any, i) => {
        tl.set(l.pz, { opacity: 1 }, 2.4 + i * 0.05).fromTo(l.wk, { opacity: 0 }, { opacity: 1, duration: 0.5, immediateRender: false }, 2.4 + i * 0.05);
      });
      if (o.modo === "demo") { Object.values(est).forEach((s) => trabajoPuesto(s, tl, 2.9)); trabajoDemo(tl, 2.9); }
    },
    cierre(tl: any) {
      if (o.modo !== "demo") return;
      // el despiece de la demo es el de abrir una ficha: solo ese puesto se separa y la pieza de Memoria se pone naranja
      const abre = (o.demoAbre && est[o.demoAbre]) || est[Object.keys(est)[1] ?? Object.keys(est)[0]];
      if (!abre) return;
      E.piezas.forEach((k: any) => { if (abre.todas.includes(k)) return; tl.getTweensOf(k.pz).forEach((tw: any) => { if (tw.startTime() >= 6.3) tw.kill(); }); });
      abre.pestana.memoria.forEach((k: any) => {
        const pol = k.pt.querySelectorAll("polygon");
        tl.to(pol[0], { fill: NARANJA[0], duration: 0.25 }, 6.9).to(pol[1], { fill: NARANJA[1], duration: 0.25 }, 6.9).to(pol[2], { fill: NARANJA[2], duration: 0.25 }, 6.9);
        tl.to(pol, { fill: (i: number) => k.tonosOriginales[i], duration: 0.25 }, 7.8);
      });
    },
  });
  E.piezas.forEach((k: any) => { k.tonosOriginales = Array.prototype.map.call(k.pt.querySelectorAll("polygon"), (p: Element) => p.getAttribute("fill")); });
  Object.values(est).forEach((s) => { if (s.a.estado === "dormido") recostar(s); colocar(s, 0); });

  // ---------- Bucles de trabajo de la app (uno por puesto despierto) ----------
  let bucles: any[] = [];
  function bucle(s: Puesto) { const b = gsap.timeline({ repeat: -1, repeatDelay: 0.4 }); trabajoPuesto(s, b, 0); b.set({}, {}, 3.4); bucles.push(b); }
  function arrancarBucles() { pararBucles(); if (reducido()) return; Object.values(est).forEach(bucle); }
  function pararBucles() { bucles.forEach((b) => b.kill()); bucles = []; }

  function enfocar(id: string | null) {
    if (id === foco) return;
    const antes = foco; foco = id;
    svg.classList.toggle("con-foco", !!id);
    E.piezas.forEach((k: any) => k.pz.classList.toggle("activa", !!id && k.grupo === id));
    lineas.forEach((l) => l.pz.classList.toggle("marcada", !!id && (l.charla.a === id || l.charla.b === id)));
    [antes, id].forEach((g) => { if (g && est[g]) colocar(est[g], 0.35); });
    svg.dispatchEvent(new CustomEvent("piezas:foco", { detail: id }));
  }
  function resaltar(pestana: Pestana | null) {
    E.piezas.forEach((k: any) => k.pz.classList.remove("resalta"));
    if (abierto && est[abierto] && pestana) est[abierto].pestana[pestana].forEach((k: any) => k.pz.classList.add("resalta"));
  }
  function abrir(id: string | null, pestana: Pestana = "identidad") {
    const antes = abierto; abierto = id;
    if (antes && est[antes] && antes !== id) colocar(est[antes], reducido() ? 0 : 0.4); // vuelve a unirse en 400 ms
    if (id && est[id]) colocar(est[id], reducido() ? 0 : 0.6);
    resaltar(id ? pestana : null);
  }
  /** Un mensaje entre dos agentes: el paquete naranja recorre su línea (si la línea ya está dibujada). */
  function mensaje(de: string, para: string): boolean {
    const l = lineas.find((x) => (x.charla.a === de && x.charla.b === para) || (x.charla.a === para && x.charla.b === de));
    if (!l || reducido()) return !!l;
    const t = gsap.timeline(); viaje(t, l, 0, 1.1, l.charla.a === de);
    const s = est[para]; if (s?.p.onda) t.fromTo(s.p.onda.forma, { opacity: 0, scale: 0.4, transformOrigin: "50% 50%" }, { opacity: 0.9, scale: 1.5, duration: 0.6 }, 1.0).to(s.p.onda.forma, { opacity: 0, duration: 0.3 }, 1.6);
    return true;
  }
  /** Un agente busca o anota en el cerebro: paquete azul, lupa o carpeta. */
  function cerebroUso(id: string, tipo: "busqueda" | "nota") {
    const l = alCerebro[id]; if (!l || reducido()) return;
    const t = gsap.timeline(); viaje(t, l, 0, 0.8, true); if (tipo === "busqueda") lupa(t, 0.8); else carpeta(t, 0.8);
  }
  function despertar(id: string) {
    const s = est[id]; if (!s) return;
    s.a.estado = "trabajando";
    const p = s.p, d = reducido() ? 0 : 0.6;
    s.todas.forEach((k) => k.pz.classList.remove("dormido"));
    gsap.to(p.cuerpo.wk, { scaleY: 1, duration: d, ease: "power3.out" });
    gsap.to([p.cabeza.wk, p.visor.wk], { x: 0, y: 0, duration: d, ease: "power3.out" });
    const pol = p.visor.pt.querySelectorAll("polygon");
    gsap.to(pol[0], { fill: NARANJA[2], duration: d }); gsap.to(pol[1], { fill: NARANJA[0], duration: d }); gsap.to(pol[2], { fill: NARANJA[1], duration: d });
    colocar(s, d);
    if (bucles.length) setTimeout(() => bucle(s), d * 1000 + 50);
  }
  function marcarSitio(i: number | null) { marcas.forEach((m, j) => m.pz.classList.toggle("marca-sitio", j === i)); }
  /** Punto del mundo -> píxeles dentro del contenedor de la escena (sin las transformaciones de CSS). */
  function enPantalla(p: number[]): [number, number] {
    const vb = svg.viewBox.baseVal, cs = getComputedStyle(svg), l = parseFloat(cs.left) || 0, t = parseFloat(cs.top) || 0;
    const w = svg.clientWidth || parseFloat(cs.width), h = svg.clientHeight || parseFloat(cs.height);
    if (!vb || !vb.width || !w) return [0, 0];
    const k = Math.min(w / vb.width, h / vb.height), ox = l + (w - vb.width * k) / 2, oy = t + (h - vb.height * k) / 2, q = E.P(p[0], p[1], p[2]);
    return [ox + (q[0] - vb.x) * k, oy + (q[1] - vb.y) * k];
  }
  /** Escala con que se dibuja la figura (para achicar los rótulos cuando hay muchos puestos). */
  function escala(): number {
    const vb = svg.viewBox.baseVal, w = svg.clientWidth, h = svg.clientHeight;
    return vb && vb.width && w ? Math.min(w / vb.width, h / vb.height) : 1;
  }
  function estacionCercana(ev: PointerEvent, radio = 120): string | null {
    const m = svg.getScreenCTM(); if (!m) return null;
    const pt = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(m.inverse());
    let mejor: string | null = null, dm = radio;
    for (const k of Object.keys(est)) { const g = E.grupos[k].px, d = Math.hypot(pt.x - g[0], pt.y - g[1]); if (d < dm) { dm = d; mejor = k; } }
    return mejor;
  }

  return {
    E, tl, est, lineas, alCerebro, cer, marcas, sitios, charlas, armado: ARMADO, modo: o.modo,
    enfocar, abrir, resaltar, mensaje, cerebroUso, despertar, marcarSitio, enPantalla, escala, estacionCercana, arrancarBucles, pararBucles,
    foco: () => foco, abierto: () => abierto,
    destruir() { pararBucles(); tl.kill(); gsap.killTweensOf(svg.querySelectorAll("g")); while (svg.firstChild) svg.removeChild(svg.firstChild); },
  };
}

/**
 * Pone la figura a vivir: modos (?captura=1 pausado; movimiento reducido armado y quieto; normal en vivo), puntero,
 * pausa fuera de pantalla y con la ventana oculta. Contrato de verificación: window.__piezas = { total, dur, seek(t), modo }.
 * Devuelve la función que lo suelta.
 */
export function vivirFigura(F: Figura, o: { escenario: HTMLElement; sinLlegada?: boolean; quieto?: boolean; bloqueado?: () => boolean }): () => void {
  const q = new URLSearchParams(window.location.search), captura = q.has("captura");
  const reducido = window.matchMedia("(prefers-reduced-motion: reduce)").matches, tl = F.tl, esc = o.escenario;
  window.__piezas = { total: F.E.piezas.length, grupos: Object.keys(F.E.grupos), dur: 10, tl, seek: (t: number) => { tl.seek(t, false); }, enfocar: F.enfocar, modo: captura ? "captura" : reducido ? "reducido" : "bucle" };
  const limpiar: (() => void)[] = [];
  if (captura) tl.seek(0, false);
  else if (reducido || o.quieto) tl.seek(F.armado, false);
  else if (F.modo === "demo") tl.repeat(-1).repeatDelay(0.6).play();
  else if (o.sinLlegada) { tl.seek(F.armado, false); F.arrancarBucles(); }
  else tl.tweenFromTo(0, F.armado, { onComplete: F.arrancarBucles });
  if (!captura) {
    let corriendo = true;
    const pausa = (si: boolean) => { if (si === !corriendo) return; corriendo = !si; gsap.globalTimeline[si ? "pause" : "resume"](); };
    const io = new IntersectionObserver((e) => pausa(!e[0].isIntersecting || document.hidden)); io.observe(esc);
    const vis = () => pausa(document.hidden); document.addEventListener("visibilitychange", vis);
    limpiar.push(() => { io.disconnect(); document.removeEventListener("visibilitychange", vis); gsap.globalTimeline.resume(); });
    const aire = esc.querySelector(".pi-aire"), suelo = esc.querySelector(".pi-capa:not(.pi-aire)");
    const qt = (el: Element | null, p: string) => (el ? gsap.quickTo(el, p, { duration: 0.6, ease: "power3" }) : null);
    const ax = qt(aire, "x"), ay = qt(aire, "y"), sx = qt(suelo, "x"), sy = qt(suelo, "y");
    const mover = (ev: PointerEvent) => {
      if (o.bloqueado?.()) return;
      F.enfocar(F.estacionCercana(ev, 120));
      if (!reducido && ax) { const r = esc.getBoundingClientRect(), nx = (ev.clientX - r.left) / r.width - 0.5, ny = (ev.clientY - r.top) / r.height - 0.5; ax(-nx * 12); ay!(-ny * 9); sx!(-nx * 4); sy!(-ny * 3); }
    };
    const salir = () => { if (o.bloqueado?.()) return; F.enfocar(null); if (ax) { ax(0); ay!(0); sx!(0); sy!(0); } };
    esc.addEventListener("pointermove", mover); esc.addEventListener("pointerleave", salir);
    limpiar.push(() => { esc.removeEventListener("pointermove", mover); esc.removeEventListener("pointerleave", salir); });
  }
  return () => { limpiar.forEach((f) => f()); F.destruir(); if (window.__piezas?.tl === tl) delete window.__piezas; };
}
