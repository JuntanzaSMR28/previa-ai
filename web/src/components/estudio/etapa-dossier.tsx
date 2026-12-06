"use client";

import { BarChart3, ShieldAlert, Users } from "lucide-react";
import type { Ref } from "react";
import { Boton } from "@/components/sistema/boton";
import { NOMBRE_DEL_CANAL } from "@/lib/previa/briefing";
import { balance, type Categoria } from "@/lib/previa/estados";
import { SELLO, SELLO_DE_CATEGORIA } from "@/lib/previa/sellos";
import {
  CATEGORIAS,
  calcularEmbudo,
  calcularFricciones,
  fechaLegible,
  parrafos,
  vocesEn,
} from "@/lib/previa/tablero";
import { FORMATOS_POR_CANAL, type ExpedienteMarca, type ModoDelMotor, type RespuestaDelMotor } from "@/lib/previa/tipos";
import { lugarDe, type Voz } from "@/lib/previa/voces";

const RELLENO: Record<Categoria, string> = {
  compra: "bg-neon",
  friccion: "bg-ambar",
  sin_atencion: "bg-gris-senal",
};

type EtapaDossierProps = {
  titulo: Ref<HTMLHeadingElement>;
  respuesta: RespuestaDelMotor & { modo: ModoDelMotor };
  voces: Voz[];
  reputacion?: ExpedienteMarca | null;
  alEditarBrief: () => void;
  alNuevoBrief: () => void;
};

/**
 * PASO 3 — Dossier de Inteligencia Estratégica (Dashboard Analítico + Voces Cualitativas):
 * Combina un dashboard cuantitativo Neo-brutalista (embudo de atención, radar de fricciones,
 * balance en personas) con la profundidad cualitativa de las 6 identidades sintéticas y la
 * síntesis ejecutiva del estratega.
 */
