"use client";

import { AlertTriangle, Bot, Plus, RotateCcw, X } from "lucide-react";
import { useId, useState } from "react";
import { Bloque } from "@/components/sistema/bloque";
import { Boton } from "@/components/sistema/boton";
import type { Falla } from "@/lib/previa/fallas";
import type { Costo, ExpedienteMarca, ModoDelMotor, Propuesta, ZonaDelPanel } from "@/lib/previa/tipos";
import { AvisoDeFalla } from "./aviso-de-falla";
import { TarjetaReputacion } from "./tarjeta-reputacion";

export type Estrategia =
  | { fase: "inactiva" }
  | { fase: "pensando" }
  | { fase: "lista"; modo: ModoDelMotor; costo: Costo }
  | { fase: "fallida"; falla: Falla };

type AgenteEstrategaProps = {
  estrategia: Estrategia;
  propuesta: Propuesta | null;
  /** La propuesta se hizo con otro copy, canal o formato. */
  vencida: boolean;
  /** Lo que falta para poder analizar (vacío si se puede). */
  faltaParaAnalizar: string[];
  publico: string;
  /** La marca que escribió la agencia en el brief (vacía si no escribió ninguna): es la que se simula. */
  marcaEscrita: string;
  ciudadSemilla: string;
  enfoqueNse: string;
  afinidad?: "mixto" | "afines" | "frio";
  zonasEditadas: ZonaDelPanel[] | null;
  reputacion?: ExpedienteMarca | null;
  refrescandoReputacion?: boolean;
  alRefrescarReputacion?: () => void;
  modo: ModoDelMotor;
  alAnalizar: () => void;
  alCambiarPublico: (publico: string) => void;
  alCambiarCiudadSemilla: (ciudad: string) => void;
  alCambiarEnfoqueNse: (enfoque: string) => void;
  alCambiarAfinidad?: (afinidad: "mixto" | "afines" | "frio") => void;
  alCambiarZonas: (zonas: ZonaDelPanel[] | null) => void;
};

const CIUDADES_PREDETERMINADAS = [
  { id: "auto", nombre: "Autodetectar por IA" },
  { id: "Medellín", nombre: "Medellín" },
  { id: "Bogotá", nombre: "Bogotá D.C." },
  { id: "Cali", nombre: "Cali" },
  { id: "Barranquilla", nombre: "Barranquilla" },
  { id: "Nacional", nombre: "Colombia (Nacional)" },
];

const ENFOQUES_NSE = [
  { id: "todos", nombre: "Transversal / Todos (NSE 1-6)" },
  { id: "masivo", nombre: "Masivo (NSE 2-3)" },
  { id: "medio", nombre: "Clase Media (NSE 3-4)" },
  { id: "premium", nombre: "Alto / Premium (NSE 5-6)" },
];

const AFINIDADES_MARCA: { id: "mixto" | "afines" | "frio"; nombre: string }[] = [
  { id: "mixto", nombre: "Mercado real / Mixto (según reconocimiento)" },
  { id: "afines", nombre: "Clientes y público afín (orgánico / remarketing)" },
  { id: "frio", nombre: "Público frío (tráfico nuevo / adquisición)" },
];

/** Distribuye exactamente 6 personas de manera equitativa entre las zonas activas. */
function equilibrarZonasASeis(zonas: ZonaDelPanel[]): ZonaDelPanel[] {
  if (zonas.length === 0) return zonas;
  const n = zonas.length;
  const base = Math.floor(6 / n);
  const resto = 6 % n;
  return zonas.map((z, i) => ({
    ...z,
    personas: Math.max(1, base + (i < resto ? 1 : 0)),
  }));
}

function Estado({ estrategia, vencida }: { estrategia: Estrategia; vencida: boolean }) {
  const [texto, relleno] =
    estrategia.fase === "pensando"
      ? ["Analizando", "bg-ambar"]
      : estrategia.fase === "fallida"
        ? ["Error", "bg-coral"]
        : estrategia.fase === "lista"
          ? vencida
            ? ["Desactualizado", "bg-ambar"]
            : ["Panel listo", "bg-neon"]
          : ["En espera", "bg-papel"];
  return (
    <span className={`rotulo inline-flex items-center gap-1.5 border-2 border-papel px-2 py-0.5 text-tinta ${relleno}`}>
      {texto}
      {estrategia.fase === "pensando" && (
        <span aria-hidden className="motion-safe:animate-parpadeo">
          _
        </span>
      )}
    </span>
  );
}

