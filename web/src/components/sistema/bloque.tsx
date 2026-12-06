import type { ReactNode } from "react";

type BloqueProps = {
  /** «01», «02»: el orden en que se llena el brief. */
  numero?: string;
  titulo: string;
  /** Aclaración corta junto al título: «Optional», «Required». */
  nota?: string;
  /** Un control al final del encabezado. */
  accion?: ReactNode;
  /** `negro` invierte el bloque: papel sobre tinta, para lo que habla el sistema (el estratega). */
  tono?: "papel" | "negro";
  className?: string;
  children: ReactNode;
};

/** Una sección del sistema: borde negro de 2px, sombra dura y encabezado técnico numerado. */
export function Bloque({ numero, titulo, nota, accion, tono = "papel", className = "", children }: BloqueProps) {
  const negro = tono === "negro";
  return (
    <section
      className={`border-2 border-tinta sombra-dura ${negro ? "sobre-negro bg-tinta text-papel" : "bg-papel text-tinta"} ${className}`}
    >
      <header
        className={`flex flex-wrap items-center gap-x-3 gap-y-2 border-b-2 px-4 py-3 ${negro ? "border-papel/25" : "border-tinta"}`}
      >
        {numero && (
          <span
            className={`rotulo inline-flex size-7 items-center justify-center border-2 ${negro ? "border-neon text-neon" : "border-tinta"}`}
          >
            {numero}
          </span>
        )}
        <h2 className="text-sm font-bold tracking-wide uppercase">{titulo}</h2>
        {nota && <span className={`rotulo ${negro ? "text-papel/70" : "text-tinta-tenue"}`}>{nota}</span>}
        {accion && <div className="ml-auto">{accion}</div>}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}
