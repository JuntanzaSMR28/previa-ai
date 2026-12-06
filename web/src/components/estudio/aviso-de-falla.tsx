import { TriangleAlert } from "lucide-react";
import { explicarFalla, type Falla, type Tarea } from "@/lib/previa/fallas";

type AvisoDeFallaProps = {
  titulo: string;
  falla: Falla;
  tarea: Tarea;
  /** `negro`: dentro del bloque del estratega; `coral`: sobre el papel. */
  tono: "negro" | "coral";
};

/**
 * Una falla contada en inglés de agencia, según su código, con el texto del motor aparte y
 * plegado: le sirve a quien opera el motor (en su idioma, con sus saltos de línea), no al director.
 */
export function AvisoDeFalla({ titulo, falla, tarea, tono }: AvisoDeFallaProps) {
  const { mensaje, detalle } = explicarFalla(falla, tarea);
  return (
    <div
      role="alert"
      className={`flex items-start gap-2 border-2 p-3 text-sm ${tono === "negro" ? "border-coral" : "border-tinta bg-coral sombra-dura-sm"}`}
    >
      <TriangleAlert className={`mt-0.5 size-4 shrink-0 ${tono === "negro" ? "text-coral" : ""}`} aria-hidden />
      <div className="min-w-0 space-y-1">
        <p>
          <span className="font-bold uppercase">{titulo} </span>
          {mensaje}
        </p>
        {detalle && (
          <details>
            <summary className="rotulo cursor-pointer py-1">Detalle técnico</summary>
            <p lang="es" className="mt-1 break-words whitespace-pre-line">
              {detalle}
            </p>
          </details>
        )}
      </div>
    </div>
  );
}
