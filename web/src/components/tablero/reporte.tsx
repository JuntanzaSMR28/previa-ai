"use client";

import { useEffect, type ReactNode } from "react";
import { IconoDeConsecuencia } from "@/components/voces/icono-de-consecuencia";
import { balance } from "@/lib/previa/estados";
import { SELLO, SELLO_DE_CATEGORIA } from "@/lib/previa/sellos";
import {
  CATEGORIAS,
  calcularEmbudo,
  calcularFricciones,
  fechaLegible,
  nombreDelReporte,
  parrafos,
  vocesEn,
} from "@/lib/previa/tablero";
import { FORMATOS_POR_CANAL, type ExpedienteMarca, type ModoDelMotor, type RespuestaDelMotor } from "@/lib/previa/tipos";
import { cuantasPersonas, lugarDe, type Voz } from "@/lib/previa/voces";

type ReporteProps = {
  respuesta: (RespuestaDelMotor & { modo: ModoDelMotor }) | null;
  voces: Voz[];
  reputacion?: ExpedienteMarca | null;
};

/**
 * Mientras se imprime, el título de la página es el nombre del reporte: el navegador lo
 * propone como nombre del PDF. Vale para el botón de exportar y para Ctrl+P.
 */
function useTituloAlImprimir(titulo: string | null) {
  useEffect(() => {
    if (!titulo) return;
    let anterior = document.title;
    const antes = () => {
      anterior = document.title;
      document.title = titulo;
    };
    const despues = () => {
      document.title = anterior;
    };
    window.addEventListener("beforeprint", antes);
    window.addEventListener("afterprint", despues);
    return () => {
      window.removeEventListener("beforeprint", antes);
      window.removeEventListener("afterprint", despues);
    };
  }, [titulo]);
}

function Seccion({ titulo, children, className = "" }: { titulo: string; children: ReactNode; className?: string }) {
  return (
    <section className={`space-y-2.5 ${className}`}>
      <h2 className="break-after-avoid border-b border-zinc-400 pb-1 text-[10px] font-bold tracking-[0.15em] text-zinc-700 uppercase">
        {titulo}
      </h2>
      {children}
    </section>
  );
}

/**
 * Reporte Ejecutivo de Simulación (Optimizado para Impresión / Guardar en PDF):
 * Condensa los resultados en exactamente 2 páginas ejecutivas:
 * - Página 1: Ficha técnica, la pieza, dashboard cuantitativo (embudo, radar, balance) y síntesis.
 * - Página 2: Matriz de monitoreo cualitativo del panel (las 6 identidades en fichas compactas sin relatos extensos).
 */
