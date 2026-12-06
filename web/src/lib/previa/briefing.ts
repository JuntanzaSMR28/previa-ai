import {
  FORMATOS_POR_CANAL,
  type Canal,
  type ExpedienteMarca,
  type PeticionEstratega,
  type PeticionSimular,
  type Propuesta,
  type ZonaDelPanel,
} from "./tipos";

/**
 * El brief del Paso 1: lo que la agencia o usuario carga antes de lanzar la simulación.
 * 100% en español latino nativo.
 */

/** Cómo se llama cada canal en los controles (el motor los conoce por su clave). */
export const NOMBRE_DEL_CANAL: Record<Canal, string> = {
  whatsapp: "WhatsApp",
  instagram: "Instagram",
  facebook: "Facebook",
  tiktok: "TikTok",
  linkedin: "LinkedIn",
  email: "Email Marketing",
  apps: "Publicidad en Apps",
};

/** Formato predeterminado al elegir un canal. */
export const FORMATO_POR_DEFECTO: Record<Canal, string> = {
  whatsapp: "directo_outbound",
  instagram: "reels_ad",
  facebook: "feed_ad",
  tiktok: "in_feed_ad",
  linkedin: "sponsored_content",
  email: "newsletter_promocional",
  apps: "banner_in_app",
};

export const TIPOS_DE_IMAGEN = ["image/png", "image/jpeg", "image/webp", "image/gif"] as const;
export const TIPOS_DE_VIDEO = ["video/mp4", "video/webm", "video/quicktime"] as const;
export const TIPOS_DE_MEDIA = [...TIPOS_DE_IMAGEN, ...TIPOS_DE_VIDEO] as const;
export const PESO_MAXIMO_EN_MB = 10;
export const PESO_MAXIMO_VIDEO_EN_MB = 25;
export const PESO_MAXIMO_DE_IMAGEN = PESO_MAXIMO_EN_MB * 1024 * 1024;
export const PESO_MAXIMO_DE_VIDEO = PESO_MAXIMO_VIDEO_EN_MB * 1024 * 1024;

export function esTipoVideo(tipo: string): boolean {
  return (TIPOS_DE_VIDEO as readonly string[]).includes(tipo);
}

/** Por qué no sirve una imagen, o `null` si sirve. */
export function problemaDeLaImagen(archivo: { type: string; size: number }): string | null {
  if (!(TIPOS_DE_IMAGEN as readonly string[]).includes(archivo.type)) {
    return "Usa una imagen PNG, JPG, WEBP o GIF.";
  }
  if (archivo.size > PESO_MAXIMO_DE_IMAGEN) {
    return `La imagen pesa ${pesoLegible(archivo.size)}; el límite máximo es ${PESO_MAXIMO_EN_MB} MB.`;
  }
  return null;
}

/** Valida imagen (hasta 10 MB) o video corto (MP4, WEBM, MOV hasta 25 MB). */
export function problemaDeMedia(archivo: { type: string; size: number }): string | null {
  if (esTipoVideo(archivo.type)) {
    if (archivo.size > PESO_MAXIMO_DE_VIDEO) {
      return `El video pesa ${pesoLegible(archivo.size)}; el límite máximo es ${PESO_MAXIMO_VIDEO_EN_MB} MB.`;
    }
    return null;
  }
  if ((TIPOS_DE_IMAGEN as readonly string[]).includes(archivo.type)) {
    return problemaDeLaImagen(archivo);
  }
  return "Usa una imagen (PNG, JPG, WEBP, GIF) o un video corto (MP4, WEBM, MOV).";
}

