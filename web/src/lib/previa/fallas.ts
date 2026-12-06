import type { CodigoDeError } from "./tipos";

/**
 * Cómo se le explica al usuario una falla del motor o de la red.
 * 100% en español latino profesional.
 */

/** `red`: el navegador no pudo leer la respuesta (sin red, o el servidor se cayó a mitad). */
export type OrigenDeFalla = CodigoDeError | "red";

export interface Falla {
  codigo: OrigenDeFalla;
  /** El texto tal cual lo devolvió el motor o la ruta; vacío si la falla es de la red. */
  detalle: string;
}

/** Qué se estaba haciendo cuando falló: cambia lo que se puede haber cobrado. */
export type Tarea = "estratega" | "simulacion";

export interface FallaExplicada {
  mensaje: string;
  /** El texto del motor, para quien lo opera; `null` si no hay nada más que decir. */
  detalle: string | null;
}

const NO_CONFIGURADO =
  "El motor en vivo no está configurado: revisa la clave de API, el crédito y los modelos en el archivo .env en la raíz del repositorio. No hubo ningún cobro.";

const MENSAJES: Record<Tarea, Record<OrigenDeFalla, string>> = {
  estratega: {
    entrada: "El brief no se pudo procesar como fue enviado. Revisa el copy y el canal.",
    configuracion: NO_CONFIGURADO,
    modelo: "El modelo de IA no devolvió una propuesta utilizable. Intenta nuevamente: cada intento tiene cargo.",
    interno: "El motor se detuvo inesperadamente. El registro del servidor contiene los detalles.",
    red: "No se pudo conectar con el servidor. Verifica que la aplicación web siga ejecutándose.",
  },
  simulacion: {
    entrada: "El brief no se pudo procesar como fue enviado. Revisa el copy, el canal y el brief del público.",
    configuracion: NO_CONFIGURADO,
    modelo: "La simulación falló durante la ejecución. Parte de esta corrida ya fue facturada por el proveedor del modelo.",
    interno: "El motor se detuvo inesperadamente. El registro del servidor contiene los detalles.",
    red: "No se pudo conectar con el servidor. Verifica que la aplicación web siga ejecutándose.",
  },
};

export function explicarFalla(falla: Falla, tarea: Tarea): FallaExplicada {
  const detalle = falla.codigo === "red" ? "" : falla.detalle.trim();
  return { mensaje: MENSAJES[tarea][falla.codigo], detalle: detalle || null };
}