export function Reporte({ respuesta, voces, reputacion }: ReporteProps) {
  useTituloAlImprimir(respuesta ? nombreDelReporte(respuesta) : null);

  if (!respuesta) {
    return (
      <article className="hidden text-sm text-zinc-700 print:block">
        Todavía no hay una simulación para exportar.
      </article>
    );
  }

  const { simulacion, grupo, etiquetas, modo } = respuesta;
  const { pieza, sintesis } = simulacion;
  const cuenta = balance(simulacion.reacciones);
  const nombreDelCanal = etiquetas.canales[pieza.canal];
  const nombreFormato = pieza.formato
    ? FORMATOS_POR_CANAL[pieza.canal]?.find((f) => f.id === pieza.formato)?.nombre
    : null;

  const embudo = calcularEmbudo(simulacion.reacciones);
  const fricciones = calcularFricciones(simulacion.reacciones);

  return (
    <article className="hidden space-y-6 text-[11px] leading-relaxed text-zinc-900 print:block">
      {/* ============================================================ */}
      {/* PÁGINA 1: DASHBOARD CUANTITATIVO Y SÍNTESIS ESTRATÉGICA */}
      {/* ============================================================ */}
      <div className="space-y-4">
        {/* Encabezado Principal */}
        <header className="border-b-2 border-zinc-900 pb-3">
          <div className="flex items-center justify-between">
            <p className="text-[10px] font-bold tracking-[0.2em] text-zinc-600 uppercase">
              Previa.ai · Monitoreo Ejecutivo de Campaña
            </p>
            <span className="text-[10px] font-medium text-zinc-500">
              {fechaLegible(simulacion.fecha)}
            </span>
          </div>
          <h1 className="mt-1 text-[24px] leading-tight font-black uppercase text-zinc-950">
            Reporte Ejecutivo de Simulación
          </h1>
          <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-zinc-700 font-medium">
            <span><strong>Marca:</strong> {grupo.marca || "No especificada"}</span>
            <span>·</span>
            <span><strong>Canal:</strong> {nombreDelCanal}</span>
            {nombreFormato && (
              <>
                <span>·</span>
                <span><strong>Formato:</strong> {nombreFormato}</span>
              </>
            )}
            <span>·</span>
            <span><strong>Distribución:</strong> {pieza.es_pauta ? "Anuncio Pago (Pauta)" : "Contenido Orgánico"}</span>
            <span>·</span>
            <span><strong>Panel:</strong> {cuantasPersonas(cuenta.total)}</span>
          </div>
          <p className="mt-1 text-[11px] text-zinc-600">
            <strong>Público objetivo:</strong> {grupo.publico}
          </p>
          {reputacion && (
            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-zinc-200 pt-1 text-[10.5px] text-zinc-700 font-medium">
              <span>
                <strong>Auditoría Digital:</strong>{" "}
                <span
                  className={
                    reputacion.temperatura === "favorable"
                      ? "font-bold text-emerald-800"
                      : reputacion.temperatura === "friccion_latente"
                        ? "font-bold text-amber-800"
                        : reputacion.temperatura === "en_crisis"
                          ? "font-bold text-rose-800"
                          : "text-zinc-600"
                  }
                >
                  {reputacion.temperatura === "favorable"
                    ? "Favorable"
                    : reputacion.temperatura === "friccion_latente"
                      ? "Fricción Latente"
                      : reputacion.temperatura === "en_crisis"
                        ? "Crisis Activa"
                        : "Sin Huella"}
                </span>{" "}
                ({reputacion.reconocimiento === "alto" ? "Alto" : reputacion.reconocimiento === "medio" ? "Medio" : reputacion.reconocimiento})
              </span>
              <span>·</span>
              <span>
                <strong>Sentimiento en Redes:</strong>{" "}
                {reputacion.menciones_clave.length > 0
                  ? `${Math.round(
                      (reputacion.menciones_clave.filter((m) => m.sentimiento === "negativo").length /
                        reputacion.menciones_clave.length) *
                        100
                    )}% Fricción (${[...new Set(reputacion.menciones_clave.map((m) => (m.plataforma === "twitter" ? "X" : m.plataforma === "tiktok" ? "TikTok" : m.plataforma === "google_reviews" ? "Reviews" : m.plataforma)))].join(" / ")})`
                  : "Neutro"}
              </span>
              {reputacion.dolores_recurrentes.length > 0 && (
                <>
                  <span>·</span>
                  <span>
                    <strong>Riesgos Auditados:</strong> {reputacion.dolores_recurrentes.length} factores
                  </span>
                </>
              )}
            </div>
          )}
          {modo === "mock" && (
            <p className="mt-1.5 rounded border border-amber-500 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
              Datos de demostración (Demo mock): corrida de prueba de simulación.
            </p>
          )}
        </header>

        {/* La Pieza Publicitaria */}
        <Seccion titulo="Pieza Evaluada">
          <div className="rounded border border-zinc-300 bg-zinc-50 p-2 text-[10.5px]">
            <p className="font-semibold text-zinc-900 whitespace-pre-line">{pieza.texto}</p>
            {pieza.visual && (
              <p className="mt-1 border-t border-zinc-200 pt-1 text-[10px] text-zinc-600">
                <span className="font-bold text-zinc-700">Arte Visual: </span>
                {pieza.visual}
              </p>
            )}
          </div>
        </Seccion>

        {/* DASHBOARD CUANTITATIVO: Embudo + Fricciones + Balance */}
        <Seccion titulo="Métricas Cuantitativas del Panel">
          <div className="grid grid-cols-2 gap-3">
            {/* Embudo de Atención */}
            <div className="rounded border border-zinc-300 p-2.5 bg-white space-y-2">
              <h3 className="text-[10px] font-bold uppercase tracking-wider text-zinc-800">
                Embudo de Atención y Retención
              </h3>
              
              <div>
                <div className="flex justify-between text-[10px] font-semibold">
                  <span>1. Hook Rate (Detención)</span>
                  <span>{embudo.seDetuvieron} de {embudo.total} ({embudo.tasaDetencion}%)</span>
                </div>
                <div className="h-2 w-full rounded bg-zinc-200 overflow-hidden mt-0.5">
                  <div className="h-full bg-zinc-900" style={{ width: `${embudo.tasaDetencion}%` }} />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[10px] font-semibold">
                  <span>2. Retención de Lectura</span>
                  <span>{embudo.leyeronCompleto} de {embudo.total} ({embudo.tasaRetencion}%)</span>
                </div>
                <div className="h-2 w-full rounded bg-zinc-200 overflow-hidden mt-0.5">
                  <div className="h-full bg-amber-500" style={{ width: `${embudo.tasaRetencion}%` }} />
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[10px] font-semibold">
                  <span>3. Intención Favorable</span>
                  <span>{embudo.intencionPositiva} de {embudo.total} ({embudo.tasaIntencion}%)</span>
                </div>
                <div className="h-2 w-full rounded bg-zinc-200 overflow-hidden mt-0.5">
                  <div className="h-full bg-emerald-600" style={{ width: `${embudo.tasaIntencion}%` }} />
                </div>
              </div>
            </div>

            {/* Radar de Fricciones */}
            <div className="rounded border border-zinc-300 p-2.5 bg-white space-y-1.5">
              <h3 className="text-[10px] font-bold uppercase tracking-wider text-zinc-800">
                Radar de Objeciones y Fricciones
              </h3>
              {fricciones.map((f) => (
                <div key={f.categoria}>
                  <div className="flex justify-between text-[9.5px]">
                    <span className="font-medium text-zinc-800">{f.categoria}</span>
                    <span className="font-bold text-zinc-600">{f.menciones} ({f.porcentaje}%)</span>
                  </div>
                  <div className="h-1.5 w-full rounded bg-zinc-200 overflow-hidden mt-0.5">
                    <div
                      className={`h-full ${f.menciones > 0 ? "bg-rose-600" : "bg-transparent"}`}
                      style={{ width: `${Math.min(100, f.porcentaje)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Balance General en Personas */}
          <div className="grid grid-cols-3 gap-2.5 pt-1">
            {CATEGORIAS.map((categoria) => {
              const quienes = vocesEn(voces, categoria);
              return (
                <div key={categoria} className="rounded border border-zinc-300 bg-zinc-50 p-2">
                  <p className="text-[9.5px] font-bold text-zinc-600 uppercase">
                    {SELLO_DE_CATEGORIA[categoria]}
                  </p>
                  <p className="mt-0.5">
                    <span className="text-lg font-black text-zinc-950">{quienes.length}</span>
                    <span className="text-[9.5px] font-semibold text-zinc-500"> de {cuenta.total}</span>
                  </p>
                  <p className="mt-0.5 text-[9.5px] text-zinc-600 truncate">
                    {quienes.map((v) => v.persona.nombre).join(", ") || "Ninguna persona"}
                  </p>
                </div>
              );
            })}
          </div>
        </Seccion>

        {/* Síntesis Ejecutiva del Estratega */}
        <Seccion titulo="Síntesis Ejecutiva de Campaña">
          {sintesis ? (
            <div className="space-y-1.5 text-[10.5px] leading-relaxed text-zinc-800 rounded border border-zinc-300 bg-white p-2.5">
              {parrafos(sintesis.texto).map((parrafo, indice) => (
                <p key={indice}>{parrafo}</p>
              ))}
              {sintesis.avisos.map((aviso, indice) => (
                <p key={indice} className="text-[9.5px] font-bold text-amber-700">
                  ⚠️ {aviso}
                </p>
              ))}
            </div>
          ) : (
            <p className="text-zinc-500">No se pudo generar la síntesis en esta corrida.</p>
          )}
        </Seccion>
      </div>

      {/* ============================================================ */}
      {/* PÁGINA 2: MATRIZ DE MONITOREO CUALITATIVO DEL PANEL */}
      {/* ============================================================ */}
      <div className="break-before-page pt-3 space-y-3">
        <header className="border-b-2 border-zinc-900 pb-2">
          <div className="flex items-center justify-between">
            <h2 className="text-[13px] font-black uppercase text-zinc-950 tracking-wide">
              Matriz de Monitoreo Cualitativo (6 Identidades Sintéticas)
            </h2>
            <span className="text-[9.5px] text-zinc-500 font-semibold">Página 2 de 2</span>
          </div>
          <p className="text-[10px] text-zinc-600">
            Detalle por participante del panel: veredicto de decisión, cita textual directa y causa raíz de rechazo o compra.
          </p>
        </header>

        {/* Grid de 6 Tarjetas Ejecutivas (2 columnas x 3 filas) */}
        <div className="grid grid-cols-2 gap-2.5">
          {voces.map(({ persona, reaccion }) => (
            <article
              key={persona.nombre}
              className="break-inside-avoid rounded border border-zinc-300 bg-white p-2.5 space-y-1.5 flex flex-col justify-between"
            >
              <div>
                {/* Cabecera de la Persona */}
                <div className="flex items-start justify-between gap-2 border-b border-zinc-200 pb-1">
                  <div>
                    <h3 className="text-[11.5px] font-bold uppercase text-zinc-950">
                      {persona.nombre}
                    </h3>
                    <p className="text-[9.5px] text-zinc-500 font-medium">
                      {[persona.edad !== null ? `${persona.edad} años` : null, lugarDe(persona)]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                  {reaccion && (
                    <span className="inline-flex items-center gap-1 rounded bg-zinc-100 px-1.5 py-0.5 text-[9px] font-bold text-zinc-800 border border-zinc-300 shrink-0">
                      <IconoDeConsecuencia consecuencia={reaccion.consecuencia} className="size-2.5" />
                      {SELLO[reaccion.consecuencia] ?? etiquetas.consecuencias[reaccion.consecuencia]}
                    </span>
                  )}
                </div>

                {/* Cita Textual Destacada */}
                {reaccion ? (
                  <blockquote className="my-1.5 border-l-2 border-zinc-900 pl-2 text-[10.5px] font-semibold italic text-zinc-900 leading-snug">
                    “{reaccion.testimonio}”
                  </blockquote>
                ) : (
                  <p className="my-1.5 text-[9.5px] text-zinc-400 italic">No se pudo simular.</p>
                )}
              </div>

              {/* Datos de Causa Raíz */}
              {reaccion && (
                <div className="border-t border-zinc-100 pt-1 text-[9.5px] text-zinc-600 space-y-0.5">
                  <div>
                    <span className="font-bold text-zinc-800">Motivo: </span>
                    <span>{reaccion.por_que}</span>
                  </div>
                  {persona.marca?.detalle && (
                    <div>
                      <span className="font-bold text-zinc-800">Con la marca: </span>
                      <span>{persona.marca.detalle}</span>
                    </div>
                  )}
                </div>
              )}
            </article>
          ))}
        </div>

        <footer className="mt-4 border-t border-zinc-300 pt-2 text-center text-[9px] text-zinc-500">
          Principio I: Previa.ai simula el panel representativo observado; no predice tasas algorítmicas de conversión ni ventas masivas en el mercado real.
        </footer>
      </div>
    </article>
  );
}