function Rotulo({ children }: { children: string }) {
  return <p className="rotulo mb-1.5 text-neon">{children}</p>;
}

function anuncio(estrategia: Estrategia, propuesta: Propuesta | null, vencida: boolean, total: number, zonasCount: number): string {
  if (estrategia.fase === "pensando") return "Estratega: analizando la pieza y el formato.";
  if (estrategia.fase !== "lista" || !propuesta) return "";
  if (vencida) return "Propuesta desactualizada: el copy, canal o formato cambiaron.";
  return `Panel listo: ${total} personas en ${propuesta.ciudad}, distribuidas en ${zonasCount} zonas.`;
}

function costoLegible({ usd, llamadas }: Costo): string {
  return `US$${usd.toFixed(3)} · ${llamadas} ${llamadas === 1 ? "llamada" : "llamadas"}`;
}

function mismaMarca(escrita: string, detectada: string | null): boolean {
  return detectada !== null && detectada.toLowerCase().includes(escrita.toLowerCase());
}

/**
 * Agente Estratega (Copiloto de Planificación Demográfica):
 * Analiza el copy, el arte y el canal para deducir el público objetivo (cerrado para evitar
 * manipulación ciega de prompts) y abre exclusivamente el control sobre la segmentación
 * demográfica real: Plaza/Ciudad, Estratos (NSE) y distribución de barrios/zonas.
 */
