/**
 * Núcleo de mentira del asistente de instalación (fase 5). Imita las rutas de API.md 4, 13 y 18:
 * el estado del asistente, instalar el motor (con red caída o firma inválida), el inicio de sesión, el alta de bots de
 * Telegram y el plan del equipo. El estado se guarda en el navegador para que "cerrar y reabrir" retome el paso, igual
 * que el núcleo lo guarda en registro/asistente.json.
 *
 * Banderas de la URL (solo en el doble):
 *   ?asistente        abre el asistente sin terminar (si no, el equipo ya está instalado)
 *   ?motor_instalado  el motor ya está en la máquina
 *   ?falla_red        el primer intento de instalar da "sin internet"; el reintento anda
 *   ?firma_mala       el instalador entrega un binario con firma inválida: siempre se rechaza
 *   ?sin_mensaje      el bot todavía no recibió el "hola" del dueño
 *   ?prueba_falla     la prueba de instalación final encuentra una falla
 *   ?plantillas_falla las plantillas por rubro no cargan (la tarjeta "Por rubro" queda apagada)
 *   ?memoria=N        la máquina tiene N GB (16 si no se dice): recomienda cuántos agentes trabajan a la vez
 */
import type { EstadoAsistente, Instalacion, Plantilla, SesionMotor } from "./esquemas";
// las 7 plantillas por rubro son las mismas del núcleo (un solo origen: nucleo/plantillas/equipos/rubros/)
import inmobiliaria from "../../../nucleo/plantillas/equipos/rubros/inmobiliaria.json";
import clinica from "../../../nucleo/plantillas/equipos/rubros/clinica.json";
import comercio from "../../../nucleo/plantillas/equipos/rubros/comercio.json";
import servicios from "../../../nucleo/plantillas/equipos/rubros/servicios.json";
import educacion from "../../../nucleo/plantillas/equipos/rubros/educacion.json";
import logistica from "../../../nucleo/plantillas/equipos/rubros/logistica.json";
import hospedaje from "../../../nucleo/plantillas/equipos/rubros/hospedaje.json";

const RUBROS = [inmobiliaria, clinica, comercio, servicios, educacion, logistica, hospedaje] as unknown as Plantilla[];

const CLAVE = "doble-asistente";
const LLAVE_BOT = /^\d{6,12}:[A-Za-z0-9_-]{30,50}$/;

export interface BanderasAsistente { deshacerConflicto?: boolean; plantillasFalla?: boolean; memoriaGb?: number; asistente?: boolean; motorInstalado?: boolean; fallaRed?: boolean; firmaMala?: boolean; sinMensaje?: boolean; pruebaFalla?: boolean }

function inicial(b: BanderasAsistente): EstadoAsistente & { instalado: boolean } {
  return { paso: 1, quien: "yo", motor: "claude", plantilla: "chico", agentes: [], bots: [], aviso_visto: false, hecho: !b.asistente, raiz: "~/Equipo", instalado: !!b.motorInstalado,
    rubro: "", respuestas: {}, tareas: [], momento_6: "elegir", recorrido_visto: false, quien_contestado: false };
}

function huella(s: string) { let h = 0x811c9dc5; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16).padStart(8, "0"); }

