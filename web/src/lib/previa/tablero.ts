import { CATEGORIA, type Categoria } from "./estados";
import type { Consecuencia, ModoDelMotor, Reaccion, RespuestaDelMotor } from "./tipos";
import { LO_QUE_HIZO, type Voz } from "./voces";

/** Las tres categorías del tablero, en el orden en que se leen. */
export const CATEGORIAS: Categoria[] = ["compra", "friccion", "sin_atencion"];

/** Quienes cayeron en una categoría del tablero, en el orden del grupo. */
export function vocesEn(voces: Voz[], categoria: Categoria): Voz[] {
  return voces.filter((voz) => voz.reaccion !== null && CATEGORIA[voz.reaccion.consecuencia] === categoria);
}

/**
 * Donde la etiqueta de la carta no sirve dentro de una frase con el nombre: «callado» tendría
 * que concordar con la persona, y el motor no da el género. El chip de la carta no cambia.
 */
const EN_LA_FRASE: Partial<Record<Consecuencia, string>> = {
  se_va_callado: "se va sin decir nada",
};

/** «Julián reclama», «Yeison ni lo vio»: quién y qué hizo, en una frase corta. */
export function quienHizoQue(voz: Voz): string {
  if (!voz.reaccion) return voz.persona.nombre;
  const { consecuencia } = voz.reaccion;
  return `${voz.persona.nombre} ${EN_LA_FRASE[consecuencia] ?? LO_QUE_HIZO[consecuencia].toLocaleLowerCase("es")}`;
}

/** Los párrafos de la síntesis: el motor los separa con una línea en blanco. */
export function parrafos(texto: string): string[] {
  return texto
    .split(/\n\s*\n/)
    .map((parrafo) => parrafo.trim())
    .filter(Boolean);
}

/** La primera frase del relato: quién es la persona, en una línea, para el reporte. */
export function primeraFrase(relato: string): string {
  return relato.trim().split(/(?<=[.!?…])\s+/, 1)[0];
}

const MESES = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
];

/**
 * «3 de octubre de 2026, 10:15». El motor guarda la hora local de la corrida sin zona
 * horaria; se muestra tal cual, sin pasarla por Date, que la correría según el navegador.
 */
export function fechaLegible(fecha: string): string {
  const partes = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(fecha);
  if (!partes) return fecha;
  const [, anio, mes, dia, hora, minuto] = partes;
  return `${Number(dia)} de ${MESES[Number(mes) - 1]} de ${anio}, ${hora}:${minuto}`;
}

/**
 * El nombre con que el navegador propone guardar el PDF: «Previa - Brasa Aburrá - WhatsApp - 2026-10-03».
 * Con los datos de ejemplo lleva «Ejemplo», para que el archivo no pase por una corrida real.
 */
export function nombreDelReporte({
  simulacion,
  grupo,
  etiquetas,
  modo,
}: Pick<RespuestaDelMotor, "simulacion" | "grupo" | "etiquetas"> & { modo?: ModoDelMotor }): string {
  return [
    "Previa",
    modo === "mock" ? "Ejemplo" : null,
    grupo.marca,
    etiquetas.canales[simulacion.pieza.canal],
    simulacion.fecha.slice(0, 10),
  ]
    .filter(Boolean)
    .join(" - ");
}

export interface MetricasEmbudo {
  total: number;
  seDetuvieron: number;
  tasaDetencion: number;
  leyeronCompleto: number;
  tasaRetencion: number;
  intencionPositiva: number;
  tasaIntencion: number;
}

export interface FriccionItem {
  categoria: string;
  menciones: number;
  porcentaje: number;
  descripcion: string;
}

/** Calcula el embudo de atención del panel (Hook Rate -> Retención -> Intención). */
export function calcularEmbudo(reacciones: Reaccion[]): MetricasEmbudo {
  const total = reacciones.length || 1;
  const seDetuvieron = reacciones.filter((r) => r.se_detuvo).length;
  const leyeronCompleto = reacciones.filter((r) => r.se_detuvo && r.consecuencia !== "lo_ignora").length;
  const intencionPositiva = reacciones.filter((r) => r.consecuencia === "actua").length;

  return {
    total: reacciones.length,
    seDetuvieron,
    tasaDetencion: Math.round((seDetuvieron / total) * 100),
    leyeronCompleto,
    tasaRetencion: Math.round((leyeronCompleto / total) * 100),
    intencionPositiva,
    tasaIntencion: Math.round((intencionPositiva / total) * 100),
  };
}

/** Agrupa y cuantifica las fricciones detectadas en las reacciones del panel. */
export function calcularFricciones(reacciones: Reaccion[]): FriccionItem[] {
  let precio = 0;
  let credibilidad = 0;
  let claridad = 0;
  let tono = 0;

  for (const r of reacciones) {
    const textoCompleto = `${r.por_que} ${Object.values(r.lectura).join(" ")} ${r.testimonio}`.toLowerCase();
    if (r.consecuencia === "desconfia" || /cree|cuento|mentira|falso|trampa|dudo/.test(textoCompleto)) {
      credibilidad += 1;
    }
    if (/precio|caro|plata|costoso|descuento|presupuesto/.test(textoCompleto)) {
      precio += 1;
    }
    if (/entiendo|confuso|enredado|claro|letra|largo/.test(textoCompleto)) {
      claridad += 1;
    }
    if (
      r.consecuencia === "reclama" ||
      r.consecuencia === "se_va_callado" ||
      /molesto|spam|invad|burla|pesado/.test(textoCompleto)
    ) {
      tono += 1;
    }
  }

  const totalObjeciones = precio + credibilidad + claridad + tono || 1;

  return [
    {
      categoria: "Credibilidad y Confianza",
      menciones: credibilidad,
      porcentaje: Math.round((credibilidad / totalObjeciones) * 100),
      descripcion: "Escepticismo sobre la promesa comercial o historia previa con la marca",
    },
    {
      categoria: "Sensibilidad al Precio",
      menciones: precio,
      porcentaje: Math.round((precio / totalObjeciones) * 100),
      descripcion: "Percepción de costo vs. beneficio o falta de presupuesto inmediato",
    },
    {
      categoria: "Tono e Invasión de Espacio",
      menciones: tono,
      porcentaje: Math.round((tono / totalObjeciones) * 100),
      descripcion: "Rechazo por mensaje no solicitado, reclamos abiertos o urgencia excesiva",
    },
    {
      categoria: "Claridad y Carga de Lectura",
      menciones: claridad,
      porcentaje: Math.round((claridad / totalObjeciones) * 100),
      descripcion: "Complejidad del mensaje o exceso de texto para el formato del canal",
    },
  ];
}
