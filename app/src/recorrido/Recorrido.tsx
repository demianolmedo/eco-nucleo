/**
 * Recorrido de prueba (fase 11b, DISENO 4.1): pantalla completa con el mismo Mapa de la fase 6, movido por un guion.
 * No usa el núcleo, el motor, ningún modelo ni la red: no recibe el cliente de la API (no puede llamarlo).
 * Contrato: window.__recorrido = { dur, seek(t), pausa(), seguir() }; en captura (?captura=1), window.__piezas también
 * maneja el guion entero (verificar.py). Un solo mapa montado: al salir se destruye (R6).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Boton } from "../componentes/Boton";
import { Mapa } from "../mapa/Mapa";
import type { Figura } from "../mapa/figura";
import { es, t } from "../textos/es";
import { armarGuion, DUR, EQUIPO, ESCENAS, escenaEn, estadosEn, TARJETA } from "./guion";
import "./recorrido.css";

const R = es.asistente.recorrido;
declare global { interface Window { __recorrido?: { dur: number; seek(t: number): void; pausa(): void; seguir(): void } } }

function temaActual(): "claro" | "oscuro" {
  const m = document.documentElement.getAttribute("data-modo");
  if (m === "claro" || m === "oscuro") return m;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro";
}

/** `contestado`: si la persona ya contestó el paso 2 ("Saltar" y "Armar el mío" llevan al 3; si no, al 2). */
export function Recorrido({ contestado, alSalir, captura = false }: { contestado: boolean; alSalir(paso: 1 | 2 | 3): void; captura?: boolean }) {
  /* eslint-disable @typescript-eslint/no-explicit-any */
  const tl = useRef<any>(null);
  const [seg, setSeg] = useState(0);
  const [pausado, setPausado] = useState(false);
  const [terminado, setTerminado] = useState(false);
  const [reducido] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [cuadro, setCuadro] = useState(0);   // movimiento reducido: la escena que se muestra quieta
  const [tema] = useState(temaActual);
  const cierre = useRef<HTMLHeadingElement>(null);

  const alFigura = useCallback((F: Figura | null) => {
    tl.current?.kill(); tl.current = null;
    if (!F) return;
    const g = armarGuion(F);
    tl.current = g;
    g.eventCallback("onUpdate", () => setSeg(g.time()));
    g.eventCallback("onComplete", () => { if (!captura) setTerminado(true); });
    window.__recorrido = { dur: DUR, seek: (s: number) => { g.seek(s, false); setSeg(s); }, pausa: () => { g.pause(); setPausado(true); }, seguir: () => { g.play(); setPausado(false); } };
    if (captura) {
      // verificar.py: el guion entero como línea de tiempo de la figura (piezas del mapa, 120 s)
      // flushSync: la leyenda y la tarjeta quedan pintadas antes de que la captura saque la foto
      window.__piezas = { ...(window.__piezas ?? {}), total: F.E.piezas.length, grupos: Object.keys(F.E.grupos), dur: DUR, tl: g, seek: (s: number) => { g.seek(s, false); flushSync(() => setSeg(s)); }, modo: "captura" };
      g.seek(0, false);
    } else if (reducido) g.seek(ESCENAS[0].quieto, false);
    else g.play(0);
  }, [captura, reducido]);

  useEffect(() => () => { tl.current?.kill(); tl.current = null; delete window.__recorrido; }, []);

  const destino: 2 | 3 = contestado ? 3 : 2;
  const pausar = useCallback(() => {
    const g = tl.current; if (!g || terminado || reducido) return;
    if (g.paused()) { g.play(); setPausado(false); } else { g.pause(); setPausado(true); }
  }, [terminado, reducido]);
  useEffect(() => {
    if (captura) return;
    const tecla = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") { ev.preventDefault(); alSalir(1); }
      else if (ev.key === " " && !(ev.target as HTMLElement).closest("button, input, select, textarea")) { ev.preventDefault(); pausar(); }
    };
    document.addEventListener("keydown", tecla);
    return () => document.removeEventListener("keydown", tecla);
  }, [alSalir, pausar, captura]);
  useEffect(() => { if (terminado) cierre.current?.focus(); }, [terminado]);

  const irCuadro = (i: number) => {
    if (i >= ESCENAS.length) { setTerminado(true); return; }
    const k = Math.max(0, i); setCuadro(k); tl.current?.seek(ESCENAS[k].quieto, false); setSeg(ESCENAS[k].quieto);
  };
  const verDeNuevo = () => { setTerminado(false); setPausado(false); setCuadro(0); if (reducido) tl.current?.seek(ESCENAS[0].quieto, false); else tl.current?.play(0); };

  const escena = reducido ? ESCENAS[cuadro] : escenaEn(seg);
  const tarjeta = seg >= TARJETA.desde && seg < TARJETA.hasta;
  const aprobada = seg >= TARJETA.sola;

  return (
    <div className={"recorrido" + (terminado ? " terminado" : "")} data-escena={escena.n}>
      <header className="recorrido-arriba">
        <span className="recorrido-marca">{R.marca}</span>
        <span className="avance" role="img" aria-label={t(R.escena, { n: escena.n })}>
          {ESCENAS.map((e) => <i key={e.n} className={e.n < escena.n || terminado ? "hecho" : e.n === escena.n ? "actual" : undefined} />)}
        </span>
        {!terminado && <Boton variante="fantasma" onClick={() => alSalir(destino)}>{R.saltar}</Boton>}
      </header>

      <div className="recorrido-escenario">
        <div className="recorrido-mapa" aria-hidden="true">
          <Mapa agentes={EQUIPO} tema={tema} abierto={null} pestana="identidad" sitioBorrador={false} modo="app" guion alFigura={alFigura} alAbrir={() => {}}
            estadosRotulo={estadosEn(seg)} />
        </div>
        {tarjeta && !terminado && (
          <div className={"recorrido-tarjeta" + (aprobada ? " aprobada" : "")} role="group" aria-label={R.tarjeta}>
            <i className="punto aviso" aria-hidden="true" />
            <span>{R.tarjeta}</span>
            <Boton chico variante="principal" disabled={aprobada} onClick={() => window.__recorrido?.seek(TARJETA.sola)}>{R.aprobar}</Boton>
          </div>
        )}
      </div>

      {!terminado ? (
        <footer className="recorrido-abajo">
          <p className="recorrido-leyenda" aria-live="polite">{R.leyendas[escena.n - 1]}</p>
          <div className="recorrido-controles">
            {reducido ? (
              <>
                <Boton onClick={() => irCuadro(cuadro - 1)} disabled={cuadro === 0}>{R.anterior}</Boton>
                <span className="avance-texto">{t(R.escena, { n: escena.n })}</span>
                <Boton variante="principal" onClick={() => irCuadro(cuadro + 1)}>{R.siguiente}</Boton>
              </>
            ) : (
              <Boton onClick={pausar} aria-pressed={pausado}>{pausado ? R.seguir : R.pausa}</Boton>
            )}
          </div>
        </footer>
      ) : (
        <section className="recorrido-cierre" aria-live="polite">
          <h1 tabIndex={-1} ref={cierre}>{R.cierre.titular}</h1>
          <p>{R.cierre.apoyo}</p>
          <div className="botonera">
            <Boton onClick={verDeNuevo}>{R.verDeNuevo}</Boton>
            <Boton variante="principal" onClick={() => alSalir(destino)}>{R.armar}</Boton>
          </div>
        </section>
      )}
    </div>
  );
}