export function crearDobleAsistente(b: BanderasAsistente) {
  let e = inicial(b);
  try { const g = localStorage.getItem(CLAVE); if (g && b.asistente) e = { ...e, ...JSON.parse(g) }; } catch { /* sin almacenamiento: empieza de cero */ }
  const guardar = () => { try { localStorage.setItem(CLAVE, JSON.stringify(e)); } catch { /* sin almacenamiento */ } };
  let inst: Instalacion = { etapa: e.instalado ? "listo" : "quieto", error: null, version: e.instalado ? "2.1.329" : null };
  let intentos = 0;
  let sesion: SesionMotor = { sesion: "sin-sesion", esperando: false, error: false };
  let planHuella = "", aprobado = false;
  const relojes: ReturnType<typeof setTimeout>[] = [];
  const gb = b.memoriaGb && b.memoriaGb > 0 ? Math.floor(b.memoriaGb) : 16;
  const recomendado = gb >= 32 ? 8 : gb >= 16 ? 4 : gb >= 8 ? 2 : 1;   // como asistente.recomendar del núcleo
  const publico = (): EstadoAsistente => { const { instalado: _i, ...r } = e; return { ...r, memoria_gb: gb, recomendado }; };

  return {
    estado: () => publico(),
    guardar(c: Partial<EstadoAsistente>) {
      e = { ...e, ...c };
      // quitar un agente quita su bot
      e.bots = e.bots.filter((x) => e.agentes.some((a) => a.nombre === x.agente));
      guardar(); return publico();
    },
    motor: () => ({ id: "claude" as const, instalado: inst.etapa === "listo", version: inst.etapa === "listo" ? "2.1.329 (Claude Code)" : null, ruta: inst.etapa === "listo" ? "~/.local/bin/claude" : null, firma_ok: inst.etapa === "listo", sesion: sesion.sesion }),
    instalar() {
      intentos++;
      relojes.forEach(clearTimeout); relojes.length = 0;
      inst = { etapa: "descargando", error: null, version: "2.1.329" };
      relojes.push(setTimeout(() => {
        if (b.fallaRed && intentos === 1) { inst = { etapa: "error", error: "sin-internet", version: null }; return; }
        inst = { ...inst, etapa: "firma" };
        relojes.push(setTimeout(() => {
          if (b.firmaMala) { inst = { etapa: "error", error: "firma", version: null }; return; }
          inst = { ...inst, etapa: "instalando" };
          relojes.push(setTimeout(() => { inst = { ...inst, etapa: "listo" }; e.instalado = true; guardar(); }, 250));
        }, 350));
      }, 350));
      return { ...inst };
    },
    instalacion: () => ({ ...inst }),
    iniciarSesion() {
      sesion = { sesion: "sin-sesion", esperando: true, error: false };
      relojes.push(setTimeout(() => { sesion = { sesion: "suscripcion", esperando: false, error: false }; }, 700));
      return { ...sesion };
    },
    codigo(c: string) {
      if (!/^[A-Za-z0-9#_-]{6,200}$/.test(c) || c.startsWith("malo")) { sesion = { sesion: "sin-sesion", esperando: false, error: true }; throw new Error("422 código"); }
      sesion = { sesion: "suscripcion", esperando: false, error: false }; return { ...sesion };
    },
    sesionEstado: () => ({ ...sesion }),
    guardarClave() { sesion = { sesion: "clave", esperando: false, error: false }; return { guardada: true, huella: "a1b2c3d4" }; },
    validarBot(agente: string, valor: string) {
      if (!LLAVE_BOT.test(valor)) throw new Error("422 llave");
      const bot = { agente, usuario: agente.replace(/-/g, "_") + "_equipo_bot", huella: huella(valor), dueno: null };
      e.bots = [...e.bots.filter((x) => x.agente !== agente), bot]; guardar();
      return { agente, usuario: bot.usuario, huella: bot.huella };
    },
    detectar: (agente: string) => ({ encontrado: b.sinMensaje || !e.bots.some((x) => x.agente === agente) ? null : { id: 700000001, nombre: "Ana Prueba" } }),
    confirmar(agente: string, id: number) {
      const bot = e.bots.find((x) => x.agente === agente); if (!bot) throw new Error("404 sin bot");
      bot.dueno = { id, nombre: "Ana Prueba" }; guardar(); return { ok: true };
    },
    planEquipo() {
      const ags = e.agentes.filter((a) => a.nombre_visible.trim());
      planHuella = huella(JSON.stringify(ags) + JSON.stringify(e.bots));
      const texto = [
        `crear ${e.raiz}/`,
        ...ags.map((a) => `  agentes/${a.nombre}/  (${a.nombre_visible}: ${a.que_hace || "sin descripción"})`),
        "  cerebro/",
        ...e.bots.filter((x) => x.dueno).map((x) => `canal de Telegram de ${x.agente}: solo el identificador ${x.dueno!.id}`),
        "arranque automático al iniciar sesión: sí",
      ].join("\n");
      return { propuesta: "asistente-" + planHuella.slice(0, 8), plan: { huella: planHuella, acciones: ags.map((a) => ({ crear: a.nombre })), texto } };
    },
    plantillas() { if (b.plantillasFalla) throw new Error("500 plantillas"); return RUBROS.map((p) => ({ id: p.id, nombre: p.nombre, resumen: p.resumen })); },
    plantilla(id: string) { if (b.plantillasFalla) throw new Error("500 plantillas"); const p = RUBROS.find((x) => x.id === id); if (!p) throw new Error("404"); return p; },
    esSuHuella: (h: string) => !!planHuella && h === planHuella,
    aprobar() { aprobado = true; return { ok: true }; },
    aprobado: () => aprobado,
    aplicar() { aprobado = false;
      e.hecho = true; e.paso = 9; guardar(); return { ok: true, aplicado: true }; },
    /** "Deshacer todo" del primer plan: el equipo se va y vuelve el asistente, en el paso 8. */
    deshacerTodo() { e.hecho = false; e.paso = 8; guardar(); return { deshecho: true, salida: ["sin equipo otra vez: vuelve el asistente"] }; },
    probar: () => (b.pruebaFalla ? { ok: false, fallas: ["El coordinador no arrancó. Lo estamos levantando."] } : { ok: true, fallas: [] }),
  };
}
export type DobleAsistente = ReturnType<typeof crearDobleAsistente>;
