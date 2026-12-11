import { useId, type InputHTMLAttributes } from "react";

interface Props extends Omit<InputHTMLAttributes<HTMLInputElement>, "id"> {
  etiqueta: string; apoyo?: string; error?: string | null; multilinea?: boolean;
}

/** Campo con etiqueta, línea de apoyo y error en una línea. El error se anuncia y marca aria-invalid. */
export function Campo({ etiqueta, apoyo, error, multilinea, className, ...resto }: Props) {
  const id = useId();
  const desc = [apoyo && id + "-a", error && id + "-e"].filter(Boolean).join(" ") || undefined;
  const comunes = { id, className: ["entrada", className].filter(Boolean).join(" "), "aria-invalid": error ? true : undefined, "aria-describedby": desc };
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      {multilinea
        ? <textarea {...comunes} maxLength={resto.maxLength} value={resto.value as string} onChange={resto.onChange as never} placeholder={resto.placeholder} />
        : <input {...comunes} {...resto} />}
      {apoyo && <span className="apoyo" id={id + "-a"}>{apoyo}</span>}
      {error && <span className="apoyo error-campo" id={id + "-e"} role="alert">{error}</span>}
    </div>
  );
}