export function AgenteEstratega({
  estrategia,
  propuesta,
  vencida,
  faltaParaAnalizar,
  publico: _publico,
  marcaEscrita,
  ciudadSemilla,
  enfoqueNse,
  afinidad = "mixto",
  zonasEditadas,
  reputacion,
  refrescandoReputacion,
  alRefrescarReputacion,
  modo,
  alAnalizar,
  alCambiarPublico: _alCambiarPublico,
  alCambiarCiudadSemilla,
  alCambiarEnfoqueNse,
  alCambiarAfinidad,
  alCambiarZonas,
}: AgenteEstrategaProps) {
  const idDeLaNota = useId();
  const idCiudad = useId();
  const idNse = useId();
  const idAfinidad = useId();
  const pensando = estrategia.fase === "pensando";

  // Estado para el formulario inline de agregar nueva zona
  const [mostrandoAgregarZona, setMostrandoAgregarZona] = useState(false);
  const [nuevaZonaNombre, setNuevaZonaNombre] = useState("");
  const [nuevoNse, setNuevoNse] = useState(3);
  const [nuevasPersonas, setNuevasPersonas] = useState(1);

  // Las zonas activas son las editadas o las de la propuesta original del agente
  const zonasActivas: ZonaDelPanel[] = zonasEditadas ?? propuesta?.zonas ?? [];
  const totalPersonas = zonasActivas.reduce((suma, z) => suma + z.personas, 0);

  const marca = marcaEscrita.trim();
  const otraMarca = Boolean(propuesta && marca && !mismaMarca(marca, propuesta.marca));

  function eliminarZona(indice: number) {
    if (zonasActivas.length <= 1) {
      alert("El panel debe tener al menos una zona geográfica.");
      return;
    }
    const nuevas = zonasActivas.filter((_, i) => i !== indice);
    // Auto-equilibrar a 6 personas al eliminar una zona para no dejar el panel descuadrado
    alCambiarZonas(equilibrarZonasASeis(nuevas));
  }

  function agregarZona() {
    const nombre = nuevaZonaNombre.trim();
    if (!nombre) return;
    const nueva: ZonaDelPanel = {
      zona: nombre,
      nse: nuevoNse,
      personas: nuevasPersonas,
      perfil: `Población de ${nombre} (NSE ${nuevoNse})`,
    };
    const listaExtendida = [...zonasActivas, nueva];
    // Equilibrar automáticamente el panel para que sume exactamente 6 personas
    alCambiarZonas(equilibrarZonasASeis(listaExtendida));
    setNuevaZonaNombre("");
    setNuevoNse(3);
    setNuevasPersonas(1);
    setMostrandoAgregarZona(false);
  }

  return (
    <Bloque tono="negro" titulo="Agente Estratega (IA)" accion={<Estado estrategia={estrategia} vencida={vencida} />}>
      <div className="space-y-5">
        <div className="flex gap-3">
          <Bot className="mt-0.5 size-5 shrink-0 text-neon" strokeWidth={2} aria-hidden />
          <p className="text-sm text-papel/85">
            Analiza el copy y el formato para determinar el público objetivo y la plaza comercial.
            Tú calibras la segmentación demográfica: ciudad, estratos socioeconómicos y distribución barrial.
          </p>
        </div>

        {/* 1. Control Demográfico: Semillas de Segmentación (Abierto al usuario) */}
        <div className="border border-papel/20 bg-papel/5 p-3.5 space-y-3">
          <p className="rotulo text-xs text-neon uppercase font-bold tracking-wider">
            Segmentación demográfica del mercado
          </p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor={idCiudad} className="rotulo mb-1 block text-xs text-papel/80">
                Plaza / Ciudad:
              </label>
              <select
                id={idCiudad}
                value={ciudadSemilla}
                onChange={(e) => alCambiarCiudadSemilla(e.target.value)}
                disabled={pensando}
                className="w-full border-2 border-papel/40 bg-tinta px-2.5 py-1.5 text-xs text-papel focus-visible:outline-neon"
              >
                {CIUDADES_PREDETERMINADAS.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor={idNse} className="rotulo mb-1 block text-xs text-papel/80">
                Enfoque de Estrato (NSE):
              </label>
              <select
                id={idNse}
                value={enfoqueNse}
                onChange={(e) => alCambiarEnfoqueNse(e.target.value)}
                disabled={pensando}
                className="w-full border-2 border-papel/40 bg-tinta px-2.5 py-1.5 text-xs text-papel focus-visible:outline-neon"
              >
                {ENFOQUES_NSE.map((nse) => (
                  <option key={nse.id} value={nse.id}>
                    {nse.nombre}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {alCambiarAfinidad && (
            <div className="mt-3">
              <label htmlFor={idAfinidad} className="rotulo mb-1 block text-xs text-papel/80">
                Afinidad con la marca:
              </label>
              <select
                id={idAfinidad}
                value={afinidad}
                onChange={(e) => alCambiarAfinidad(e.target.value as "mixto" | "afines" | "frio")}
                disabled={pensando}
                className="w-full border-2 border-papel/40 bg-tinta px-2.5 py-1.5 text-xs text-papel focus-visible:outline-neon"
              >
                {AFINIDADES_MARCA.map((op) => (
                  <option key={op.id} value={op.id}>
                    {op.nombre}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* Botón de Análisis */}
        <div className="space-y-2">
          <Boton
            variante="invertido"
            className="w-full aria-disabled:cursor-progress"
            onClick={pensando ? undefined : alAnalizar}
            disabled={!pensando && faltaParaAnalizar.length > 0}
            aria-disabled={pensando || undefined}
            aria-describedby={idDeLaNota}
          >
            {pensando ? "Analizando pieza publicitaria..." : propuesta ? "Volver a analizar pieza" : "Analizar pieza con IA"}
          </Boton>
          <p id={idDeLaNota} className="text-xs text-papel/70">
            {faltaParaAnalizar.length > 0
              ? faltaParaAnalizar.join(" ")
              : modo === "mock"
                ? "Modo demo: genera la propuesta de muestra para cualquier copy sin consumo de API."
                : "Con cargo: 1 llamada al modelo principal del motor (~US$0.02), con autocorrección si se requiere."}
          </p>
        </div>

        <p role="status" className="sr-only">
          {anuncio(estrategia, propuesta, vencida, totalPersonas, zonasActivas.length)}
        </p>

        {estrategia.fase === "fallida" && (
          <AvisoDeFalla
            titulo="El estratega no pudo completar el análisis."
            falla={estrategia.falla}
            tarea="estratega"
            tono="negro"
          />
        )}

        {propuesta && (
          <div aria-busy={pensando || undefined} className="space-y-5">
            {pensando && (
              <p className="border-2 border-papel bg-ambar p-3 text-sm font-semibold text-tinta">
                Actualizando propuesta. La mostrada a continuación corresponde al análisis previo.
              </p>
            )}
            {estrategia.fase === "lista" && estrategia.modo === "real" && (
              <p className="rotulo text-papel/70">Costo de este análisis: {costoLegible(estrategia.costo)}</p>
            )}
            {vencida && (
              <p className="border-2 border-ambar p-3 text-sm text-papel">
                El copy, canal o formato cambiaron desde esta propuesta. Vuelve a ejecutar el estratega antes de lanzar la simulación.
              </p>
            )}

            {/* Alerta de Media Planning y compatibilidad de formato */}
            {propuesta.alerta_formato && (
              <div className="border-2 border-ambar bg-ambar/15 p-3 text-papel">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-ambar" />
                  <div>
                    <p className="rotulo text-xs font-bold uppercase text-ambar">
                      Alerta de Planificación de Medios
                    </p>
                    <p className="mt-1 text-xs font-medium leading-relaxed text-papel/95 sm:text-sm">
                      {propuesta.alerta_formato}
                    </p>
                  </div>
                </div>
              </div>
            )}

            <dl className="grid gap-4 sm:grid-cols-2">
              <div>
                <dt className="rotulo mb-1 text-neon">Plaza Asignada</dt>
                <dd lang="es" className="font-semibold text-papel">
                  {propuesta.ciudad}
                </dd>
              </div>
              <div>
                <dt className="rotulo mb-1 text-neon">{otraMarca ? "Marca asignada" : "Marca detectada"}</dt>
                {otraMarca ? (
                  <dd className="font-semibold text-papel">
                    <span lang="es">{marca}</span>
                    <span className="block text-xs font-normal text-papel/80">
                      Escrita en el brief. El estratega leyó{" "}
                      {propuesta.marca ? <span lang="es">{propuesta.marca}</span> : "ninguna marca en el copy"}.
                    </span>
                  </dd>
                ) : (
                  <dd lang={propuesta.marca ? "es" : undefined} className="font-semibold text-papel">
                    {propuesta.marca ?? "Ninguna detectada"}
                  </dd>
                )}
              </div>
            </dl>

            {/* 2. Control Demográfico: Chips Interactivos de Zonas y Estratos (Abierto al usuario) */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <Rotulo>{`Distribución demográfica · ${totalPersonas} / 6 personas`}</Rotulo>
                {zonasEditadas !== null && (
                  <button
                    type="button"
                    onClick={() => alCambiarZonas(null)}
                    className="inline-flex items-center gap-1 text-xs text-neon underline hover:text-papel"
                  >
                    <RotateCcw className="size-3" />
                    Restablecer
                  </button>
                )}
              </div>

              {totalPersonas !== 6 && (
                <div className="mb-3 flex items-center justify-between border-2 border-ambar bg-ambar/20 p-2 text-xs text-papel">
                  <span>⚠️ El grupo debe sumar 6 personas (actual: {totalPersonas}).</span>
                  <button
                    type="button"
                    onClick={() => alCambiarZonas(equilibrarZonasASeis(zonasActivas))}
                    className="font-bold text-neon underline hover:text-papel ml-2"
                  >
                    Equilibrar a 6
                  </button>
                </div>
              )}

              {/* Chips de Zonas */}
              <div className="flex flex-wrap gap-2">
                {zonasActivas.map((z, idx) => (
                  <div
                    key={`${z.zona}-${idx}`}
                    className="group inline-flex items-center gap-1.5 border-2 border-papel bg-tinta px-2.5 py-1.5 text-xs text-papel shadow-sm"
                  >
                    <span className="font-bold text-neon">×{z.personas}</span>
                    <span className="font-semibold">{z.zona}</span>
                    {z.nse && (
                      <span className="border border-papel/40 bg-papel/10 px-1 py-0.2 text-[10px] text-papel/80">
                        NSE {z.nse}
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={() => eliminarZona(idx)}
                      title={`Eliminar zona ${z.zona}`}
                      className="ml-1 text-papel/60 hover:text-coral transition-colors"
                    >
                      <X className="size-3.5" />
                      <span className="sr-only">Eliminar {z.zona}</span>
                    </button>
                  </div>
                ))}

                <button
                  type="button"
                  onClick={() => setMostrandoAgregarZona(!mostrandoAgregarZona)}
                  className="inline-flex items-center gap-1 border-2 border-dashed border-neon bg-tinta px-2.5 py-1.5 text-xs font-bold uppercase tracking-wider text-neon hover:bg-neon hover:text-tinta transition-colors"
                >
                  <Plus className="size-3.5" />
                  {mostrandoAgregarZona ? "Cerrar" : "Agregar zona"}
                </button>
              </div>

              {/* Formulario Inline para Agregar Zona */}
              {mostrandoAgregarZona && (
                <div className="mt-3 border-2 border-neon bg-tinta p-3 space-y-3">
                  <p className="rotulo text-xs font-bold text-neon uppercase">Nueva zona o barrio</p>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                    <div className="sm:col-span-1">
                      <label className="rotulo block text-[11px] text-papel/80 mb-1">Nombre:</label>
                      <input
                        type="text"
                        value={nuevaZonaNombre}
                        onChange={(e) => setNuevaZonaNombre(e.target.value)}
                        placeholder="Ej. Envigado"
                        className="w-full border border-papel/50 bg-papel/10 px-2 py-1 text-xs text-papel focus-visible:outline-neon"
                      />
                    </div>
                    <div>
                      <label className="rotulo block text-[11px] text-papel/80 mb-1">Estrato (NSE):</label>
                      <select
                        value={nuevoNse}
                        onChange={(e) => setNuevoNse(Number(e.target.value))}
                        className="w-full border border-papel/50 bg-tinta px-2 py-1 text-xs text-papel focus-visible:outline-neon"
                      >
                        {[1, 2, 3, 4, 5, 6].map((num) => (
                          <option key={num} value={num}>
                            Estrato {num}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="rotulo block text-[11px] text-papel/80 mb-1">Personas:</label>
                      <input
                        type="number"
                        min={1}
                        max={6}
                        value={nuevasPersonas}
                        onChange={(e) => setNuevasPersonas(Math.max(1, Math.min(6, Number(e.target.value))))}
                        className="w-full border border-papel/50 bg-papel/10 px-2 py-1 text-xs text-papel focus-visible:outline-neon"
                      />
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={agregarZona}
                      disabled={!nuevaZonaNombre.trim()}
                      className="border border-neon bg-neon px-3 py-1 text-xs font-bold uppercase text-tinta disabled:opacity-40"
                    >
                      Añadir y equilibrar
                    </button>
                    <button
                      type="button"
                      onClick={() => setMostrandoAgregarZona(false)}
                      className="border border-papel/40 px-2.5 py-1 text-xs text-papel/80 hover:text-papel"
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* 3. Perfil de Audiencia (Cerrado / Determinado por IA) */}
            <div className="border border-papel/25 bg-papel/5 p-3.5 space-y-1">
              <Rotulo>Público objetivo analizado</Rotulo>
              <p lang="es" className="text-xs sm:text-sm font-medium leading-relaxed text-papel/95">
                {propuesta.publico}
              </p>
              <p className="mt-1 text-[11px] text-papel/60">
                Determinado automáticamente por la IA según la oferta y el canal. La segmentación se calibra mediante las zonas demográficas y estratos.
              </p>
            </div>

            {/* 4. Memoria Viva y Pulso de Marca en Redes Sociales */}
            {(propuesta.reputacion || reputacion) && (
              <TarjetaReputacion
                expediente={(propuesta.reputacion || reputacion)!}
                alRefrescar={alRefrescarReputacion}
                cargando={refrescandoReputacion}
              />
            )}

            {/* Criterios del estratega */}
            <div>
              <Rotulo>Criterios del panel</Rotulo>
              <ul lang="es" className="list-disc space-y-1 pl-5 text-sm text-papel/90 marker:text-neon">
                {propuesta.razones.map((razon, indice) => (
                  <li key={indice}>{razon}</li>
                ))}
              </ul>
            </div>

            {propuesta.dudas.length > 0 && (
              <div>
                <Rotulo>Preguntas abiertas del estratega</Rotulo>
                <ul lang="es" className="list-disc space-y-1 pl-5 text-sm text-papel/90 marker:text-ambar">
                  {propuesta.dudas.map((duda, indice) => (
                    <li key={indice}>{duda}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </Bloque>
  );
}
