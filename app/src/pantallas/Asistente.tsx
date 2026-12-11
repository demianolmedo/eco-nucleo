/**
 * Asistente de instalación (DISENO 4.1): pantalla completa, sin barra lateral, una pregunta por paso. Arriba, el avance
 * como 9 puntos ("Paso n de 9" en ventana chica); abajo, "Atrás" y el botón principal. Cada paso completado se guarda en
 * el núcleo: cerrar la app y reabrirla vuelve al mismo paso con "Seguimos donde quedaste."
 */
import { useCallback, useEffect, useRef, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { EstadoAsistente, Instalacion, Motor, PlanPropuesto, Plantilla, PlantillaResumen, SesionMotor } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Dialogo } from "../componentes/Dialogo";
import { SelectorModo } from "../componentes/Marco";
import { irA } from "../rutas";
import { es, t } from "../textos/es";
import { agentesDeRubro, anterior, clavePrimero, conAtras, conNombres, momentoAnterior, PLANTILLAS, puedeContinuar, siguiente, tareasVivas, TOTAL, type AgenteBorrador, type Paso } from "./asistente/maquina";
import { OTRO } from "./asistente/Paso6Rubro";
import { Paso1Bienvenida } from "./asistente/Paso1Bienvenida";
import { Paso2Quien } from "./asistente/Paso2Quien";
import { Paso3Motor } from "./asistente/Paso3Motor";
import { Paso4Instalar } from "./asistente/Paso4Instalar";
import { Paso5Sesion } from "./asistente/Paso5Sesion";
import { Paso6Equipo } from "./asistente/Paso6Equipo";
import { Paso7Telegram } from "./asistente/Paso7Telegram";
import { Paso8Revision } from "./asistente/Paso8Revision";
import { Paso9Listo } from "./asistente/Paso9Listo";
import type { PropsPaso } from "./asistente/tipos";

const A = es.asistente;
const EN_CURSO = new Set(["descargando", "firma", "instalando"]);
const ERROR_INSTALAR = { "sin-internet": es.errores.sinInternet, firma: es.errores.firma, instalacion: es.errores.instalacion } as const;

interface ErrorPaso { texto: string; accion?: { texto: string; alHacer(): void } }