export function EtapaDossier({ titulo, respuesta, voces, reputacion, alEditarBrief, alNuevoBrief }: EtapaDossierProps) {
  const { simulacion, grupo, modo, sin_sintesis } = respuesta;
  const cuenta = balance(simulacion.reacciones);

  // Métricas avanzadas calculadas a partir de las reacciones del panel
  const embudo = calcularEmbudo(simulacion.reacciones);
  const fricciones = calcularFricciones(simulacion.reacciones);

  // Nombre del formato si está disponible en la pieza
  const nombreFormato = simulacion.pieza.formato
    ? FORMATOS_POR_CANAL[simulacion.pieza.canal]?.find((f) => f.id === simulacion.pieza.formato)?.nombre
    : null;

  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
      {/* Encabezado del Dossier */}
      <div className="mb-8 flex flex-wrap items-end gap-6">
        <div className="mr-auto max-w-3xl">
          <p className="rotulo mb-2 text-tinta-suave">Paso 3 de 3</p>
          <h1 ref={titulo} tabIndex={-1} className="text-3xl leading-[0.95] font-black uppercase sm:text-5xl">
            Dossier de inteligencia estratégica
          </h1>
          <p lang="es" className="mt-3 text-base text-tinta-suave">
            {[
              grupo.marca,
              NOMBRE_DEL_CANAL[simulacion.pieza.canal],
              nombreFormato ? `Formato: ${nombreFormato}` : null,
              fechaLegible(simulacion.fecha),
            ]
              .filter(Boolean)
              .join(" · ")}
            {modo === "mock" && (
              <span className="rotulo ml-2 border-2 border-tinta bg-ambar px-1.5 py-0.5 text-xs text-tinta">
                Datos de ejemplo
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Boton onClick={alEditarBrief}>Editar brief</Boton>
          <Boton onClick={alNuevoBrief}>Nuevo brief</Boton>
        </div>
      </div>

      {/* DASHBOARD ANALÍTICO NEO-BRUTALISTA */}
      <div className="mb-10 grid gap-6 lg:grid-cols-12">
        {/* 1. Embudo de Atención y Retención (Hook Rate -> Lectura -> Intención) */}
        <section
          aria-labelledby="titulo-embudo"
          className="border-2 border-tinta bg-papel p-5 sombra-dura lg:col-span-7 flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center gap-2 border-b-2 border-tinta pb-3 mb-5">
              <BarChart3 className="size-5 text-tinta" />
              <h2 id="titulo-embudo" className="rotulo text-sm font-bold uppercase tracking-wider text-tinta">
                Embudo de atención del panel (Hook Rate &amp; Retención)
              </h2>
            </div>

            <div className="space-y-5">
              {/* Etapa 1: Detención */}
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="font-bold uppercase tracking-wide">
                    1. Se detuvieron a mirar
                  </span>
                  <span className="rotulo font-bold text-tinta">
                    {embudo.seDetuvieron} de {embudo.total} personas
                  </span>
                </div>
                <div className="h-5 w-full border-2 border-tinta bg-papel-hundido overflow-hidden">
                  <div
                    className="h-full bg-tinta transition-all duration-500"
                    style={{ width: `${embudo.tasaDetencion}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-tinta-suave">
                  Personas que detuvieron su navegación al procesar el gancho o asunto inicial.
                </p>
              </div>

              {/* Etapa 2: Lectura completa */}
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="font-bold uppercase tracking-wide">
                    2. Leyeron la pieza completa
                  </span>
                  <span className="rotulo font-bold text-tinta">
                    {embudo.leyeronCompleto} de {embudo.total} personas
                  </span>
                </div>
                <div className="h-5 w-full border-2 border-tinta bg-papel-hundido overflow-hidden">
                  <div
                    className="h-full bg-ambar transition-all duration-500"
                    style={{ width: `${embudo.tasaRetencion}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-tinta-suave">
                  Personas que leyeron la oferta completa y no la ignoraron de inmediato.
                </p>
              </div>

              {/* Etapa 3: Intención Favorable */}
              <div>
                <div className="flex justify-between text-sm mb-1">
                  <span className="font-bold uppercase tracking-wide">
                    3. Intención positiva declarada
                  </span>
                  <span className="rotulo font-bold text-tinta">
                    {embudo.intencionPositiva} de {embudo.total} personas
                  </span>
                </div>
                <div className="h-5 w-full border-2 border-tinta bg-papel-hundido overflow-hidden">
                  <div
                    className="h-full bg-neon transition-all duration-500"
                    style={{ width: `${embudo.tasaIntencion}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-tinta-suave">
                  Personas con disposición favorable explícita a responder o comprar.
                </p>
              </div>
            </div>
          </div>

          <div className="mt-6 border-t border-tinta/20 pt-3 text-[11px] text-tinta-tenue">
            * Simula la reacción psicológica observada en las 6 personas del panel. No predice ventas masivas ni ROAS financiero (Principio I).
          </div>
        </section>

        {/* 2. Radar de Fricciones y Objeciones Principales */}
        <section
          aria-labelledby="titulo-fricciones"
          className="border-2 border-tinta bg-papel p-5 sombra-dura lg:col-span-5 flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center gap-2 border-b-2 border-tinta pb-3 mb-5">
              <ShieldAlert className="size-5 text-tinta" />
              <h2 id="titulo-fricciones" className="rotulo text-sm font-bold uppercase tracking-wider text-tinta">
                Radar de fricciones y objeciones
              </h2>
            </div>

            <div className="space-y-4">
              {fricciones.map((item) => (
                <div key={item.categoria}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-bold">{item.categoria}</span>
                    <span className="rotulo font-bold text-tinta-suave">
                      {item.menciones} {item.menciones === 1 ? "mención" : "menciones"}
                    </span>
                  </div>
                  <div className="h-3.5 w-full border-2 border-tinta bg-papel-hundido overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${item.menciones > 0 ? "bg-coral" : "bg-transparent"}`}
                      style={{ width: `${Math.min(100, item.porcentaje)}%` }}
                    />
                  </div>
                  <p className="mt-0.5 text-[11px] leading-tight text-tinta-suave">
                    {item.descripcion}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <p className="mt-5 text-[11px] text-tinta-tenue border-t border-tinta/20 pt-3">
            Categorización semántica de las causas principales de rechazo o abandono en el panel.
          </p>
        </section>
      </div>

      {/* 3. Balance Cuantitativo en Personas */}
      <section aria-label="Balance en personas" className="mb-8 grid gap-4 sm:grid-cols-3">
        {CATEGORIAS.map((categoria) => {
          const quienes = vocesEn(voces, categoria);
          return (
            <div key={categoria} className="border-2 border-tinta bg-papel sombra-dura">
              <p className={`rotulo border-b-2 border-tinta px-3 py-2 font-bold uppercase ${RELLENO[categoria]}`}>
                {SELLO_DE_CATEGORIA[categoria]}
              </p>
              <div className="p-3">
                <p className="text-5xl font-black">
                  {quienes.length}
                  <span className="text-lg font-bold text-tinta-suave"> de {cuenta.total}</span>
                </p>
                <p lang="es" className="mt-1 text-sm text-tinta-suave">
                  {quienes.map((voz) => voz.persona.nombre).join(", ") || "Ninguna persona"}
                </p>
              </div>
            </div>
          );
        })}
      </section>

      {/* 4. Síntesis Ejecutiva del Estratega */}
      <section aria-labelledby="titulo-sintesis" className="mb-10 border-2 border-tinta bg-papel sombra-dura">
        <h2 id="titulo-sintesis" className="rotulo border-b-2 border-tinta px-4 py-3 text-sm font-bold uppercase tracking-wider">
          Síntesis ejecutiva de campaña
        </h2>
        <div lang="es" className="grid gap-6 p-4 text-base leading-relaxed lg:grid-cols-2">
          {simulacion.sintesis ? (
            parrafos(simulacion.sintesis.texto).map((parrafo, indice) => <p key={indice}>{parrafo}</p>)
          ) : (
            <p className="text-tinta-suave">
              La síntesis ejecutiva no pudo generarse esta vez{sin_sintesis ? `: ${sin_sintesis}` : "."}
            </p>
          )}
        </div>
      </section>

      {/* 4.5. Auditoría de Reputación: Pulso Social Previo vs. Resultados del Panel */}
      {reputacion && (
        <section aria-labelledby="titulo-reputacion-dossier" className="mb-10 border-2 border-tinta bg-papel sombra-dura">
          <div className="flex flex-wrap items-center justify-between border-b-2 border-tinta px-4 py-3 gap-2">
            <h2 id="titulo-reputacion-dossier" className="rotulo text-sm font-bold uppercase tracking-wider text-tinta">
              Auditoría de reputación: pulso social previo vs. reacciones del panel
            </h2>
            <div className="flex items-center gap-2 text-xs">
              <span className="font-bold">{reputacion.marca}</span>
              <span className="border border-tinta px-2 py-0.5 text-[11px] font-semibold">
                {reputacion.temperatura === "favorable"
                  ? "🟢 Favorable"
                  : reputacion.temperatura === "friccion_latente"
                    ? "🟡 Fricción Latente"
                    : reputacion.temperatura === "en_crisis"
                      ? "🔴 En Crisis"
                      : "⚪ Sin Huella"}
              </span>
            </div>
          </div>
          <div className="p-4 grid gap-4 lg:grid-cols-2 text-sm">
            <div className="border border-tinta/20 bg-papel-hundido p-3 space-y-1.5">
              <p className="rotulo text-xs font-bold text-coral uppercase">
                Fricciones observadas en redes (TikTok / X / Reviews):
              </p>
              {reputacion.dolores_recurrentes.length > 0 ? (
                <ul className="list-disc pl-4 space-y-1 text-xs text-tinta-suave marker:text-coral">
                  {reputacion.dolores_recurrentes.map((dolor, i) => (
                    <li key={i}>{dolor}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-tinta-tenue">No se detectaron quejas recurrentes previas.</p>
              )}
            </div>
            <div className="border border-tinta/20 bg-papel-hundido p-3 space-y-1.5">
              <p className="rotulo text-xs font-bold text-tinta uppercase">
                Resumen ejecutivo del sondeo digital:
              </p>
              <p className="text-xs leading-relaxed text-tinta-suave">
                {reputacion.resumen_ejecutivo}
              </p>
              <p className="text-[11px] text-tinta-tenue pt-1 border-t border-tinta/10">
                Fuente:{" "}
                {reputacion.origen === "memoria_modelo"
                  ? "Memoria del modelo (sin búsqueda web en vivo)"
                  : reputacion.origen === "redes_en_vivo"
                    ? "Búsqueda web en vivo (OpenRouter :online)"
                    : reputacion.origen === "muestra_demo"
                      ? "Muestra calibrada"
                      : "Memoria local (TTL 48h)"}
                .
              </p>
            </div>
          </div>
        </section>
      )}

      {/* 5. Voces Cualitativas del Panel (Citas y Testimonios con Estrato y Zona) */}
      <section aria-labelledby="titulo-voces" className="mb-10">
        <div className="flex items-center gap-2 mb-4">
          <Users className="size-5 text-tinta" />
          <h2 id="titulo-voces" className="rotulo text-base font-bold uppercase tracking-wider text-tinta">
            Evaluación cualitativa: las {voces.length} voces del panel
          </h2>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {voces.map(({ persona, reaccion, estado }) => (
            <article
              key={persona.nombre}
              data-estado={estado ?? undefined}
              className="flex flex-col border-2 border-tinta bg-papel sombra-dura"
            >
              <div className="flex items-center justify-between border-b-2 border-tinta bg-estado-relleno px-3 py-2">
                <span className="rotulo font-bold uppercase text-xs">
                  {reaccion ? SELLO[reaccion.consecuencia] : "Sin simular"}
                </span>
                {reaccion?.se_detuvo && (
                  <span className="border border-tinta bg-papel px-1.5 py-0.2 text-[10px] font-bold uppercase">
                    Leyó la pieza
                  </span>
                )}
              </div>

              <div className="flex flex-1 flex-col gap-3 p-4">
                <div lang="es">
                  <div className="flex items-baseline justify-between">
                    <h3 className="text-lg font-black uppercase text-tinta">{persona.nombre}</h3>
                    {persona.edad !== null && (
                      <span className="text-xs font-bold text-tinta-suave">{persona.edad} años</span>
                    )}
                  </div>
                  <p className="text-xs text-tinta-suave mt-0.5 font-medium">
                    {lugarDe(persona)}
                  </p>
                </div>

                {reaccion && (
                  <>
                    <blockquote lang="es" className="text-base leading-snug font-semibold text-tinta border-l-2 border-tinta pl-2.5 my-1">
                      “{reaccion.testimonio}”
                    </blockquote>

                    {(reaccion.emocion_dominante || reaccion.objecion_principal || reaccion.punto_confuso) && (
                      <div lang="es" className="space-y-1.5 border border-tinta/20 bg-papel-hundido p-2.5 text-xs">
                        {reaccion.emocion_dominante && (
                          <p>
                            <span className="rotulo font-bold uppercase text-[10px] text-tinta">Emoción: </span>
                            <span className="text-tinta-suave">{reaccion.emocion_dominante}</span>
                          </p>
                        )}
                        {reaccion.objecion_principal && (
                          <p>
                            <span className="rotulo font-bold uppercase text-[10px] text-coral">Freno principal: </span>
                            <span className="text-tinta-suave">{reaccion.objecion_principal}</span>
                          </p>
                        )}
                        {reaccion.punto_confuso && (
                          <p>
                            <span className="rotulo font-bold uppercase text-[10px] text-tinta">No quedó claro: </span>
                            <span className="text-tinta-suave">{reaccion.punto_confuso}</span>
                          </p>
                        )}
                      </div>
                    )}

                    <div className="mt-auto border-t border-tinta/20 pt-2 text-xs text-tinta-suave">
                      <span className="font-bold text-tinta uppercase text-[10px] block">Motivo:</span>
                      <p className="mt-0.5 line-clamp-2">{reaccion.por_que}</p>
                    </div>
                  </>
                )}
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
