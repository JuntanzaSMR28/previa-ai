import { LO_QUE_HIZO, lugarDe, type Voz } from "@/lib/previa/voces";
import { Avatar } from "./avatar";
import { IconoDeConsecuencia } from "./icono-de-consecuencia";

type CartaProps = {
  voz: Voz;
  /** Su lugar en la lista, para que las cartas entren una detrás de otra. */
  indice: number;
  alAbrir: (nombre: string) => void;
};

/**
 * La carta de identidad: quién es, qué hizo y su cita en primera persona. El borde y el halo
 * llevan el color de su estado, y toda la carta abre su expediente (el botón del nombre se
 * estira sobre ella, así el lector de pantalla oye un solo control con el nombre).
 */
export function Carta({ voz, indice, alAbrir }: CartaProps) {
  const { persona, reaccion, estado } = voz;
  const datos = [persona.edad !== null ? `${persona.edad} años` : null, lugarDe(persona)]
    .filter(Boolean)
    .join(" · ");

  // El color del anillo de foco va fijo (outline-estado) y solo el grosor depende del foco: si el color
  // también dependiera, la transición lo haría arrancar desde el blanco del texto.
  return (
    <article
      data-estado={estado ?? undefined}
      style={{ animationDelay: `${indice * 80}ms` }}
      className="relative rounded-2xl border border-estado/25 bg-[linear-gradient(135deg,color-mix(in_oklab,var(--estado)_9%,transparent),transparent_55%)] p-3 shadow-[0_0_32px_-16px_var(--estado)] outline-estado transition duration-300 hover:-translate-y-0.5 hover:border-estado/55 hover:shadow-[0_0_36px_-10px_var(--estado)] has-[button:focus-visible]:outline-2 has-[button:focus-visible]:outline-offset-2 motion-safe:animate-entrar"
    >
      <div className="flex items-center gap-3">
        <Avatar nombre={persona.nombre} estado={estado} />
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-2">
            <h3 className="truncate text-sm font-medium text-tinta">
              <button
                type="button"
                aria-haspopup="dialog"
                onClick={() => alAbrir(persona.nombre)}
                className="cursor-pointer text-left outline-none after:absolute after:inset-0 after:rounded-2xl"
              >
                {persona.nombre}
                <span className="sr-only">: ver su expediente</span>
              </button>
            </h3>
            <span className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-estado-texto">
              {reaccion ? (
                <IconoDeConsecuencia consecuencia={reaccion.consecuencia} className="size-3" />
              ) : (
                <span aria-hidden className="size-1.5 rounded-full bg-estado" />
              )}
              {reaccion ? LO_QUE_HIZO[reaccion.consecuencia] : "Sin simular"}
            </span>
          </div>
          <p className="truncate text-xs text-tinta-suave">{datos}</p>
        </div>
      </div>
      {reaccion ? (
        <blockquote className="mt-2 line-clamp-2 font-editorial text-[15px] leading-[1.3] text-tinta/85 italic">
          “{reaccion.testimonio}”
        </blockquote>
      ) : (
        <p className="mt-2 text-xs text-tinta-suave">No se pudo simular. El motivo está en su expediente.</p>
      )}
    </article>
  );
}
