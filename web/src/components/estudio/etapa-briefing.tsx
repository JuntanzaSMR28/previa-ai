"use client";

import { Rocket } from "lucide-react";
import { useEffect, useId, useRef, type Ref, type RefObject } from "react";
import { Bloque } from "@/components/sistema/bloque";
import { Boton } from "@/components/sistema/boton";
import {
  FORMATO_POR_DEFECTO,
  faltaParaAnalizar,
  faltaParaDesplegar,
  propuestaVencida,
  type Briefing,
} from "@/lib/previa/briefing";
import type { Falla } from "@/lib/previa/fallas";
import { FORMATOS_POR_CANAL, type Canal, type ModoDelMotor, type ZonaDelPanel } from "@/lib/previa/tipos";
import { AgenteEstratega, type Estrategia } from "./agente-estratega";
import { AvisoDeFalla } from "./aviso-de-falla";
import { SelectorDeCanal } from "./selector-de-canal";
import { ZonaDeCarga, type Imagen } from "./zona-de-carga";

type EtapaBriefingProps = {
  titulo: Ref<HTMLHeadingElement>;
  modo: ModoDelMotor;
  brief: Briefing;
  imagen: Imagen | null;
  errorDeImagen: string | null;
  analizandoMedia?: boolean;
  estrategia: Estrategia;
  /** Si la última simulación falló, por qué (se vuelve aquí para corregir y relanzar). */
  fallaDeCorrida: Falla | null;
  alCambiar: (cambios: Partial<Briefing>) => void;
  alElegirImagen: (archivo: File) => void;
  alQuitarImagen: () => void;
  alReanalizarMedia?: () => void;
  alAnalizar: () => void;
  alRefrescarReputacion?: () => void;
  refrescandoReputacion?: boolean;
  alDesplegar: () => void;
};

/**
 * Mientras la barra de lanzamiento está fija al pie, el navegador no sabe que tapa el final de la
 * ventana: un control que recibe el foco con Tab puede quedar entero debajo de ella (WCAG 2.4.11).
 * scroll-padding-bottom con el alto real de la barra hace que el navegador lo desplace por encima.
 */
function useReservarElPie(barra: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const elemento = barra.current;
    if (!elemento) return;
    const raiz = document.documentElement;
    const medir = () => {
      const fija = getComputedStyle(elemento).position === "sticky";
      raiz.style.scrollPaddingBottom = fija ? `${elemento.offsetHeight + 16}px` : "";
    };
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    window.addEventListener("resize", medir);
    return () => {
      observador.disconnect();
      window.removeEventListener("resize", medir);
      raiz.style.scrollPaddingBottom = "";
    };
  }, [barra]);
}

/**
 * PASO 1 — Brief de campaña y configuración:
 * Pieza visual, canal y formato publicitario, copy y marca a la izquierda;
 * a la derecha el Agente Estratega con semillas demográficas y chips de zonas editables.
 * Al pie, barra sticky que valida los prerrequisitos antes de lanzar el grupo focal sintético.
 */
