"use client";

import { useEffect, useState, type Ref } from "react";
import { NOMBRE_DEL_CANAL, esTipoVideo } from "@/lib/previa/briefing";
import type { Canal, ModoDelMotor } from "@/lib/previa/tipos";
import type { Imagen } from "./zona-de-carga";

type EtapaEnVivoProps = {
  titulo: Ref<HTMLHeadingElement>;
  modo: ModoDelMotor;
  /** Cuándo arrancó la corrida (ms desde la época). */
  desde: number;
  copy: string;
  canal: Canal;
  imagen: Imagen | null;
};

function reloj(segundos: number): string {
  return `${String(Math.floor(segundos / 60)).padStart(2, "0")}:${String(segundos % 60).padStart(2, "0")}`;
}

/**
 * PASO 2 — Simulación de impacto en vivo mientras corre el motor:
 * Muestra el cronómetro transcurrido, el estado de las 6 identidades sintéticas y
 * la pieza tal como fue desplegada.
 */
export function EtapaEnVivo({ titulo, modo, desde, copy, canal, imagen }: EtapaEnVivoProps) {
  const [ahora, setAhora] = useState(desde);

  useEffect(() => {
    const intervalo = setInterval(() => setAhora(Date.now()), 250);
    return () => clearInterval(intervalo);
  }, []);

  const segundos = Math.max(0, Math.floor((ahora - desde) / 1000));

  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
      <div className="mb-8 max-w-3xl">
        <p className="rotulo mb-2 text-tinta-suave">Paso 2 de 3</p>
        <h1 ref={titulo} tabIndex={-1} className="text-3xl leading-[0.95] font-black uppercase sm:text-5xl">
          Simulador de impacto en vivo
        </h1>
      </div>

      <div className="grid gap-8 lg:grid-cols-12">
        <section
          aria-label="Estado de la simulación"
          className="sobre-negro flex flex-col justify-between gap-6 border-2 border-tinta bg-tinta p-6 text-papel sombra-dura lg:col-span-5"
        >
          <p role="status" className="text-2xl leading-tight font-black uppercase">
            Simulando 6 personas en paralelo
            <span aria-hidden className="text-neon motion-safe:animate-parpadeo">
              _
            </span>
          </p>
          <p className="text-6xl font-black text-neon tabular-nums" aria-label={`${segundos} segundos transcurridos`}>
            {reloj(segundos)}
          </p>
          <p className="text-sm text-papel/75">
            {modo === "mock"
              ? "Modo demo: la simulación de ejemplo cargará en unos segundos."
              : "Primero se generan 6 identidades sintéticas del panel y luego cada una evalúa la pieza de forma independiente. Toma de 2 a 3 minutos; la pantalla avanzará automáticamente."}
          </p>
        </section>

        <section aria-label="Pieza en evaluación" className="border-2 border-tinta bg-papel sombra-dura lg:col-span-7">
          <p className="rotulo border-b-2 border-tinta px-4 py-3">{NOMBRE_DEL_CANAL[canal]}</p>
          <div className="space-y-4 p-4">
            {imagen &&
              (esTipoVideo(imagen.archivo.type) ? (
                <video src={imagen.url} controls className="max-h-64 border-2 border-tinta bg-black" />
              ) : (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={imagen.url} alt="Arte visual de la pieza" className="max-h-64 border-2 border-tinta object-contain" />
              ))}
            <p lang="es" className="text-base leading-relaxed whitespace-pre-line">
              {copy}
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
