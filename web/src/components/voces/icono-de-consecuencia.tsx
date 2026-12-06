import { CircleArrowRight, CircleCheck, CircleHelp, CircleMinus, EyeOff, Megaphone, type LucideIcon } from "lucide-react";
import type { Consecuencia } from "@/lib/previa/tipos";

/**
 * Una forma por consecuencia, además del color. El verde de «actúa» y el coral de «reclama»
 * casi no se distinguen con daltonismo rojo-verde (ΔE 4.6 medido con el validador de
 * paletas): con la forma, el estado nunca depende solo del color.
 */
const ICONOS: Record<Consecuencia, LucideIcon> = {
  actua: CircleCheck,
  desconfia: CircleHelp,
  se_va_callado: CircleMinus,
  reclama: Megaphone,
  ni_lo_vio: EyeOff,
  lo_ignora: CircleArrowRight,
};

type IconoDeConsecuenciaProps = {
  consecuencia: Consecuencia;
  className?: string;
};

/** Decorativo: siempre va junto a la etiqueta escrita. Toma el color del estado (`text-estado`). */
export function IconoDeConsecuencia({ consecuencia, className = "size-3.5" }: IconoDeConsecuenciaProps) {
  const Icono = ICONOS[consecuencia];
  return <Icono aria-hidden strokeWidth={2} className={`shrink-0 text-estado ${className}`} />;
}
