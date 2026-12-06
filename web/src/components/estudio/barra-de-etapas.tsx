import type { ModoDelMotor } from "@/lib/previa/tipos";

export type Etapa = 1 | 2 | 3;

const ETAPAS: { numero: Etapa; nombre: string }[] = [
  { numero: 1, nombre: "Briefing" },
  { numero: 2, nombre: "Impacto en vivo" },
  { numero: 3, nombre: "Dossier" },
];

type BarraDeEtapasProps = {
  etapa: Etapa;
  modo: ModoDelMotor;
};

/**
 * La barra superior: la marca, el modo del motor y el avance por las tres etapas. Lo hecho va en
 * negro, la etapa actual en neón y lo que falta en papel; el texto dice lo mismo sin depender del color.
 */
export function BarraDeEtapas({ etapa, modo }: BarraDeEtapasProps) {
  return (
    <header className="border-b-2 border-tinta bg-papel">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 pt-3 sm:px-6">
        <p className="text-xl font-black tracking-tight uppercase">
          Previa<span className="text-tinta-tenue">.ai</span>
        </p>
        <p className="rotulo hidden text-tinta-suave sm:block">Estudio de Grupos Focales Sintéticos</p>
        <p
          className={`rotulo ml-auto border-2 border-tinta px-2.5 py-1 ${modo === "mock" ? "bg-ambar" : "bg-neon"}`}
          title={
            modo === "mock"
              ? "No se invoca el motor de IA: cualquier brief devuelve la simulación de ejemplo."
              : "Ejecuta el motor real con APIs de IA: cada análisis y simulación tiene cargo."
          }
        >
          {modo === "mock" ? "Modo demo · sin costo" : "Motor en vivo"}
        </p>
      </div>

      {/* Un indicador y no una navegación: no hay enlaces, así que no es un landmark nav. */}
      <div role="group" aria-label="Progreso de la simulación" className="mx-auto max-w-7xl px-4 pt-3 pb-4 sm:px-6">
        <p className="rotulo mb-2" aria-live="polite">
          Paso {etapa} de 3
        </p>
        <ol className="grid grid-cols-3 gap-1.5">
          {ETAPAS.map(({ numero, nombre }) => {
            const hecha = numero < etapa;
            const actual = numero === etapa;
            return (
              <li key={numero} aria-current={actual ? "step" : undefined}>
                <span
                  aria-hidden
                  className={`block h-2.5 border-2 border-tinta ${hecha ? "bg-tinta" : actual ? "bg-neon" : "bg-papel"}`}
                />
                <span className={`rotulo mt-1.5 block min-h-[2lh] sm:min-h-0 ${actual ? "text-tinta" : "text-tinta-tenue"}`}>
                  0{numero} {nombre}
                  <span className="sr-only">{hecha ? " (completado)" : actual ? " (actual)" : ""}</span>
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </header>
  );
}
