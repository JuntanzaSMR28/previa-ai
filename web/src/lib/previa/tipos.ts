/**
 * El contrato con el motor de Python: lo que entra y sale de `python -m previa.puente`.
 *
 * Es espejo de los `a_dict()` de previa/personas.py, previa/simulacion.py y
 * previa/sintesis.py, y de `responder()` en previa/puente.py: si cambia allá, cambia aquí.
 * Los nombres de los campos se dejan como los manda el motor (snake_case) para que el
 * JSON pase tal cual, sin traducirlo en el camino.
 */

export const CANALES = ["whatsapp", "instagram", "facebook", "tiktok", "linkedin", "email", "apps"] as const;
export type Canal = (typeof CANALES)[number];

export interface FormatoCanal {
  id: string;
  nombre: string;
  esPauta: boolean;
  criterio: string;
}

export const FORMATOS_POR_CANAL: Record<Canal, FormatoCanal[]> = {
  whatsapp: [
    {
      id: "directo_outbound",
      nombre: "Mensaje Directo Saliente (Prospección)",
      esPauta: true,
      criterio: "Mensaje uno a uno en buzón personal. Máxima sensibilidad a spam si no hubo consentimiento previo.",
    },
    {
      id: "click_to_whatsapp",
      nombre: "Respuesta a Anuncio (Click-to-WhatsApp)",
      esPauta: true,
      criterio: "El usuario hizo clic en un anuncio de Meta y espera respuesta inmediata, cercana y resolutiva.",
    },
    {
      id: "estado_canal",
      nombre: "Estado / Canal",
      esPauta: false,
      criterio: "Publicación pasiva en Novedades. Se consume por curiosidad sin invadir el chat privado.",
    },
  ],
  instagram: [
    {
      id: "reels_ad",
      nombre: "Reels Ad (Video Vertical)",
      esPauta: true,
      criterio: "Video 9:16 de consumo ágil. Gancho obligatorio en los primeros 3 segundos; lectura de copy mínima.",
    },
    {
      id: "stories_ad",
      nombre: "Stories Ad (Vertical Efímero)",
      esPauta: true,
      criterio: "Formato de 15 segundos con sticker o enlace directo. Exige mensaje único y claro.",
    },
    {
      id: "feed_ad",
      nombre: "Feed Ad (Imagen / Carrusel)",
      esPauta: true,
      criterio: "Anuncio patrocinado en el feed. Imagen principal atractiva y texto visible hasta 125 caracteres.",
    },
    {
      id: "post_organico",
      nombre: "Post Orgánico",
      esPauta: false,
      criterio: "Publicación orgánica para seguidores; mayor tolerancia a narrativa pero menor alcance no pago.",
    },
  ],
  facebook: [
    {
      id: "feed_ad",
      nombre: "Feed Ad (Imagen / Video con Enlace)",
      esPauta: true,
      criterio: "Titular visible con botón de llamada a la acción. Alto escrutinio en comentarios públicos.",
    },
    {
      id: "stories_reels_ad",
      nombre: "Stories / Reels Ad",
      esPauta: true,
      criterio: "Consumo vertical rápido en la app móvil de Facebook.",
    },
    {
      id: "grupos_comunidad",
      nombre: "Post en Grupos / Comunidades",
      esPauta: false,
      criterio: "Espacio de debate temático o barrial. La pauta explícita es rechazada por moderadores.",
    },
  ],
  tiktok: [
    {
      id: "in_feed_ad",
      nombre: "In-Feed Video Ad (Subasta)",
      esPauta: true,
      criterio: "Video vertical estándar con botón CTA inferior. Debe parecer contenido nativo.",
    },
    {
      id: "spark_ad",
      nombre: "Spark Ad (Impulsado desde Creador)",
      esPauta: true,
      criterio: "Pauta montada sobre un video real de creador o cuenta de marca, conservando interacciones orgánicas.",
    },
    {
      id: "video_organico",
      nombre: "Video Orgánico de Marca",
      esPauta: false,
      criterio: "Contenido sin pauta dependiente 100% del algoritmo de recomendación Para Ti.",
    },
  ],
  linkedin: [
    {
      id: "sponsored_content",
      nombre: "Contenido Patrocinado (Feed)",
      esPauta: true,
      criterio: "Anuncio en feed profesional. Enfoque B2B, credibilidad institucional o propuesta laboral.",
    },
    {
      id: "inmail_patrocinado",
      nombre: "Mensaje Directo (InMail Patrocinado)",
      esPauta: true,
      criterio: "Mensaje pagado directo al buzón. Se percibe invasivo si suena a venta masiva descarada.",
    },
    {
      id: "post_organico",
      nombre: "Post Orgánico",
      esPauta: false,
      criterio: "Publicación corporativa en red de contactos o página de empresa.",
    },
  ],
  email: [
    {
      id: "newsletter_promocional",
      nombre: "Campaña Promocional (Email Marketing)",
      esPauta: true,
      criterio: "Envío masivo a lista de suscriptores. El asunto decide la apertura en 1 segundo.",
    },
    {
      id: "transaccional",
      nombre: "Email Transaccional / Notificación",
      esPauta: false,
      criterio: "Mensaje de servicio o actualización; alta tasa de apertura pero baja tolerancia a ventas.",
    },
  ],
  apps: [
    {
      id: "banner_in_app",
      nombre: "Banner dentro de App (In-App)",
      esPauta: true,
      criterio: "Tarjeta o banner dentro de una app móvil. Se escanea de reojo; requiere titular corto y beneficio claro.",
    },
    {
      id: "intersticial_video",
      nombre: "Intersticial / Pantalla completa",
      esPauta: true,
      criterio: "Interrupción a pantalla completa entre pantallas o niveles. Alta fricción si no engancha en 2 segundos.",
    },
    {
      id: "notificacion_push",
      nombre: "Notificación Push (propia)",
      esPauta: false,
      criterio: "Alerta directa en la pantalla bloqueada enviada por la propia app. Se decide en 1 segundo.",
    },
  ],
};

