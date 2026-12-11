import { Bot, Briefcase, Calculator, Calendar, Headphones, Megaphone, Package, PenTool, Scale, ShieldCheck, Truck, Users, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { Campo } from "../../componentes/Campo";
import { es, t } from "../../textos/es";
import type { PropsPestana } from "./comun";

const FIGURAS: LucideIcon[] = [Bot, Briefcase, Calculator, Calendar, Headphones, Megaphone, Package, PenTool, Scale, ShieldCheck, Truck, Users];
export function FiguraAgente({ foto }: { foto: string | null }) {
  const n = foto && /^figura-(\d+)$/.test(foto) ? Number(foto.slice(7)) : 0;
  const C = FIGURAS[(n || 1) - 1] ?? Bot;
  return <C size={24} strokeWidth={1.5} aria-hidden="true" />;
}
const TONOS = ["cercano", "formal", "directo", "otro"] as const;
const TIPOS_FOTO = ["image/png", "image/jpeg", "image/webp"];

/** Identidad: foto (12 figuras o una imagen de hasta 1 MB, que se guarda como archivo en la raíz del equipo), nombre, tono y saludo. */
export function Identidad({ ficha, cambiar }: PropsPestana) {
  const [errorFoto, setErrorFoto] = useState<string | null>(null);
  const id = ficha.identidad;
  return (
    <div className="grupo-campos">
      <Campo etiqueta={es.equipo.identidad.nombre} maxLength={40} value={id.nombre_visible} data-foco-inicial
        onChange={(e) => { const v = e.target.value; cambiar((b) => { b.identidad.nombre_visible = v; return b; }); }} />
      <div className="campo">
        <span className="etiqueta" id="et-foto">{es.equipo.identidad.foto}</span>
        <div className="figuras" role="radiogroup" aria-labelledby="et-foto">
          {FIGURAS.map((C, i) => (
            <button key={i} type="button" role="radio" aria-checked={id.foto === `figura-${i + 1}`} aria-label={t(es.extra.figura, { n: i + 1 })}
              onClick={() => cambiar((b) => { b.identidad.foto = `figura-${i + 1}`; return b; })}><C size={22} strokeWidth={1.5} aria-hidden="true" /></button>
          ))}
        </div>
        <label className="boton chico subir-foto">
          {es.equipo.identidad.cambiarFoto}
          <input type="file" accept="image/png,image/jpeg,image/webp" className="solo-lector" onChange={(e) => {
            const f = e.target.files?.[0]; if (!f) return;
            if (!TIPOS_FOTO.includes(f.type)) { setErrorFoto(es.extra.fotoTipo); return; }
            if (f.size > 1024 * 1024) { setErrorFoto(es.extra.fotoPesada); return; }
            setErrorFoto(null);
            // La imagen va como archivo a la raíz del equipo (nunca en base64 dentro del JSON): el núcleo la recibe aparte.
            cambiar((b) => { b.identidad.foto = "archivo"; return b; });
          }} />
        </label>
        {errorFoto && <span className="apoyo error-campo" role="alert">{errorFoto}</span>}
      </div>
      <div className="campo">
        <span className="etiqueta" id="et-tono">{es.equipo.identidad.tono}</span>
        <div className="opciones" role="radiogroup" aria-labelledby="et-tono">
          {TONOS.map((tn) => (
            <button key={tn} type="button" className="opcion" role="radio" aria-checked={id.tono === tn} data-tono={tn}
              onClick={() => cambiar((b) => { b.identidad.tono = tn; return b; })}>{es.equipo.identidad[tn]}</button>
          ))}
        </div>
      </div>
      <Campo etiqueta={es.equipo.identidad.presenta} multilinea maxLength={300} value={id.presentacion}
        onChange={(e) => { const v = (e.target as unknown as HTMLTextAreaElement).value; cambiar((b) => { b.identidad.presentacion = v; return b; }); }} />
      <div className="vista-previa">
        <span className="apoyo">{es.equipo.identidad.saluda}</span>
        <p className="burbuja">{id.presentacion}</p>
      </div>
    </div>
  );
}
