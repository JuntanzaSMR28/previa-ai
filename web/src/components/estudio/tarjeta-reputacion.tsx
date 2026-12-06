"use client";

import { AlertTriangle, CheckCircle2, MessageCircle, RefreshCw, ShieldAlert, Sparkles } from "lucide-react";
import type { ExpedienteMarca, ReconocimientoMarca, TemperaturaMarca } from "@/lib/previa/tipos";

interface TarjetaReputacionProps {
  expediente: ExpedienteMarca;
  alRefrescar?: () => void;
  cargando?: boolean;
}

const TEMPERATURAS: Record<TemperaturaMarca, { etiqueta: string; estilo: string; icono: typeof Sparkles }> = {
  favorable: {
    etiqueta: "Favorable / Alta Lealtad",
    estilo: "bg-neon text-tinta border-neon font-black",
    icono: CheckCircle2,
  },
  friccion_latente: {
    etiqueta: "Fricción Latente en Redes",
    estilo: "bg-ambar text-tinta border-ambar font-black",
    icono: AlertTriangle,
  },
  en_crisis: {
    etiqueta: "Crisis de Reputación Activa",
    estilo: "bg-coral text-papel border-coral font-black",
    icono: ShieldAlert,
  },
  neutra: {
    etiqueta: "Sin Huella / Marca Desconocida",
    estilo: "bg-papel/20 text-papel border-papel/40 font-bold",
    icono: Sparkles,
  },
};

const RECONOCIMIENTO: Record<ReconocimientoMarca, string> = {
  alto: "Reconocimiento Alto",
  medio: "Reconocimiento Medio",
  emergente: "Marca Emergente",
  desconocido: "Sin Huella Digital",
};

const ORIGEN_LABEL: Record<string, string> = {
  redes_en_vivo: "Sondeo en Vivo",
  cache_local: "Memoria Local (Caché)",
  muestra_demo: "Muestra Calibrada",
  sin_huella: "Cold Start (Sin Rastro)",
};

const ICONOS_PLATAFORMA: Record<string, string> = {
  tiktok: "TikTok",
  twitter: "X (Twitter)",
  reddit: "Reddit",
  google_reviews: "Google Reviews",
  otra: "Redes",
};