/** Lo que hizo la persona con la pieza (previa/simulacion.py, `Consecuencia`). */
export type Consecuencia = "ni_lo_vio" | "lo_ignora" | "actua" | "desconfia" | "se_va_callado" | "reclama";

/** Las ocho preguntas que responde quien se detuvo, en el orden del motor. */
export type ClaveDeLectura =
  | "bueno_o_malo"
  | "le_cree"
  | "la_entienden"
  | "decide_con_calma"
  | "encaja_con_lo_que_valora"
  | "le_gusta_como_se_ve_y_suena"
  | "que_dirian_los_suyos"
  | "que_trae_con_la_marca";

export type RelacionConLaMarca =
  | "nueva"
  | "cliente_contento"
  | "cliente_con_queja_abierta"
  | "excliente"
  | "nunca_la_ha_oido";

export type Nivel = "bajo" | "medio" | "alto";

export interface Persona {
  nombre: string;
  /** Su historia en tercera persona, de 150 a 300 palabras. */
  relato: string;
  rasgos: Record<string, Nivel>;
  valores: string[];
  contexto: { circulo_cercano: string; entorno: string; cultura: string };
  situacion: { etapa_de_vida: string; preocupaciones: string; momento_del_mes: string; tiempo_y_paciencia: string };
  marca: { relacion: RelacionConLaMarca; detalle: string };
  /** Los canales que usa y cómo los usa. */
  canales: Partial<Record<Canal, string>>;
  /** `null` en los grupos guardados antes de que el motor los pidiera; los nuevos siempre los traen. */
  ciudad: string | null;
  barrio: string | null;
  edad: number | null;
}

export interface Grupo {
  nombre: string;
  publico: string;
  marca: string | null;
  personas: Persona[];
  avisos: string[];
}

export interface Pieza {
  texto: string;
  canal: Canal;
  /** La imagen descrita en palabras, si la pieza la trae. */
  visual: string | null;
  formato?: string | null;
  es_pauta?: boolean;
  /** Quién publica o envía la pieza (ej. cuenta oficial, negocio nuevo). */
  emisor?: string | null;
}

/** Algo del mundo real que nombra la pieza y carga historia. */
export interface Referencia {
  que: string;
  historia: string;
  certeza: "alta" | "baja";
  quien_la_conoce: string;
}

