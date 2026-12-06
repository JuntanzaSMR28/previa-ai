import type { Categoria } from "./estados";
import type { Consecuencia } from "./tipos";

/**
 * Los sellos técnicos del dossier en español latino profesional.
 */
export const SELLO_DE_CATEGORIA: Record<Categoria, string> = {
  compra: "Tracción / Actúa",
  friccion: "Fricción / Cautela",
  sin_atencion: "Sin Atención",
};

export const SELLO: Record<Consecuencia, string> = {
  actua: "Tracción / Actúa",
  desconfia: "Fricción / Desconfianza",
  se_va_callado: "Fricción / Salida silenciosa",
  reclama: "Fricción / Reclamo público",
  ni_lo_vio: "Sin Atención / No se detuvo",
  lo_ignora: "Sin Atención / Pasó de largo",
};
