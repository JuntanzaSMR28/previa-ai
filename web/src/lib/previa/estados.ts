import type { Consecuencia, Reaccion } from "./tipos";

/**
 * Cómo se ve cada consecuencia en el cockpit. El motor distingue seis; la agencia lee
 * cuatro colores en las cartas y tres categorías en el tablero (definido el 03/10/2026).
 */

/** El color de la carta: coincide con los tokens de globals.css (`border-actua`, `text-ni-lo-vio`...). */
export type Estado = "actua" | "desconfia" | "reclama" | "ni-lo-vio";

/** Las tres categorías del tablero ejecutivo. */
export type Categoria = "compra" | "friccion" | "sin_atencion";

export const ESTADO: Record<Consecuencia, Estado> = {
  actua: "actua",
  desconfia: "desconfia",
  se_va_callado: "desconfia",
  reclama: "reclama",
  ni_lo_vio: "ni-lo-vio",
  lo_ignora: "ni-lo-vio",
};

export const NOMBRE_DEL_ESTADO: Record<Estado, string> = {
  actua: "Actúa",
  desconfia: "Desconfía",
  reclama: "Reclama",
  "ni-lo-vio": "Ni lo vio",
};

export const CATEGORIA: Record<Consecuencia, Categoria> = {
  actua: "compra",
  desconfia: "friccion",
  se_va_callado: "friccion",
  reclama: "friccion",
  ni_lo_vio: "sin_atencion",
  lo_ignora: "sin_atencion",
};

export const NOMBRE_DE_LA_CATEGORIA: Record<Categoria, string> = {
  compra: "Compra",
  friccion: "Fricción",
  sin_atencion: "Sin atención",
};

export interface Balance extends Record<Categoria, number> {
  /** Cuántas reacciones hay; puede ser menos que el grupo si alguien no se pudo simular. */
  total: number;
}

/** Cuántas personas cayeron en cada categoría del tablero. */
export function balance(reacciones: Reaccion[]): Balance {
  const cuenta: Balance = { compra: 0, friccion: 0, sin_atencion: 0, total: reacciones.length };
  for (const reaccion of reacciones) {
    cuenta[CATEGORIA[reaccion.consecuencia]] += 1;
  }
  return cuenta;
}