/** La lectura de la pieza que se hace una vez, antes de ponerla frente a las personas. */
export interface Prelectura {
  referencias: Referencia[];
  promete: string;
  pide: string;
  tono: string;
  /** Lo que no se pudo saber de la pieza; va al informe, no a las personas. */
  dudas: string[];
}

export interface Reaccion {
  /** El nombre de la persona del grupo. */
  persona: string;
  exposicion: string;
  se_detuvo: boolean;
  /** Por qué se detuvo o no, en su voz. */
  por_que: string;
  /** Las ocho preguntas; vacío si no se detuvo. */
  lectura: Partial<Record<ClaveDeLectura, string>>;
  consecuencia: Consecuencia;
  /** De 2 a 4 frases en primera persona. */
  testimonio: string;
  /** Ejes estructurados de diagnóstico (Motor v1.1). */
  emocion_dominante?: string | null;
  punto_confuso?: string | null;
  objecion_principal?: string | null;
}

export interface Sintesis {
  /** Dos párrafos cortos separados por una línea en blanco. */
  texto: string;
  /** Lo que quedó mal aun después de regenerar; vacía si salió limpia. */
  avisos: string[];
  intentos: number;
}

export interface Costo {
  llamadas: number;
  tokens_entrada: number;
  tokens_salida: number;
  usd: number;
}

export interface Simulacion {
  id: string;
  fecha: string;
  grupo: string;
  marca: string | null;
  pieza: Pieza;
  prelectura: Prelectura;
  /** En el orden del grupo; falta quien no se pudo simular. */
  reacciones: Reaccion[];
  /** Quien no se pudo simular, con el motivo. */
  fallas: Record<string, string>;
  costo: Costo;
  segundos: number;
  sintesis: Sintesis | null;
}

/** Cómo se dicen hacia afuera los códigos del motor; viajan en cada respuesta para no copiarlos aquí. */
export interface Etiquetas {
  consecuencias: Record<Consecuencia, string>;
  lectura: { clave: ClaveDeLectura; pregunta: string }[];
  canales: Record<Canal, string>;
}

/** Lo que imprime el motor cuando sale bien. */
export interface RespuestaDelMotor {
  ok: true;
  simulacion: Simulacion;
  grupo: Grupo;
  /** Lo que costó armar el grupo nuevo, que `simulacion.costo` no incluye; `null` con un grupo guardado. */
  costo_grupo: Costo | null;
  /** Si la síntesis falló, el motivo; la corrida se entrega y se guarda igual. */
  sin_sintesis: string | null;
  etiquetas: Etiquetas;
}

/**
 * De quién es la falla: `entrada` (la petición, antes de gastar), `configuracion` (el .env, o el
 * proveedor que rechaza la llave, el saldo o el modelo; sin gasto), `modelo` (ya con gasto, también
 * si el motor pasó del límite de tiempo) o `interno`.
 */
export type CodigoDeError = "entrada" | "configuracion" | "modelo" | "interno";

export interface ErrorDelMotor {
  ok: false;
  error: string;
  codigo: CodigoDeError;
}

/** `mock` devuelve la simulación de ejemplo sin gastar; `real` corre el motor. */
export type ModoDelMotor = "mock" | "real";

/** Lo que contesta `/api/simular`: lo del motor, más de dónde salió. */
export type RespuestaSimular = (RespuestaDelMotor & { modo: ModoDelMotor }) | ErrorDelMotor;

export type AfinidadMarca = "mixto" | "afines" | "frio";

/** Lo que recibe `/api/simular` (y el motor): la pieza y un grupo guardado, o un público para armar uno. */
export type PeticionSimular = {
  pieza: string;
  canal: Canal;
  formato?: string;
  es_pauta?: boolean;
  visual?: string;
  emisor?: string;
} & (
  | { grupo: string }
  | {
      publico: string;
      marca?: string;
      relacion?: string;
      ciudad?: string;
      zonas?: ZonaDelPanel[];
      citas_reales?: string[];
      afinidad?: AfinidadMarca;
    }
);