/** «2.4 MB», «512 KB». */
export function pesoLegible(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export interface Briefing {
  copy: string;
  canal: Canal;
  formato: string;
  esPauta: boolean;
  ciudadSemilla: string;
  enfoqueNse: string;
  tieneImagen: boolean;
  /** Lo que muestra la imagen, en palabras: es lo único de la imagen que lee el panel. */
  visual: string;
  /** Pista opcional de marca, si el copy no la dice. */
  marca: string;
  /** Quién publica o envía la pieza (ej. cuenta oficial, anuncio de negocio nuevo). */
  emisor?: string;
  /** Citas o reseñas reales anonimizadas (una por línea) para anclar al panel. */
  citasReales?: string;
  /** Temperatura/afinidad de la audiencia con la marca ("mixto" | "afines" | "frio"). */
  afinidad?: "mixto" | "afines" | "frio";
  propuesta: Propuesta | null;
  /** Expediente de reputación y memoria viva de la marca en redes sociales */
  reputacion: ExpedienteMarca | null;
  /** El público que se va a simular: arranca como el de la propuesta y la agencia lo puede editar. */
  publico: string;
  /** Zonas editadas interactivamente por el usuario (o null si toma las del agente). */
  zonasEditadas: ZonaDelPanel[] | null;
  /** Con qué copy, canal y formato se hizo la propuesta: si cambiaron, la propuesta ya no vale. */
  propuestaPara: { copy: string; canal: Canal; formato: string } | null;
}

/** Si la propuesta del estratega se hizo con otro copy, canal o formato. */
export function propuestaVencida(brief: Briefing): boolean {
  if (!brief.propuesta || !brief.propuestaPara) return false;
  return (
    brief.propuestaPara.copy.trim() !== brief.copy.trim() ||
    brief.propuestaPara.canal !== brief.canal ||
    brief.propuestaPara.formato !== brief.formato
  );
}

/** Lo que falta para poder pedir la propuesta al estratega. */
export function faltaParaAnalizar(brief: Briefing): string[] {
  return brief.copy.trim() ? [] : ["Escribe o pega el copy de la campaña."];
}

/** Lo que falta para poder lanzar la simulación, en el orden en que conviene corregirlo. */
export function faltaParaDesplegar(brief: Briefing): string[] {
  const falta = [...faltaParaAnalizar(brief)];
  if (brief.tieneImagen && !brief.visual.trim()) {
    falta.push("Describe la imagen: el panel sintético lee palabras, no píxeles.");
  }
  if (!brief.propuesta) {
    falta.push("Ejecuta el Agente Estratega para proponer el panel.");
  } else if (propuestaVencida(brief)) {
    falta.push("El copy, canal o formato cambiaron: ejecuta el estratega de nuevo.");
  } else if (!brief.publico.trim()) {
    falta.push("El brief del público objetivo está vacío.");
  }
  if (brief.zonasEditadas) {
    const total = brief.zonasEditadas.reduce((s, z) => s + z.personas, 0);
    if (total !== 6) {
      falta.push(`El panel debe sumar exactamente 6 personas (actualmente suma ${total}).`);
    }
  }
  return falta;
}

/** La descripción de la imagen solo viaja si hay imagen. */
function visualDe(brief: Briefing): string | undefined {
  return brief.tieneImagen && brief.visual.trim() ? brief.visual.trim() : undefined;
}

export function peticionDelEstratega(brief: Briefing): PeticionEstratega {
  const visual = visualDe(brief);
  const marca = brief.marca.trim();
  const ciudad = brief.ciudadSemilla.trim();
  const enfoque_nse = brief.enfoqueNse.trim();
  return {
    pieza: brief.copy,
    canal: brief.canal,
    formato: brief.formato,
    es_pauta: brief.esPauta,
    sondear_reputacion: true,
    ...(visual ? { visual } : {}),
    ...(marca ? { marca } : {}),
    ...(ciudad && ciudad !== "auto" ? { ciudad } : {}),
    ...(enfoque_nse && enfoque_nse !== "todos" ? { enfoque_nse } : {}),
  };
}

/**
 * La petición de la simulación: arma un grupo nuevo con el público del brief. La marca es la que
 * escribió la agencia o, si no escribió ninguna, la que encontró el estratega en el copy.
 */
export function peticionDeSimulacion(brief: Briefing): Extract<PeticionSimular, { publico: string }> {
  if (!brief.propuesta) throw new Error("Sin propuesta del estratega no hay público para simular.");
  const visual = visualDe(brief);
  const emisor = brief.emisor?.trim() || "";
  const citas_reales = (brief.citasReales || "")
    .split(/\r?\n/)
    .map((linea) => linea.trim())
    .filter(Boolean);
  const marca = brief.marca.trim() || brief.propuesta.marca || "";
  return {
    pieza: brief.copy,
    canal: brief.canal,
    formato: brief.formato,
    es_pauta: brief.esPauta,
    ...(visual ? { visual } : {}),
    ...(emisor ? { emisor } : {}),
    publico: brief.publico.trim() || brief.propuesta.publico,
    ...(marca ? { marca } : {}),
    ...(citas_reales.length > 0 ? { citas_reales } : {}),
    ...(brief.afinidad && brief.afinidad !== "mixto" ? { afinidad: brief.afinidad } : {}),
    ciudad: brief.propuesta.ciudad,
    zonas: brief.zonasEditadas || brief.propuesta.zonas,
  };
}
