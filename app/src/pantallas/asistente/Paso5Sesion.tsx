/**
 * Paso 5: inicio de sesión con el flujo oficial. La app lo lanza (el núcleo corre `auth login` en la carpeta de la
 * cuenta) y espera a que `auth status` diga loggedIn. El motor ofrece siempre "Paste code here if prompted": por eso el
 * cuadro para pegar el código está siempre en el paso. Nunca hay un formulario propio de usuario y contraseña.
 * "Usar una clave" la manda directo a /v1/credenciales; el campo se vacía al guardar y la clave no vuelve.
 */
import { useEffect, useState } from "react";
import { Boton } from "../../componentes/Boton";
import { Campo } from "../../componentes/Campo";
import { es } from "../../textos/es";
import { mostrarAvisoCuenta } from "./maquina";
import type { PropsPaso } from "./tipos";

export function Paso5Sesion({ e, cliente, cambiar, sesion, setSesion, error, verClave }: PropsPaso & { verClave: boolean }) {
  const T = es.asistente.paso5;
  const [codigo, setCodigo] = useState("");
  const [clave, setClave] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [malaClave, setMalaClave] = useState(false);

  // mientras espera, consulta el estado de la sesión (el núcleo pregunta `auth status`)
  useEffect(() => {
    if (!sesion?.esperando) return;
    const r = setInterval(() => { cliente.sesionMotor().then((s) => { setSesion(s); if (s.error) error(es.errores.sesion); }).catch(() => {}); }, 600);
    return () => clearInterval(r);
  }, [sesion?.esperando, cliente, setSesion, error]);

  async function enviarCodigo() {
    setEnviando(true);
    try { setSesion(await cliente.pegarCodigo(codigo)); setCodigo(""); }
    catch { error(es.errores.sesion); }
    finally { setEnviando(false); }
  }
  async function guardarClave() {
    const v = clave.trim();
    if (v.length < 8) { setMalaClave(true); return; }
    setEnviando(true);
    try { await cliente.guardarCredencial({ tipo: "clave-anthropic", cuenta: "principal", valor: v }); setClave(""); setSesion({ sesion: "clave", esperando: false, error: false }); }
    catch { error(es.errores.guardar); }
    finally { setEnviando(false); }
  }

  return (
    <>
      {sesion?.esperando && <p className="nota" role="status"><span className="ocupado" aria-hidden="true" />{T.espera}</p>}
      {/* NexOS (login sin terminal): el panel corre el login en segundo plano; la persona abre el enlace oficial desde acá */}
      {sesion?.esperando && sesion.url && <p><a className="boton principal" href={sesion.url} target="_blank" rel="noopener noreferrer" data-enlace-sesion>{es.sesionPanel.abrir}</a></p>}
      {sesion?.esperando && sesion.codigo && <p>{es.sesionPanel.codigoUsuario} <b className="cifra mono">{sesion.codigo}</b></p>}
      {sesion && sesion.sesion !== "sin-sesion" && <p className="nota" role="status"><i className="punto ok" aria-hidden="true" />{es.extra.listo}</p>}
      <div className="fila-codigo">
        <Campo etiqueta={es.extra.pegaCodigo} className="mono" autoComplete="off" spellCheck={false} maxLength={200} value={codigo} onChange={(ev) => setCodigo(ev.target.value)} />
        <Boton onClick={enviarCodigo} disabled={codigo.trim().length < 6} ocupado={enviando && !!codigo}>{es.extra.enviarCodigo}</Boton>
      </div>
      {verClave && (
        <div className="campo-clave">
          <Campo etiqueta={T.pegaClave} apoyo={T.dondeClave} type="password" className="mono" autoComplete="off" spellCheck={false} maxLength={300}
            value={clave} error={malaClave ? es.errores.guardar : null} onChange={(ev) => { setClave(ev.target.value); setMalaClave(false); }} data-foco-clave />
          <div><Boton onClick={guardarClave} ocupado={enviando && !!clave}>{T.guardarClave}</Boton></div>
        </div>
      )}
      {mostrarAvisoCuenta(e) && (
        <div className="tarjeta aviso-cuenta" role="note">
          <p>{es.errores.avisoCuenta}</p>
          <div><Boton chico onClick={() => cambiar({ aviso_visto: true })}>{es.errores.entendido}</Boton></div>
        </div>
      )}
    </>
  );
}