/* ── El Agente Estratega (previa/estratega.py) ──────────────────────────────────────────────
 * Lee el copy antes de la simulación y propone el panel: en qué ciudad, qué público (el texto
 * que recibe `generar_grupo`) y cómo se reparten las personas por zonas. Una llamada al modelo
 * principal (hasta cuatro si hay que corregir la propuesta o el JSON); no inventa historia con la
 * marca: lo que no puede saber va en `dudas`.
 */

/** Una zona de la ciudad y cuántas personas del panel salen de ahí. */
export interface ZonaDelPanel {
  /** Barrio, comuna o municipio: «Manrique», «Envigado». */
  zona: string;
  personas: number;
  /** Quiénes son, en una frase: «hogares de estrato 2 que piden domicilio en quincena». */
  perfil: string;
  /** Estrato socioeconómico (1 al 6). */
  nse?: number;
}

/* ── Tracker de Reputación y Memoria Viva (previa/reputacion.py) ───────────────
 * Sondea y preserva la reputación de una marca en TikTok, X, Reddit y Reviews
 * con vigencia de 7 días para inyectar dolores y virtudes reales en el panel.
 */

export type TemperaturaMarca = "favorable" | "friccion_latente" | "en_crisis" | "neutra";
export type ReconocimientoMarca = "alto" | "medio" | "emergente" | "desconocido";
export type OrigenExpediente = "memoria_modelo" | "redes_en_vivo" | "cache_local" | "muestra_demo" | "sin_huella";

export interface MencionRedSocial {
  plataforma: "tiktok" | "twitter" | "reddit" | "google_reviews" | "otra" | string;
  resumen: string;
  sentimiento: "positivo" | "negativo" | "neutral" | string;
}

export interface ExpedienteMarca {
  marca: string;
  ciudad: string;
  fecha_sondeo: string;
  vigente_hasta: string;
  reconocimiento: ReconocimientoMarca;
  temperatura: TemperaturaMarca;
  dolores_recurrentes: string[];
  virtudes_reconocidas: string[];
  menciones_clave: MencionRedSocial[];
  resumen_ejecutivo: string;
  origen: OrigenExpediente;
}

export interface Propuesta {
  /** «Medellín y el Valle de Aburrá». */
  ciudad: string;
  /** El público como lo recibe el motor para armar el grupo; incluye el reparto por zonas. */
  publico: string;
  /** La marca que nombra la pieza, o `null` si no la nombra. */
  marca: string | null;
  /** Suman el tamaño del panel (6). */
  zonas: ZonaDelPanel[];
  /** Por qué este panel, en lenguaje de gente (de 1 a 4). */
  razones: string[];
  /** Lo que no pudo saber de la pieza (p. ej. la ciudad, si no la dice). */
  dudas: string[];
  /** Advertencia técnica constructiva sobre el formato publicitario, si la hay. */
  alerta_formato?: string | null;
  /** Expediente de reputación y memoria viva de la marca en redes sociales */
  reputacion?: ExpedienteMarca | null;
}

/** Lo que recibe `/api/estratega` (y el motor, con `accion: "proponer_panel"`). */
export interface PeticionEstratega {
  pieza: string;
  canal: Canal;
  formato?: string;
  es_pauta?: boolean;
  visual?: string;
  marca?: string;
  ciudad?: string;
  enfoque_nse?: string;
  sondear_reputacion?: boolean;
}

/** Lo que imprime el motor cuando el estratega sale bien. */
export interface RespuestaDelEstratega {
  ok: true;
  propuesta: Propuesta;
  costo: Costo;
}

/** Lo que contesta `/api/estratega`: lo del motor, más de dónde salió. */
export type RespuestaEstratega = (RespuestaDelEstratega & { modo: ModoDelMotor }) | ErrorDelMotor;

/** Lo que recibe `/api/reputacion` */
export interface PeticionReputacion {
  marca: string;
  ciudad?: string;
  forzar_refresco?: boolean;
}

/** Lo que imprime el motor cuando la consulta de reputación sale bien. */
export interface RespuestaDeReputacion {
  ok: true;
  expediente: ExpedienteMarca;
}

/** Lo que contesta `/api/reputacion` */
export type RespuestaReputacion = (RespuestaDeReputacion & { modo: ModoDelMotor }) | ErrorDelMotor;