export function EtapaBriefing({
  titulo,
  modo,
  brief,
  imagen,
  errorDeImagen,
  analizandoMedia,
  estrategia,
  fallaDeCorrida,
  alCambiar,
  alElegirImagen,
  alQuitarImagen,
  alReanalizarMedia,
  alAnalizar,
  alRefrescarReputacion,
  refrescandoReputacion,
  alDesplegar,
}: EtapaBriefingProps) {
  const idDelCopy = useId();
  const idDeLaMarca = useId();
  const idDeLaAyudaDeMarca = useId();
  const idDelEmisor = useId();
  const idDeLasCitas = useId();
  const idDeLoQueFalta = useId();
  const barra = useRef<HTMLElement>(null);
  useReservarElPie(barra);

  const falta = [
    ...faltaParaDesplegar(brief),
    ...(estrategia.fase === "pensando" ? ["Espera a que el estratega termine de analizar."] : []),
  ];
  const caracteres = brief.copy.trim().length;

  return (
    <>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 pt-8 pb-10 sm:px-6">
        <div className="mb-8 max-w-3xl">
          <p className="rotulo mb-2 text-tinta-suave">Paso 1 de 3</p>
          <h1 ref={titulo} tabIndex={-1} className="text-3xl leading-[0.95] font-black uppercase sm:text-5xl">
            Briefing de campaña y carga de piezas
          </h1>
          <p className="mt-3 text-base text-tinta-suave">
            Carga el arte visual, selecciona el canal y formato publicitario y pega el copy. El estratega propone el
            panel representativo; tú supervisas y lanzas el grupo focal sintético.
          </p>
        </div>

        {fallaDeCorrida && (
          <div className="mb-8 max-w-3xl">
            <AvisoDeFalla
              titulo="La simulación no finalizó."
              falla={fallaDeCorrida}
              tarea="simulacion"
              tono="coral"
            />
          </div>
        )}

        {modo === "mock" && (
          <p className="mb-8 border-2 border-tinta bg-ambar p-3 text-sm sombra-dura-sm">
            <span className="font-bold uppercase">Modo de prueba (demo). </span>
            No se invoca el motor de IA en vivo: corre sobre datos simulados locales sin consumo de API. Configura <code className="font-semibold">PREVIA_MODO=real</code> en el archivo .env para corridas con modelos de lenguaje reales.
          </p>
        )}

        <div className="grid items-start gap-8 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <Bloque numero="01" titulo="Copy del anuncio" nota="Obligatorio">
              <label htmlFor={idDelCopy} className="mb-2 block text-sm text-tinta-suave">
                <span className="sr-only">Copy del anuncio. </span>
                Pega el texto exacto tal como lo leerá tu audiencia.
              </label>
              <textarea
                id={idDelCopy}
                lang="es"
                required
                rows={7}
                value={brief.copy}
                onChange={(evento) => alCambiar({ copy: evento.target.value })}
                placeholder="Pega aquí el copy de tu anuncio o mensaje..."
                className="field-sizing-content max-h-[55vh] min-h-[calc(7lh+1.5rem+4px)] w-full resize-y border-2 border-tinta bg-papel px-3 py-3 text-base leading-relaxed placeholder:text-tinta-tenue"
              />
              <p className="rotulo mt-2 text-tinta-tenue">
                {caracteres} {caracteres === 1 ? "carácter" : "caracteres"}
              </p>
            </Bloque>

            <Bloque numero="02" titulo="Canal y formato">
              <SelectorDeCanal
                canal={brief.canal}
                formato={brief.formato}
                esPauta={brief.esPauta}
                alCambiarCanal={(canal: Canal) => {
                  const nuevoFormato = FORMATO_POR_DEFECTO[canal];
                  const info = FORMATOS_POR_CANAL[canal].find((f) => f.id === nuevoFormato);
                  alCambiar({
                    canal,
                    formato: nuevoFormato,
                    esPauta: info ? info.esPauta : true,
                  });
                }}
                alCambiarFormato={(formato: string) => {
                  const info = FORMATOS_POR_CANAL[brief.canal].find((f) => f.id === formato);
                  alCambiar({
                    formato,
                    ...(info ? { esPauta: info.esPauta } : {}),
                  });
                }}
                alCambiarEsPauta={(esPauta: boolean) => {
                  const formatoCoincidente = FORMATOS_POR_CANAL[brief.canal].find((f) => f.esPauta === esPauta);
                  alCambiar({
                    esPauta,
                    ...(formatoCoincidente ? { formato: formatoCoincidente.id } : {}),
                  });
                }}
              />
            </Bloque>

            <details className="border-2 border-tinta bg-papel sombra-dura-sm">
              <summary className="cursor-pointer select-none px-4 py-3 text-sm font-bold uppercase tracking-wide text-tinta">
                + Contexto de marca, emisor y voces reales{" "}
                <span className="font-normal text-tinta-suave">(Opcional — mejora precisión)</span>
              </summary>
              <div className="space-y-4 border-t-2 border-tinta p-4">
                <div>
                  <label htmlFor={idDeLaMarca} className="rotulo mb-1 block text-xs font-bold uppercase text-tinta">
                    Marca
                  </label>
                  <p id={idDeLaAyudaDeMarca} className="mb-2 text-xs text-tinta-suave">
                    Solo si el copy no la menciona explícitamente.
                  </p>
                  <input
                    id={idDeLaMarca}
                    lang="es"
                    aria-describedby={idDeLaAyudaDeMarca}
                    value={brief.marca}
                    onChange={(evento) => alCambiar({ marca: evento.target.value })}
                    placeholder="Ej.: Tu Marca, Nequi, Tiendas Ara..."
                    className="w-full border-2 border-tinta bg-papel px-3 py-2 text-sm placeholder:text-tinta-tenue"
                  />
                </div>

                <div>
                  <label htmlFor={idDelEmisor} className="rotulo mb-1 block text-xs font-bold uppercase text-tinta">
                    Quién publica o envía la pieza (Emisor)
                  </label>
                  <p className="mb-2 text-xs text-tinta-suave">
                    Ej.: cuenta oficial verificada, anuncio de negocio nuevo en Medellín, WhatsApp de número desconocido.
                  </p>
                  <input
                    id={idDelEmisor}
                    lang="es"
                    value={brief.emisor ?? ""}
                    onChange={(evento) => alCambiar({ emisor: evento.target.value })}
                    placeholder="Ej.: Anuncio patrocinado desde la cuenta oficial de @tumarca"
                    className="w-full border-2 border-tinta bg-papel px-3 py-2 text-sm placeholder:text-tinta-tenue"
                  />
                </div>

                <div>
                  <label htmlFor={idDeLasCitas} className="rotulo mb-1 block text-xs font-bold uppercase text-tinta">
                    Voces reales de clientes (una reseña o comentario por línea)
                  </label>
                  <p className="mb-2 text-xs text-tinta-suave">
                    Pega 5–12 reseñas de Google Maps, comentarios de IG u objeciones reales de WhatsApp (anonimizadas) para anclar el panel.
                  </p>
                  <textarea
                    id={idDeLasCitas}
                    lang="es"
                    rows={4}
                    value={brief.citasReales ?? ""}
                    onChange={(evento) => alCambiar({ citasReales: evento.target.value })}
                    placeholder={"Ej.:\nEl domicilio suele demorarse los fines de semana.\nMe encanta el sabor pero los combos subieron de precio."}
                    className="w-full resize-y border-2 border-tinta bg-papel px-3 py-2 text-sm leading-relaxed placeholder:text-tinta-tenue"
                  />
                </div>
              </div>
            </details>

            <details open className="border-2 border-tinta bg-papel sombra-dura-sm">
              <summary className="cursor-pointer select-none px-4 py-3 text-sm font-bold uppercase tracking-wide text-tinta">
                03 · Imagen o video de la campaña{" "}
                <span className="font-normal text-tinta-suave">(Opcional — autocompleta copy y descripción con IA)</span>
              </summary>
              <div className="border-t-2 border-tinta p-4">
                <ZonaDeCarga
                  imagen={imagen}
                  error={errorDeImagen}
                  visual={brief.visual}
                  analizandoMedia={analizandoMedia}
                  alElegir={alElegirImagen}
                  alQuitar={alQuitarImagen}
                  alCambiarVisual={(visual) => alCambiar({ visual })}
                  alReanalizar={alReanalizarMedia}
                />
              </div>
            </details>
          </div>

          <div className="lg:sticky lg:top-6 lg:col-span-5">
            <AgenteEstratega
              estrategia={estrategia}
              propuesta={brief.propuesta}
              vencida={propuestaVencida(brief)}
              faltaParaAnalizar={faltaParaAnalizar(brief)}
              publico={brief.publico}
              marcaEscrita={brief.marca}
              ciudadSemilla={brief.ciudadSemilla}
              enfoqueNse={brief.enfoqueNse}
              afinidad={brief.afinidad ?? "mixto"}
              zonasEditadas={brief.zonasEditadas}
              reputacion={brief.reputacion}
              alRefrescarReputacion={alRefrescarReputacion}
              refrescandoReputacion={refrescandoReputacion}
              modo={modo}
              alAnalizar={alAnalizar}
              alCambiarPublico={(publico: string) => alCambiar({ publico })}
              alCambiarCiudadSemilla={(ciudadSemilla: string) => alCambiar({ ciudadSemilla })}
              alCambiarEnfoqueNse={(enfoqueNse: string) => alCambiar({ enfoqueNse })}
              alCambiarAfinidad={(afinidad) => alCambiar({ afinidad })}
              alCambiarZonas={(zonasEditadas: ZonaDelPanel[] | null) => alCambiar({ zonasEditadas })}
            />
          </div>
        </div>
      </main>

      <section
        ref={barra}
        aria-label="Lanzamiento"
        className="sticky bottom-0 z-10 border-t-2 border-tinta bg-papel [@media(max-height:36rem)]:static"
      >
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 sm:px-6 lg:flex-row lg:items-center lg:gap-6">
          <div id={idDeLoQueFalta} className="text-sm lg:mr-auto">
            {falta.length > 0 ? (
              <>
                <p className="rotulo mb-1 text-tinta-suave">Antes de lanzar la simulación</p>
                <ul className="flex flex-wrap gap-x-4 gap-y-1 text-tinta-suave">
                  {falta.map((motivo) => (
                    <li key={motivo} className="flex items-start gap-1.5">
                      <span aria-hidden className="mt-1.5 size-1.5 shrink-0 bg-tinta" />
                      {motivo}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="text-tinta-suave">
                {modo === "mock"
                  ? "Listo. Modo demo: muestra la simulación de ejemplo sin costo alguno."
                  : "Listo. Motor en vivo: crea 6 identidades sintéticas y las evalúa en paralelo. Toma de 2 a 3 minutos con cargo real (~US$0.30)."}
              </p>
            )}
          </div>
          <div className="lg:w-[26rem] lg:shrink-0">
            <Boton
              variante="primario"
              onClick={alDesplegar}
              disabled={falta.length > 0}
              aria-describedby={idDeLoQueFalta}
              icono={<Rocket className="size-4" strokeWidth={2.5} aria-hidden />}
            >
              Lanzar simulación de panel
            </Boton>
          </div>
        </div>
      </section>
    </>
  );
}