export function Asistente({ cliente }: { cliente: Cliente }) {
  const [e, setE] = useState<EstadoAsistente | null>(null);
  const [fallaCarga, setFallaCarga] = useState(false);
  const [retomar, setRetomar] = useState(false);
  const [agentes, setAgentes] = useState<AgenteBorrador[]>([]);
  const [motor, setMotor] = useState<Motor | null>(null);
  const [instalacion, setInstalacion] = useState<Instalacion | null>(null);
  const [sesion, setSesion] = useState<SesionMotor | null>(null);
  const [falla, setFalla] = useState<ErrorPaso | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [verClave, setVerClave] = useState(false);
  const [plan, setPlan] = useState<PlanPropuesto | null>(null);
  const [probado, setProbado] = useState(false);
  const [salir, setSalir] = useState(false);
  // fase 11b: plantillas por rubro
  const [plantillas, setPlantillas] = useState<PlantillaResumen[] | null | "error">(null);
  const [plantilla, setPlantilla] = useState<Plantilla | null>(null);
  const [porRubro, setPorRubro] = useState(false);
  const [respuestas, setRespuestas] = useState<Record<string, string>>({});
  const [encendidas, setEncendidas] = useState<string[]>([]);
  const titulo = useRef<HTMLHeadingElement>(null);
  const ultimoPedido = useRef(0);
  const guardarResp = useRef<ReturnType<typeof setTimeout>>(undefined);

  const cargar = useCallback(async () => {
    setFallaCarga(false);
    try {
      const [x, ms, s] = await Promise.all([cliente.asistente(), cliente.motores().catch(() => []), cliente.sesionMotor().catch(() => null)]);
      setE(x); setRetomar(x.paso > 1 && !x.hecho);
      setAgentes(x.agentes.length ? x.agentes.map((a) => ({ nombre_visible: a.nombre_visible, que_hace: a.que_hace, ...(a.clave ? { clave: a.clave } : {}) })) : PLANTILLAS[x.plantilla].map((a) => ({ ...a })));
      setMotor(ms.find((m) => m.id === "claude") ?? null);
      setSesion(s);
      setRespuestas(x.respuestas ?? {}); setEncendidas(x.tareas ?? []); setPorRubro(!!x.rubro);
      if (x.rubro) cliente.plantilla(x.rubro).then(setPlantilla).catch(() => setPlantilla(null));
      if (x.paso === 4) setInstalacion(await cliente.instalacion());
    } catch { setFallaCarga(true); }
  }, [cliente]);
  useEffect(() => { void cargar(); }, [cargar]);

  const error = useCallback((texto: string | null, accion?: ErrorPaso["accion"]) => setFalla(texto ? { texto, accion } : null), []);

  /** Guarda un cambio en el núcleo. Con {} solo vuelve a leer el estado (por ejemplo, después de validar un bot). */
  const cambiar = useCallback((c: Partial<EstadoAsistente>) => {
    setE((v) => (v ? { ...v, ...c } : v));
    const { bots: _b, hecho: _h, raiz: _r, memoria_gb: _g, recomendado: _m, despiertos_max: dm, ...resto } = c;
    const guardable = dm ? { ...resto, despiertos_max: dm } : resto;
    const pedido = Object.keys(guardable).length ? cliente.guardarAsistente(guardable) : cliente.asistente();
    const n = ++ultimoPedido.current;
    // solo vale la respuesta del último pedido: una respuesta vieja (del paso anterior) volvería a montar el paso y borraría lo que se está escribiendo
    pedido.then((x) => { if (n === ultimoPedido.current) setE(x); }).catch(() => error(es.errores.guardar, { texto: es.errores.reintentar, alHacer: () => cambiar(c) }));
  }, [cliente, error]);

  const ir = useCallback((n: Paso, extra: Partial<EstadoAsistente> = {}) => {
    setFalla(null); setRetomar(false); setVerClave(false);
    cambiar({ ...extra, paso: n });
    requestAnimationFrame(() => titulo.current?.focus({ preventScroll: true }));
  }, [cambiar]);

  // ---------- paso 4: instalar el motor y seguir su avance ----------
  const instalar = useCallback(async () => {
    setFalla(null);
    try { setInstalacion(await cliente.instalarMotor()); } catch { setFalla({ texto: es.errores.nucleo, accion: { texto: es.errores.reintentar, alHacer: () => void instalar() } }); }
  }, [cliente]);
  useEffect(() => {
    if (!instalacion || !(EN_CURSO.has(instalacion.etapa) || instalacion.en_la_isla)) return;   // NexOS: también mientras espera la isla
    const r = setInterval(() => { cliente.instalacion().then(setInstalacion).catch(() => {}); }, 300);
    return () => clearInterval(r);
  }, [instalacion, cliente]);
  useEffect(() => {
    if (e?.paso !== 4 || !instalacion) return;
    if (instalacion.etapa === "error" && instalacion.error) setFalla({ texto: ERROR_INSTALAR[instalacion.error], accion: { texto: es.errores.reintentar, alHacer: () => void instalar() } });
    if (instalacion.etapa === "listo") {
      cliente.motores().then((ms) => setMotor(ms.find((m) => m.id === "claude") ?? null)).catch(() => {});
      const r = setTimeout(() => ir(5), 700); // los tres renglones tildados se alcanzan a ver
      return () => clearTimeout(r);
    }
  }, [e?.paso, instalacion, instalar, ir, cliente]);

  // ---------- paso 6: las plantillas por rubro se piden al núcleo (fase 11b) ----------
  const cargarPlantillas = useCallback(() => { setPlantillas(null); cliente.plantillas().then(setPlantillas).catch(() => setPlantillas("error")); }, [cliente]);
  useEffect(() => { if (e?.paso === 6 && plantillas === null) cargarPlantillas(); }, [e?.paso, plantillas, cargarPlantillas]);
  const elegirRubro = useCallback((id: string) => {
    if (id === OTRO) { // "Otro rubro" lleva a "Equipo chico"
      setPorRubro(false); setPlantilla(null);
      cambiar({ rubro: "", plantilla: "chico" }); setAgentes(PLANTILLAS.chico.map((a) => ({ ...a })));
      return;
    }
    cambiar({ rubro: id });
    cliente.plantilla(id).then((p) => { setPlantilla(p); setAgentes(agentesDeRubro(p)); setEncendidas(p.tareas.filter((x) => x.encendida).map((x) => x.clave)); setRespuestas({}); })
      .catch(() => setFalla({ texto: es.asistente.rubro.errorCarga, accion: { texto: es.errores.reintentar, alHacer: () => elegirRubro(id) } }));
  }, [cambiar, cliente]);

  // ---------- paso 5: con la sesión iniciada, sigue solo ----------
  useEffect(() => {
    if (e?.paso === 5 && sesion && sesion.sesion !== "sin-sesion" && !sesion.esperando) { const r = setTimeout(() => ir(6), 700); return () => clearTimeout(r); }
  }, [e?.paso, sesion, ir]);

  if (fallaCarga) {
    return <div className="asistente"><main className="asistente-centro"><div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{es.errores.nucleo}</p><Boton chico onClick={() => void cargar()}>{es.errores.reintentar}</Boton></div></main></div>;
  }
  if (!e) return <div className="asistente" aria-busy="true" />;

  const paso = e.paso as Paso;
  const M = A.rubro.momentos;
  const momento = paso === 6 && plantilla && e.momento_6 !== "elegir" ? e.momento_6 : paso === 6 && porRubro ? "elegir" : null;
  const p = momento ? { ...M[momento], accion: M[momento].accion } : A.pasos[paso - 1];
  const negocioOk = !plantilla?.preguntas.some((q) => q.obligatoria && !(respuestas[q.clave] ?? "").trim());
  const ctx = { estado: e, instalacion, sesion, agentes };
  const props: PropsPaso = { e, cliente, cambiar, agentes, setAgentes, motor, instalacion, sesion, setSesion, error };
  const propsRubro = { plantillas, plantilla, porRubro, alPorRubro: (si: boolean) => { setPorRubro(si); if (!si) setPlantilla(null); }, alElegirRubro: elegirRubro,
    alReintentar: cargarPlantillas, respuestas, encendidas, setEncendidas,
    // las respuestas se guardan mientras se escriben (con espera), así cerrar la app en las preguntas y reabrir las conserva
    setRespuestas: (r: Record<string, string>) => { setRespuestas(r); clearTimeout(guardarResp.current); guardarResp.current = setTimeout(() => cambiar({ respuestas: r }), 400); } };

  async function principal() {
    switch (paso) {
      case 3:
        if (motor?.instalado && motor.firma_ok) { setInstalacion({ etapa: "listo", error: null, version: motor.version }); ir(4); }
        else { ir(4); setInstalacion({ etapa: "descargando", error: null, version: null }); void instalar(); }
        return;
      case 5:
        if (clavePrimero(e!)) { setVerClave(true); requestAnimationFrame(() => document.querySelector<HTMLInputElement>("[data-foco-clave]")?.focus()); return; }
        return abrirNavegador();
      case 6: {
        if (momento === "elegir") return cambiar({ momento_6: "preguntas", agentes: conNombres(agentes), tareas: encendidas, plantilla: "chico" });
        if (momento === "preguntas") return cambiar({ momento_6: "equipo", respuestas });
        const ags = conNombres(agentes);
        return ir(7, plantilla && e!.rubro ? { agentes: ags, tareas: tareasVivas(plantilla, agentes, encendidas) } : { agentes: ags, rubro: "" });
      }
      case 8:
        if (!plan) return;
        setOcupado(true);
        try { await cliente.aprobar(plan.plan.huella); ir(9); }
        catch { setFalla({ texto: es.errores.guardar, accion: { texto: es.errores.reintentar, alHacer: () => void principal() } }); }
        finally { setOcupado(false); }
        return;
      case 9: return irA("equipo");
      case 2: return ir(3, { quien_contestado: true });
      default: return ir(siguiente(paso));
    }
  }
  async function abrirNavegador() {
    setFalla(null);
    try { setSesion(await cliente.iniciarSesion()); }
    catch { setFalla({ texto: es.errores.sesion, accion: { texto: es.errores.abrirDeNuevo, alHacer: () => void abrirNavegador() } }); }
  }
  function secundario() {
    if (paso === 5) {
      if (clavePrimero(e!)) return abrirNavegador();
      setVerClave(true); requestAnimationFrame(() => document.querySelector<HTMLInputElement>("[data-foco-clave]")?.focus());
    }
    if (paso === 7) ir(8);
    if (paso === 6 && momento === "preguntas") { setRespuestas({}); cambiar({ momento_6: "equipo", respuestas: {} }); }
  }
  function atras() {
    const m = paso === 6 && plantilla ? momentoAnterior(e!.momento_6) : null;
    if (m) { setFalla(null); cambiar({ momento_6: m }); requestAnimationFrame(() => titulo.current?.focus({ preventScroll: true })); }
    else ir(anterior(paso));
  }

  // textos de los botones de abajo: los de DISENO 4.1 (paso 5: "Abrir navegador / Usar una clave"; paso 7: "Conectar / Ahora no")
  const sesionLista = !!sesion && sesion.sesion !== "sin-sesion";
  const textoPrincipal = paso === 5 ? (clavePrimero(e) ? A.usarClave : p.accion) : p.accion;
  const textoSecundario = paso === 5 ? (clavePrimero(e) ? p.accion : A.usarClave) : paso === 7 ? A.paso7.ahoraNo : momento === "preguntas" ? A.rubro.saltar : null;
  const conPrincipal = paso !== 4 && !(paso === 5 && sesionLista);
  const habilitado = paso === 5 ? true : paso === 7 ? e.bots.some((b) => b.dueno) : paso === 8 ? !!plan : paso === 9 ? probado
    : momento === "elegir" ? !!e.rubro && !!plantilla : momento === "preguntas" ? negocioOk : puedeContinuar(paso, ctx);

  return (
    <div className="asistente" data-paso={paso}>
      <div className="asistente-arriba">
        <span className="avance" role="img" aria-label={t(A.avance, { n: paso })}>
          {A.pasos.map((_, i) => <i key={i} className={i + 1 < paso ? "hecho" : i + 1 === paso ? "actual" : undefined} />)}
        </span>
        <span className="avance-texto" aria-hidden="true">{t(A.avance, { n: paso })}</span>
        <SelectorModo />
        {paso !== TOTAL && <Boton variante="fantasma" onClick={() => setSalir(true)}>{A.salir.salir}</Boton>}
      </div>
      <main className="asistente-centro" aria-live="polite">
        <div className="paso" key={paso + (momento ?? "")} data-momento={momento ?? undefined}>
          <header>
            <h1 id="titulo-pantalla" tabIndex={-1} ref={titulo}>{p.titular}</h1>
            <p>{p.apoyo}</p>
          </header>
          {falla && (
            <div className="aviso-error" role="alert">
              <i className="punto" aria-hidden="true" /><p>{falla.texto}</p>
              {falla.accion && <Boton chico onClick={falla.accion.alHacer}>{falla.accion.texto}</Boton>}
            </div>
          )}
          {retomar && <p className="nota" role="status"><i className="punto azul" aria-hidden="true" />{A.retomar}</p>}
          {paso === 1 && <Paso1Bienvenida {...props} />}
          {paso === 2 && <Paso2Quien {...props} />}
          {paso === 3 && <Paso3Motor {...props} />}
          {paso === 4 && <Paso4Instalar {...props} />}
          {paso === 5 && <Paso5Sesion {...props} verClave={verClave} />}
          {paso === 6 && <Paso6Equipo {...props} {...propsRubro} />}
          {paso === 7 && <Paso7Telegram {...props} />}
          {paso === 8 && <Paso8Revision {...props} alPlan={setPlan} />}
          {paso === 9 && <Paso9Listo {...props} alProbar={setProbado} alDeshecho={() => { setProbado(false); void cargar(); }} />}
        </div>
      </main>
      <div className="asistente-abajo">
        {conAtras(paso) ? <Boton variante="fantasma" onClick={atras}>{A.atras}</Boton> : <span />}
        <span className="separa" />
        {textoSecundario && !(paso === 5 && sesionLista) && <Boton onClick={secundario}>{textoSecundario}</Boton>}
        {conPrincipal && <Boton variante="principal" data-principal disabled={!habilitado} ocupado={ocupado} onClick={() => void principal()}>{textoPrincipal}</Boton>}
      </div>
      <Dialogo abierto={salir} texto={A.salir.pregunta} si={A.salir.salir} no={A.salir.seguir} alCancelar={() => setSalir(false)}
        alAceptar={() => { setSalir(false); window.close(); }} />
    </div>
  );
}
