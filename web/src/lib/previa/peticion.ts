import {
  CANALES,
  type Canal,
  type PeticionEstratega,
  type PeticionReputacion,
  type PeticionSimular,
  type ZonaDelPanel,
} from "./tipos";

type Base = { datos: Record<string, unknown>; pieza: string; canal: Canal; opcionales: Record<string, string | undefined> };

/** La pieza, el canal y los campos de texto opcionales: lo común a las dos acciones del motor. */
function leerBase(cuerpo: unknown, campos: string[]): Base | { error: string } {
  if (typeof cuerpo !== "object" || cuerpo === null || Array.isArray(cuerpo)) {
    return { error: "La petición debe ser un objeto JSON." };
  }
  const datos = cuerpo as Record<string, unknown>;
  if (typeof datos.pieza !== "string" || typeof datos.canal !== "string") {
    return { error: "La petición debe traer la pieza y el canal como texto." };
  }
  if (!datos.pieza.trim()) {
    return { error: "La pieza está vacía." };
  }
  const canal = datos.canal.trim().toLowerCase();
  if (!(CANALES as readonly string[]).includes(canal)) {
    return { error: `Canal desconocido: ${datos.canal}. Canales disponibles: ${CANALES.join(", ")}.` };
  }
  const opcionales: Record<string, string | undefined> = {};
  for (const campo of campos) {
    const valor = datos[campo];
    if (valor === undefined || valor === null) continue;
    if (typeof valor !== "string") return { error: `${campo} debe ser texto.` };
    opcionales[campo] = valor.trim() || undefined;
  }
  return { datos, pieza: datos.pieza, canal: canal as Canal, opcionales };
}

/**
 * Revisa el cuerpo de `/api/simular` antes de tocar el motor. Repite a propósito lo que
 * revisa previa/puente.py (`_leer_peticion`), para que el modo mock rechace lo mismo que
 * el real; en el modo real, el motor vuelve a revisar y su palabra es la que vale.
 */
export function leerPeticion(cuerpo: unknown): { peticion: PeticionSimular } | { error: string } {
  const base = leerBase(cuerpo, ["visual", "emisor", "grupo", "publico", "marca", "relacion", "formato", "ciudad", "afinidad"]);
  if ("error" in base) return base;
  const { datos, pieza, canal, opcionales } = base;
  const { visual, emisor, grupo, publico, marca, relacion, formato, ciudad, afinidad } = opcionales;
  if (Boolean(grupo) === Boolean(publico)) {
    return { error: "Di un grupo guardado (grupo) o un público para armar uno (publico), uno de los dos." };
  }
  if (afinidad && !["mixto", "afines", "frio"].includes(afinidad.toLowerCase())) {
    return { error: "afinidad debe ser 'mixto', 'afines' o 'frio'." };
  }

  let citas_reales: string[] | undefined;
  if (datos.citas_reales !== undefined && datos.citas_reales !== null) {
    if (!Array.isArray(datos.citas_reales) || !datos.citas_reales.every((c) => typeof c === "string")) {
      return { error: "citas_reales debe ser una lista de textos." };
    }
    const limpias = datos.citas_reales.map((c) => c.trim()).filter(Boolean);
    if (limpias.length > 0) citas_reales = limpias;
  }

  const es_pauta = typeof datos.es_pauta === "boolean" ? datos.es_pauta : undefined;
  const zonas = Array.isArray(datos.zonas) ? (datos.zonas as ZonaDelPanel[]) : undefined;

  const comun = {
    pieza,
    canal,
    ...(formato && { formato }),
    ...(es_pauta !== undefined && { es_pauta }),
    ...(visual && { visual }),
    ...(emisor && { emisor }),
  };
  return {
    peticion: grupo
      ? { ...comun, grupo }
      : {
          ...comun,
          publico: publico as string,
          ...(marca && { marca }),
          ...(relacion && { relacion }),
          ...(ciudad && { ciudad }),
          ...(zonas && { zonas }),
          ...(citas_reales && { citas_reales }),
          ...(afinidad && { afinidad: afinidad.toLowerCase() as "mixto" | "afines" | "frio" }),
        },
  };
}

/** Revisa el cuerpo de `/api/estratega`, con el mismo criterio (y por la misma razón) que `leerPeticion`. */
export function leerPeticionEstratega(cuerpo: unknown): { peticion: PeticionEstratega } | { error: string } {
  const base = leerBase(cuerpo, ["visual", "marca", "ciudad", "formato", "enfoque_nse"]);
  if ("error" in base) return base;
  const { datos, pieza, canal, opcionales } = base;
  const { visual, marca, ciudad, formato, enfoque_nse } = opcionales;
  const es_pauta = typeof datos.es_pauta === "boolean" ? datos.es_pauta : undefined;
  const sondear_reputacion = typeof datos.sondear_reputacion === "boolean" ? datos.sondear_reputacion : undefined;
  return {
    peticion: {
      pieza,
      canal,
      ...(formato && { formato }),
      ...(es_pauta !== undefined && { es_pauta }),
      ...(sondear_reputacion !== undefined && { sondear_reputacion }),
      ...(visual && { visual }),
      ...(marca && { marca }),
      ...(ciudad && { ciudad }),
      ...(enfoque_nse && { enfoque_nse }),
    },
  };
}

/** Revisa el cuerpo de `/api/reputacion` */
export function leerPeticionReputacion(cuerpo: unknown): { peticion: PeticionReputacion } | { error: string } {
  if (typeof cuerpo !== "object" || cuerpo === null || Array.isArray(cuerpo)) {
    return { error: "La petición debe ser un objeto JSON." };
  }
  const datos = cuerpo as Record<string, unknown>;
  if (typeof datos.marca !== "string" || !datos.marca.trim()) {
    return { error: "La petición debe incluir el nombre de la marca (marca)." };
  }
  const ciudad = typeof datos.ciudad === "string" ? datos.ciudad.trim() || undefined : undefined;
  const forzar_refresco = typeof datos.forzar_refresco === "boolean" ? datos.forzar_refresco : undefined;
  return {
    peticion: {
      marca: datos.marca.trim(),
      ...(ciudad && { ciudad }),
      ...(forzar_refresco !== undefined && { forzar_refresco }),
    },
  };
}

