import { ESTADO, type Estado } from "./estados";
import type { Consecuencia, Persona, Reaccion, RespuestaDelMotor } from "./tipos";

/** Una persona del grupo con lo que hizo frente a la pieza: lo que pinta cada carta. */
export interface Voz {
  persona: Persona;
  /** `null` si no se pudo simular. */
  reaccion: Reaccion | null;
  /** Si no se pudo simular, el motivo. */
  falla: string | null;
  /** El color de la carta; `null` si no se pudo simular. */
  estado: Estado | null;
}

/**
 * Junta cada persona del grupo con su reacción, en el orden del grupo.
 *
 * Quien no se pudo simular igual tiene carta, con el motivo: el motor nunca rellena una
 * reacción en silencio y la interfaz tampoco la esconde.
 */
export function armarVoces({ grupo, simulacion }: Pick<RespuestaDelMotor, "grupo" | "simulacion">): Voz[] {
  const reacciones = new Map(simulacion.reacciones.map((reaccion) => [reaccion.persona, reaccion]));
  return grupo.personas.map((persona) => {
    const reaccion = reacciones.get(persona.nombre) ?? null;
    return {
      persona,
      reaccion,
      falla: reaccion ? null : (simulacion.fallas[persona.nombre] ?? "El motor no devolvió su reacción."),
      estado: reaccion ? ESTADO[reaccion.consecuencia] : null,
    };
  });
}

/**
 * Lo que hizo, en corto, para el chip de la carta. Es más preciso que el color: quien se va
 * callado tiene la carta ámbar, igual que quien desconfía. La frase completa viene del motor
 * (`etiquetas.consecuencias`) y va en el expediente.
 */
export const LO_QUE_HIZO: Record<Consecuencia, string> = {
  actua: "Actúa",
  desconfia: "Desconfía",
  se_va_callado: "Se va callado",
  reclama: "Reclama",
  ni_lo_vio: "Ni lo vio",
  lo_ignora: "Siguió de largo",
};

// Las partículas no cuentan para las iniciales: "María del Carmen" es MC, no MD.
const PARTICULAS = new Set(["de", "del", "la", "las", "los", "y"]);

/** Las iniciales del avatar provisional: "Luz Marina" → "LM", "Julián" → "J". */
export function iniciales(nombre: string): string {
  return nombre
    .trim()
    .split(/\s+/)
    .filter((palabra) => palabra && !PARTICULAS.has(palabra.toLocaleLowerCase("es")))
    .slice(0, 2)
    .map((palabra) => Array.from(palabra)[0])
    .join("")
    .toLocaleUpperCase("es");
}

/**
 * Dónde vive, para la carta: "Manrique, Medellín". Los grupos guardados antes de que el
 * motor pidiera barrio y ciudad aparte no los traen; para esos queda su entorno tal cual.
 */
export function lugarDe(persona: Persona): string {
  const { barrio, ciudad } = persona;
  if (barrio && ciudad) return barrio === ciudad ? ciudad : `${barrio}, ${ciudad}`;
  return barrio || ciudad || persona.contexto.entorno;
}

const EN_PALABRAS = ["Ninguna", "Una", "Dos", "Tres", "Cuatro", "Cinco", "Seis", "Siete", "Ocho"];

/** "Seis personas": los conteos en palabras, como habla el resto de Previa. */
export function cuantasPersonas(n: number): string {
  const numero = EN_PALABRAS[n] ?? String(n);
  return `${numero} ${n === 1 ? "persona" : "personas"}`;
}
