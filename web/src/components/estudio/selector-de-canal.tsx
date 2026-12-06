import { useId } from "react";
import { NOMBRE_DEL_CANAL } from "@/lib/previa/briefing";
import { CANALES, FORMATOS_POR_CANAL, type Canal } from "@/lib/previa/tipos";

type SelectorDeCanalProps = {
  canal: Canal;
  alCambiarCanal: (canal: Canal) => void;
  formato: string;
  alCambiarFormato: (formato: string) => void;
  esPauta: boolean;
  alCambiarEsPauta: (esPauta: boolean) => void;
};

/**
 * Selector compacto de Canal, Distribución (Pago vs Orgánico) y Formato.
 * Usa listas desplegables y un control segmentado alineado para ahorrar espacio vertical.
 */
export function SelectorDeCanal({
  canal,
  alCambiarCanal,
  formato,
  alCambiarFormato,
  esPauta,
  alCambiarEsPauta,
}: SelectorDeCanalProps) {
  const idCanal = useId();
  const idFormato = useId();

  const formatosDisponibles = FORMATOS_POR_CANAL[canal] ?? [];
  const formatosFiltrados = formatosDisponibles.filter((f) => f.esPauta === esPauta);
  const listaFormatos = formatosFiltrados.length > 0 ? formatosFiltrados : formatosDisponibles;
  const formatoActivo = listaFormatos.find((f) => f.id === formato) ?? listaFormatos[0];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        {/* 1. Canal en lista desplegable */}
        <div>
          <label htmlFor={idCanal} className="rotulo mb-1.5 block text-xs font-bold uppercase text-tinta">
            Canal
          </label>
          <select
            id={idCanal}
            value={canal}
            onChange={(e) => alCambiarCanal(e.target.value as Canal)}
            className="h-11 w-full border-2 border-tinta bg-papel px-3 text-sm font-semibold text-tinta"
          >
            {CANALES.map((item) => (
              <option key={item} value={item}>
                {NOMBRE_DEL_CANAL[item]}
              </option>
            ))}
          </select>
        </div>

        {/* 2. Distribución: Pago (Pauta) vs Orgánico en control segmentado parejo */}
        <fieldset>
          <legend className="rotulo mb-1.5 block text-xs font-bold uppercase text-tinta">
            Distribución
          </legend>
          <div className="grid h-11 grid-cols-2 border-2 border-tinta bg-papel">
            <button
              type="button"
              aria-pressed={esPauta}
              onClick={() => alCambiarEsPauta(true)}
              className={`cursor-pointer text-xs font-bold uppercase tracking-wide transition-colors ${
                esPauta ? "bg-tinta text-neon" : "bg-papel text-tinta hover:bg-papel-hundido"
              }`}
            >
              Pago (Pauta)
            </button>
            <button
              type="button"
              aria-pressed={!esPauta}
              onClick={() => alCambiarEsPauta(false)}
              className={`cursor-pointer border-l-2 border-tinta text-xs font-bold uppercase tracking-wide transition-colors ${
                !esPauta ? "bg-tinta text-papel" : "bg-papel text-tinta hover:bg-papel-hundido"
              }`}
            >
              Orgánico
            </button>
          </div>
        </fieldset>
      </div>

      {/* 3. Formato específico en lista desplegable */}
      <div>
        <label htmlFor={idFormato} className="rotulo mb-1.5 block text-xs font-bold uppercase text-tinta">
          Formato en {NOMBRE_DEL_CANAL[canal]}
        </label>
        <select
          id={idFormato}
          value={formatoActivo?.id ?? formato}
          onChange={(e) => alCambiarFormato(e.target.value)}
          className="h-11 w-full border-2 border-tinta bg-papel px-3 text-sm font-medium text-tinta"
        >
          {listaFormatos.map((fmt) => (
            <option key={fmt.id} value={fmt.id}>
              {fmt.nombre}
            </option>
          ))}
        </select>
        {formatoActivo && (
          <p className="mt-2 text-xs leading-relaxed text-tinta-suave">
            {formatoActivo.criterio}
          </p>
        )}
      </div>
    </div>
  );
}
