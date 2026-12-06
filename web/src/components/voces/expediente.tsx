"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import type { Canal, Etiquetas } from "@/lib/previa/tipos";
import { lugarDe, type Voz } from "@/lib/previa/voces";
import { Avatar } from "./avatar";
import { IconoDeConsecuencia } from "./icono-de-consecuencia";

type ExpedienteProps = {
  /** La persona abierta; `null` lo cierra. */
  voz: Voz | null;
  etiquetas: Etiquetas;
  canal: Canal;
  marca: string | null;
  alCerrar: () => void;
};

/**
 * El expediente de una persona, como panel lateral. Es un `<dialog>` modal: el navegador se
 * encarga del foco, de cerrar con Escape y de dejar inerte lo de atrás. Se cierra también con
 * la X o con un clic en el fondo; en todos los casos avisa con `alCerrar`.
 */
export function Expediente({ voz, etiquetas, canal, marca, alCerrar }: ExpedienteProps) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const idDelNombre = useId();

  useEffect(() => {
    const elemento = dialogo.current;
    if (!elemento) return;
    if (voz && !elemento.open) elemento.showModal();
    if (!voz && elemento.open) elemento.close();
  }, [voz]);

  return (
    <dialog
      ref={dialogo}
      aria-labelledby={idDelNombre}
      onClose={alCerrar}
      // El panel ocupa todo el alto y su contenido lo llena: un clic que cae en el diálogo
      // mismo solo puede venir del fondo oscuro (::backdrop).
      onClick={(evento) => {
        if (evento.target === evento.currentTarget) evento.currentTarget.close();
      }}
      className="fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-dvh w-full max-w-xl overflow-y-auto border-l border-white/10 bg-panel p-0 text-tinta shadow-2xl backdrop:bg-black/70 backdrop:backdrop-blur-[2px] backdrop:motion-safe:animate-aparecer motion-safe:animate-deslizar"
    >
      {voz && <Contenido voz={voz} etiquetas={etiquetas} canal={canal} marca={marca} idDelNombre={idDelNombre} />}
    </dialog>
  );
}

function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h3 className="font-mono text-[10px] tracking-[0.2em] text-tinta-tenue uppercase">{titulo}</h3>
      {children}
    </section>
  );
}

type ContenidoProps = Omit<ExpedienteProps, "voz" | "alCerrar"> & { voz: Voz; idDelNombre: string };

function Contenido({ voz, etiquetas, canal, marca, idDelNombre }: ContenidoProps) {
  const { persona, reaccion, estado, falla } = voz;
  const nombreDelCanal = etiquetas.canales[canal];
  const datos = [persona.edad !== null ? `${persona.edad} años` : null, lugarDe(persona)].filter(Boolean).join(" · ");

  return (
    <article data-estado={estado ?? undefined} className="flex min-h-full flex-col">
      <header className="sticky top-0 z-10 flex items-center border-b border-white/10 bg-panel/90 px-6 py-3 backdrop-blur">
        <span className="font-mono text-[10px] tracking-[0.2em] text-tinta-tenue uppercase">Expediente</span>
        {/* method="dialog": el botón cierra el diálogo sin JavaScript propio y dispara onClose. */}
        <form method="dialog" className="ml-auto">
          <button
            type="submit"
            aria-label="Cerrar expediente"
            className="-mr-2 inline-flex size-8 cursor-pointer items-center justify-center rounded-full text-tinta-suave transition hover:bg-white/5 hover:text-tinta focus-visible:outline-2 focus-visible:outline-white/40"
          >
            <X className="size-4" strokeWidth={1.5} aria-hidden />
          </button>
        </form>
      </header>

      <div className="space-y-9 px-6 pt-7 pb-12 text-[15px] leading-relaxed text-tinta/90">
        <div className="flex items-center gap-5">
          <Avatar nombre={persona.nombre} estado={estado} tamano="expediente" />
          <div className="min-w-0 space-y-1">
            <h2 id={idDelNombre} className="font-editorial text-4xl leading-none text-tinta italic">
              {persona.nombre}
            </h2>
            <p className="text-sm text-tinta-suave">{datos}</p>
            <p className="inline-flex items-center gap-1.5 text-xs font-medium text-estado-texto">
              {reaccion ? (
                <IconoDeConsecuencia consecuencia={reaccion.consecuencia} />
              ) : (
                <span aria-hidden className="size-2 rounded-full bg-estado" />
              )}
              {reaccion ? etiquetas.consecuencias[reaccion.consecuencia] : "No se pudo simular"}
            </p>
          </div>
        </div>

        {reaccion && (
          <blockquote className="border-l-2 border-estado/60 pl-5 font-editorial text-2xl leading-snug text-tinta italic">
            “{reaccion.testimonio}”
          </blockquote>
        )}

        <Seccion titulo="Su historia">
          <p>{persona.relato}</p>
          <p className="text-xs text-tinta-suave">{persona.contexto.entorno}</p>
        </Seccion>

        {marca && (
          <Seccion titulo={`Con ${marca}`}>
            <p>{persona.marca.detalle}</p>
          </Seccion>
        )}

        <Seccion titulo={`Cómo usa ${nombreDelCanal}`}>
          <p>{persona.canales[canal] ?? `No suele usar ${nombreDelCanal}.`}</p>
        </Seccion>

        {reaccion ? (
          <>
            <Seccion titulo="Lo que le pasó con la pieza">
              <dl className="space-y-3">
                <div>
                  <dt className="text-xs text-tinta-suave">Cómo le llegó</dt>
                  <dd>{reaccion.exposicion}</dd>
                </div>
                <div>
                  <dt className="text-xs text-tinta-suave">
                    {reaccion.se_detuvo ? "Por qué se detuvo" : "Por qué no se detuvo"}
                  </dt>
                  <dd>{reaccion.por_que}</dd>
                </div>
              </dl>
            </Seccion>

            <Seccion titulo="Las ocho preguntas">
              {reaccion.se_detuvo ? (
                <ol className="space-y-4">
                  {etiquetas.lectura.map(({ clave, pregunta }, indice) => (
                    <li key={clave} className="grid grid-cols-[1.75rem_1fr] gap-x-2">
                      <span aria-hidden className="pt-0.5 font-mono text-xs text-tinta-tenue">
                        {String(indice + 1).padStart(2, "0")}
                      </span>
                      <div>
                        <p className="text-xs text-tinta-suave">{pregunta}</p>
                        <p>{reaccion.lectura[clave]}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="text-tinta-suave">No se detuvo frente a la pieza, así que no llegó a responderlas.</p>
              )}
            </Seccion>
          </>
        ) : (
          <Seccion titulo="Por qué no hay reacción">
            <p>{falla}</p>
          </Seccion>
        )}
      </div>
    </article>
  );
}
