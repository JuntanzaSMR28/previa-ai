"use client";

import { Film, ImageUp, Sparkles, TriangleAlert, X } from "lucide-react";
import { useId, useRef, useState, type DragEvent } from "react";
import { Boton } from "@/components/sistema/boton";
import { TIPOS_DE_MEDIA, esTipoVideo, pesoLegible } from "@/lib/previa/briefing";

export type Imagen = { archivo: File; url: string };

type ZonaDeCargaProps = {
  imagen: Imagen | null;
  error: string | null;
  visual: string;
  analizandoMedia?: boolean;
  alElegir: (archivo: File) => void;
  alQuitar: () => void;
  alCambiarVisual: (visual: string) => void;
  alReanalizar?: () => void;
};

/**
 * Zona de carga multimodal: acepta imagen (PNG/JPG/WEBP/GIF hasta 10 MB) o video corto
 * (MP4/WEBM/MOV hasta 25 MB). Al cargar el archivo, el servidor extrae automáticamente
 * el guion/copy y la descripción visual con Gemini Flash para evitar transcribir a mano.
 */
export function ZonaDeCarga({
  imagen,
  error,
  visual,
  analizandoMedia = false,
  alElegir,
  alQuitar,
  alCambiarVisual,
  alReanalizar,
}: ZonaDeCargaProps) {
  const [arrastrando, setArrastrando] = useState(false);
  const idDelInput = useId();
  const idDeLaVisual = useId();
  const idDeLaAyuda = useId();
  const idDelError = useId();
  const campoDelInput = useRef<HTMLInputElement>(null);

  const esVideo = imagen ? esTipoVideo(imagen.archivo.type) : false;

  function arrastrarEncima(evento: DragEvent<HTMLElement>) {
    evento.preventDefault();
    setArrastrando(true);
  }

  function arrastrarFuera(evento: DragEvent<HTMLElement>) {
    if (evento.currentTarget.contains(evento.relatedTarget as Node | null)) return;
    setArrastrando(false);
  }

  function soltar(evento: DragEvent<HTMLElement>) {
    evento.preventDefault();
    setArrastrando(false);
    const archivo = evento.dataTransfer.files[0];
    if (archivo) alElegir(archivo);
  }

  const input = (
    <input
      ref={campoDelInput}
      id={idDelInput}
      type="file"
      aria-invalid={error ? true : undefined}
      aria-describedby={error ? idDelError : undefined}
      accept={TIPOS_DE_MEDIA.join(",")}
      className="peer sr-only"
      onChange={(evento) => {
        const archivo = evento.target.files?.[0];
        if (archivo) alElegir(archivo);
        evento.target.value = "";
      }}
    />
  );

  return (
    <div className="space-y-4">
      {imagen ? (
        <div className="space-y-3">
          <div
            onDragOver={arrastrarEncima}
            onDragLeave={arrastrarFuera}
            onDrop={soltar}
            className={`flex justify-center border-2 border-tinta p-3 ${
              arrastrando
                ? "bg-neon"
                : "bg-[repeating-conic-gradient(var(--papel-hundido)_0%_25%,var(--papel)_0%_50%)] bg-[length:20px_20px]"
            }`}
          >
            {esVideo ? (
              <video src={imagen.url} controls className="max-h-72 w-auto border border-tinta bg-black" />
            ) : (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={imagen.url} alt="Vista previa de la pieza subida" className="max-h-72 w-auto object-contain" />
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <p className="mr-auto min-w-0 basis-full truncate text-sm sm:basis-auto">
              <span className="font-semibold">{imagen.archivo.name}</span>
              <span className="text-tinta-tenue"> · {pesoLegible(imagen.archivo.size)}</span>
            </p>
            <div className="flex flex-wrap gap-2">
              {input}
              {alReanalizar && (
                <Boton
                  onClick={alReanalizar}
                  disabled={analizandoMedia}
                  icono={<Sparkles className="size-3.5" strokeWidth={2.25} aria-hidden />}
                >
                  {analizandoMedia ? "Analizando..." : "Re-extraer con IA"}
                </Boton>
              )}
              <label
                htmlFor={idDelInput}
                className="rotulo inline-flex min-h-11 cursor-pointer items-center gap-1.5 border-2 border-tinta bg-papel px-4 sombra-dura-sm hover:bg-papel-hundido"
              >
                <span aria-hidden>[</span>Reemplazar<span aria-hidden>]</span>
              </label>
              <Boton onClick={alQuitar} icono={<X className="size-3.5" strokeWidth={2.5} aria-hidden />}>
                Quitar
              </Boton>
            </div>
          </div>
        </div>
      ) : (
        <div>
          {input}
          <label
            htmlFor={idDelInput}
            onDragOver={arrastrarEncima}
            onDragLeave={arrastrarFuera}
            onDrop={soltar}
            className={`flex min-h-36 cursor-pointer flex-col items-center justify-center gap-2 border-2 border-tinta p-5 text-center transition-colors ${
              arrastrando
                ? "bg-neon"
                : "bg-[repeating-linear-gradient(135deg,var(--papel)_0_10px,var(--papel-hundido)_10px_12px)] hover:bg-papel-hundido"
            }`}
          >
            <div className="flex items-center gap-2">
              <ImageUp className="size-7" strokeWidth={1.75} aria-hidden />
              <Film className="size-7" strokeWidth={1.75} aria-hidden />
            </div>
            <span className="text-sm font-bold uppercase">
              {arrastrando ? "Suelta la imagen o video aquí" : "Sube una imagen o video corto (auto-completa copy y descripción)"}
            </span>
            <span className="text-xs text-tinta-suave">
              PNG, JPG, WEBP, GIF (hasta 10 MB) · MP4, WEBM, MOV (hasta 25 MB)
            </span>
          </label>
        </div>
      )}

      {analizandoMedia && (
        <p role="status" className="border-2 border-tinta bg-neon px-3 py-2 text-xs font-bold uppercase text-tinta">
          Analizando {esVideo ? "video (audio + escenas)" : "imagen"} con Gemini Flash para autocompletar copy y descripción...
        </p>
      )}

      {error && (
        <p id={idDelError} role="alert" className="flex items-start gap-2 text-sm font-semibold text-coral-tinta">
          <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          {error}
        </p>
      )}

      {imagen && (
        <div className="space-y-1.5">
          <label htmlFor={idDeLaVisual} className="rotulo flex flex-wrap items-baseline gap-x-2 text-xs font-bold uppercase">
            Descripción visual generada <span className="text-tinta-tenue">Editable</span>
          </label>
          <p id={idDeLaAyuda} className="text-xs text-tinta-suave">
            Esta descripción entra al panel junto con el copy. Puedes ajustarla si quieres afinar algún detalle.
          </p>
          <textarea
            id={idDeLaVisual}
            lang="es"
            aria-describedby={idDeLaAyuda}
            required
            rows={3}
            value={visual}
            onChange={(evento) => alCambiarVisual(evento.target.value)}
            placeholder="Se completa automáticamente al subir la pieza..."
            className="w-full resize-y border-2 border-tinta bg-papel px-3 py-2 text-sm leading-relaxed placeholder:text-tinta-tenue"
          />
        </div>
      )}
    </div>
  );
}
