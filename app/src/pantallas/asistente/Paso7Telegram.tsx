/**
 * Paso 7: un bot por agente (E10). Tres pasos numerados: BotFather, pegar la llave (campo oculto) y escribirle hola.
 * La llave se valida con getMe en el núcleo y se guarda en credenciales/; a la ventana vuelve solo su huella. El dueño se
 * detecta con getUpdates ANTES de arrancar la sesión del agente y se confirma con "Sí, soy yo": su identificador numérico
 * entra a la lista de permitidos del canal. Lista corta de un formulario (los agentes que se están creando): no pagina.
 */
import { useEffect, useRef, useState } from "react";
import { Boton } from "../../componentes/Boton";
import { es, t } from "../../textos/es";
import type { PropsPaso } from "./tipos";

const BOTFATHER = "https://t.me/BotFather";
const FORMA_LLAVE = /^\d{6,12}:[A-Za-z0-9_-]{30,50}$/;

function BotAgente({ agente, visible, abierto, alAbrir, p }: { agente: string; visible: string; abierto: boolean; alAbrir(): void; p: PropsPaso }) {
  const T = es.asistente.paso7;
  const bot = p.e.bots.find((b) => b.agente === agente);
  const [llave, setLlave] = useState("");
  const [mala, setMala] = useState(false);
  const [encontrado, setEncontrado] = useState<{ id: number; nombre: string } | null>(null);
  const [buscando, setBuscando] = useState(false);
  const [sinMensaje, setSinMensaje] = useState(false);
  const vivo = useRef(true);
  useEffect(() => () => { vivo.current = false; }, []);

  async function buscar() {
    setBuscando(true); setSinMensaje(false);
    try {
      const r = await p.cliente.detectarDueno(agente);
      if (!vivo.current) return;
      setEncontrado(r.encontrado); setSinMensaje(!r.encontrado);
    } catch { p.error(es.errores.nucleo); }
    finally { if (vivo.current) setBuscando(false); }
  }
  // al pegar una llave con forma de llave, se valida sola (sin botón: DISENO 4.1 no lo trae)
  useEffect(() => {
    const v = llave.trim();
    if (!v) return;
    if (!FORMA_LLAVE.test(v)) { const r = setTimeout(() => setMala(true), 700); return () => clearTimeout(r); }
    const r = setTimeout(async () => {
      try {
        const ok = await p.cliente.validarBot(agente, v);
        setLlave(""); setMala(false);
        p.cambiar({}); // vuelve a leer el estado: trae la huella del bot
        void ok; void buscar();
      } catch { setMala(true); }
    }, 300);
    return () => clearTimeout(r);
  }, [llave]); // eslint-disable-line react-hooks/exhaustive-deps

  async function confirmar() {
    if (!encontrado) return;
    try { await p.cliente.confirmarDueno(agente, encontrado.id); setEncontrado(null); p.cambiar({}); }
    catch { p.error(es.errores.guardar); }
  }

  if (!abierto) {
    return (
      <div className="bot-agente" data-bot={agente}>
        <header><b>{visible}</b>{bot?.dueno ? <span className="estado"><i className="punto ok" aria-hidden="true" />{es.extra.conectado}</span> : <Boton chico onClick={alAbrir}>{es.asistente.pasos[6].accion}</Boton>}</header>
      </div>
    );
  }
  return (
    <div className="bot-agente" data-bot={agente}>
      <header><b>{visible}</b>{bot?.dueno && <span className="estado"><i className="punto ok" aria-hidden="true" />{es.extra.conectado}</span>}</header>
      {!bot?.dueno && (
        <ol className="numerados">
          <li><div><span>{T.botfather}</span><div><a className="boton chico" href={BOTFATHER} target="_blank" rel="noopener noreferrer">{T.abrirTelegram}</a></div></div></li>
          <li><div>
            <label htmlFor={"llave-" + agente}>{T.pegaLlave}</label>
            <input className="entrada mono" type="password" id={"llave-" + agente} autoComplete="off" spellCheck={false} maxLength={100} value={llave}
              aria-invalid={mala || undefined} aria-describedby={mala ? "llave-mala-" + agente : undefined} onChange={(ev) => { setLlave(ev.target.value); setMala(false); }} />
            {mala && <span className="apoyo error-campo" id={"llave-mala-" + agente} role="alert">{es.errores.telegram}</span>}
            {bot && !mala && <span className="apoyo mono">@{bot.usuario}</span>}
          </div></li>
          <li><div>
            <span>{T.escribile}</span>
            {encontrado ? (
              <div className="encontrado" role="status">
                <p>{t(T.encontrado, { nombre: encontrado.nombre })}</p>
                <Boton chico variante="principal" onClick={confirmar}>{T.siSoyYo}</Boton>
                <Boton chico onClick={() => { setEncontrado(null); setSinMensaje(true); }}>{T.noSoyYo}</Boton>
              </div>
            ) : bot && (sinMensaje || buscando) ? (
              <div className="botonera"><span className="apoyo" role="status">{es.errores.telegramSinMensaje}</span><Boton chico ocupado={buscando} onClick={buscar}>{es.errores.volverABuscar}</Boton></div>
            ) : null}
          </div></li>
        </ol>
      )}
    </div>
  );
}

export function Paso7Telegram(p: PropsPaso) {
  const [abierto, setAbierto] = useState(p.e.agentes[0]?.nombre ?? "");
  return (
    <div className="lista-bots">
      {p.e.agentes.map((a) => <BotAgente key={a.nombre} agente={a.nombre} visible={a.nombre_visible} abierto={abierto === a.nombre} alAbrir={() => setAbierto(a.nombre)} p={p} />)}
    </div>
  );
}