export function TarjetaReputacion({ expediente, alRefrescar, cargando = false }: TarjetaReputacionProps) {
  const temp = TEMPERATURAS[expediente.temperatura] || TEMPERATURAS.neutra;
  const IconoTemp = temp.icono;

  return (
    <div className="border-2 border-papel/40 bg-tinta p-4 space-y-4 shadow-sm text-papel">
      {/* Encabezado con Badges */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-papel/20 pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rotulo text-xs font-bold uppercase tracking-wider text-neon">
            Memoria Viva & Pulso en Redes:
          </span>
          <span className="text-sm font-black text-papel">{expediente.marca}</span>
          <span className="text-xs text-papel/60">({expediente.ciudad})</span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Badge de Temperatura */}
          <span
            className={`inline-flex items-center gap-1.5 border-2 px-2.5 py-0.5 text-xs uppercase tracking-wider ${temp.estilo}`}
          >
            <IconoTemp className="size-3.5" />
            {temp.etiqueta}
          </span>

          {/* Badge de Reconocimiento */}
          <span className="border border-papel/30 bg-papel/10 px-2 py-0.5 text-[11px] font-semibold text-papel/80">
            {RECONOCIMIENTO[expediente.reconocimiento] || expediente.reconocimiento}
          </span>

          {/* Origen de Datos */}
          <span className="border border-neon/40 bg-neon/10 px-2 py-0.5 text-[10px] font-mono text-neon">
            {ORIGEN_LABEL[expediente.origen] || expediente.origen}
          </span>
        </div>
      </div>

      {/* Resumen Ejecutivo del Pulso Social */}
      <p lang="es" className="text-xs sm:text-sm font-medium leading-relaxed text-papel/90">
        {expediente.resumen_ejecutivo}
      </p>

      {/* Dolores Recurrentes y Virtudes */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {/* Dolores (Fricciones Reales) */}
        <div className="border border-coral/30 bg-coral/5 p-3 space-y-2">
          <div className="flex items-center gap-1.5 text-coral text-xs font-bold uppercase tracking-wide">
            <AlertTriangle className="size-3.5" />
            <span>Fricciones que auditará el panel</span>
          </div>
          {expediente.dolores_recurrentes.length > 0 ? (
            <ul className="list-disc space-y-1 pl-4 text-xs text-papel/90 marker:text-coral">
              {expediente.dolores_recurrentes.map((dolor, idx) => (
                <li key={idx} className="leading-snug">
                  {dolor}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-papel/60 italic">No se detectaron fricciones públicas recurrentes.</p>
          )}
        </div>

        {/* Virtudes (Fortalezas de Marca) */}
        <div className="border border-neon/30 bg-neon/5 p-3 space-y-2">
          <div className="flex items-center gap-1.5 text-neon text-xs font-bold uppercase tracking-wide">
            <CheckCircle2 className="size-3.5" />
            <span>Virtudes y anclas de confianza</span>
          </div>
          {expediente.virtudes_reconocidas.length > 0 ? (
            <ul className="list-disc space-y-1 pl-4 text-xs text-papel/90 marker:text-neon">
              {expediente.virtudes_reconocidas.map((virtud, idx) => (
                <li key={idx} className="leading-snug">
                  {virtud}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-papel/60 italic">Sin virtudes documentadas en redes.</p>
          )}
        </div>
      </div>

      {/* Menciones Clave de Redes (Citas Reales) */}
      {expediente.menciones_clave.length > 0 && (
        <div className="space-y-2 border-t border-papel/15 pt-3">
          <p className="rotulo text-[11px] font-bold text-papel/70 uppercase">
            Menciones públicas registradas en plataformas sociales:
          </p>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {expediente.menciones_clave.map((m, idx) => {
              const esNeg = m.sentimiento === "negativo";
              const esPos = m.sentimiento === "positivo";
              return (
                <div
                  key={idx}
                  className="border border-papel/25 bg-papel/5 p-2.5 text-xs space-y-1.5 flex flex-col justify-between"
                >
                  <div className="flex items-center justify-between text-[10px] text-papel/60">
                    <span className="font-bold uppercase text-papel/80">
                      {ICONOS_PLATAFORMA[m.plataforma] || m.plataforma}
                    </span>
                    <span
                      className={`font-mono px-1 py-0.2 border ${
                        esNeg
                          ? "border-coral/50 text-coral bg-coral/10"
                          : esPos
                            ? "border-neon/50 text-neon bg-neon/10"
                            : "border-papel/30 text-papel/70"
                      }`}
                    >
                      {m.sentimiento}
                    </span>
                  </div>
                  <p className="text-xs italic text-papel/90 leading-tight">
                    &ldquo;{m.resumen}&rdquo;
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Footer con TTL y Botón de Refresco */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-papel/15 pt-2 text-[11px] text-papel/60">
        <span>
          Vigencia de memoria:{" "}
          <span className="font-mono text-papel/80">
            {new Date(expediente.vigente_hasta).toLocaleDateString("es-CO", {
              day: "numeric",
              month: "short",
              year: "numeric",
            })}
          </span>
        </span>

        {alRefrescar && (
          <button
            type="button"
            onClick={alRefrescar}
            disabled={cargando}
            className="inline-flex items-center gap-1.5 border border-papel/40 px-2 py-1 text-[11px] font-bold uppercase tracking-wider text-papel/80 hover:border-neon hover:text-neon transition-colors disabled:opacity-40"
          >
            <RefreshCw className={`size-3 ${cargando ? "animate-spin" : ""}`} />
            <span>{cargando ? "Sondeando..." : "Actualizar pulso"}</span>
          </button>
        )}
      </div>
    </div>
  );
}
