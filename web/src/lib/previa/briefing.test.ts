import { describe, expect, it } from "vitest";
import {
  NOMBRE_DEL_CANAL,
  PESO_MAXIMO_DE_IMAGEN,
  faltaParaAnalizar,
  faltaParaDesplegar,
  peticionDeSimulacion,
  peticionDelEstratega,
  pesoLegible,
  problemaDeLaImagen,
  propuestaVencida,
  type Briefing,
} from "./briefing";
import { leerPeticion } from "./peticion";
import { CANALES, type Propuesta } from "./tipos";

const PROPUESTA: Propuesta = {
  ciudad: "Medellín y el Valle de Aburrá",
  publico: "Hogares del Valle de Aburrá que piden domicilios por WhatsApp",
  marca: "Brasa Aburrá",
  zonas: [{ zona: "Manrique", personas: 6, perfil: "hogares que piden domicilio en quincena" }],
  razones: ["La pieza vende un combo familiar a domicilio."],
  dudas: [],
};

function brief(cambios: Partial<Briefing> = {}): Briefing {
  return {
    copy: "¡Hola, vecino! Combo familiar a $39.900.",
    canal: "whatsapp",
    formato: "directo_outbound",
    esPauta: true,
    ciudadSemilla: "auto",
    enfoqueNse: "todos",
    tieneImagen: false,
    visual: "",
    marca: "",
    propuesta: PROPUESTA,
    reputacion: null,
    publico: PROPUESTA.publico,
    zonasEditadas: null,
    propuestaPara: { copy: "¡Hola, vecino! Combo familiar a $39.900.", canal: "whatsapp", formato: "directo_outbound" },
    ...cambios,
  };
}

describe("NOMBRE_DEL_CANAL", () => {
  it("nombra en los controles cada canal que conoce el motor", () => {
    expect(Object.keys(NOMBRE_DEL_CANAL).sort()).toEqual([...CANALES].sort());
    expect(NOMBRE_DEL_CANAL.whatsapp).toBe("WhatsApp");
  });
});

describe("problemaDeLaImagen", () => {
  it("acepta las imágenes comunes hasta el tope de peso", () => {
    for (const type of ["image/png", "image/jpeg", "image/webp", "image/gif"]) {
      expect(problemaDeLaImagen({ type, size: 1000 })).toBeNull();
    }
    expect(problemaDeLaImagen({ type: "image/png", size: PESO_MAXIMO_DE_IMAGEN })).toBeNull();
  });

  it("rechaza otros formatos y lo que pasa del tope, diciendo por qué", () => {
    expect(problemaDeLaImagen({ type: "application/pdf", size: 10 })).toMatch(/PNG, JPG, WEBP o GIF/);
    expect(problemaDeLaImagen({ type: "image/svg+xml", size: 10 })).not.toBeNull();
    expect(problemaDeLaImagen({ type: "image/png", size: PESO_MAXIMO_DE_IMAGEN + 1 })).not.toBeNull();
    expect(problemaDeLaImagen({ type: "image/png", size: 14.2 * 1024 * 1024 })).toBe(
      "La imagen pesa 14.2 MB; el límite máximo es 10 MB.",
    );
  });
});

describe("pesoLegible", () => {
  it("dice el peso en KB o MB", () => {
    expect(pesoLegible(512 * 1024)).toBe("512 KB");
    expect(pesoLegible(2.5 * 1024 * 1024)).toBe("2.5 MB");
    expect(pesoLegible(10)).toBe("1 KB");
  });
});

describe("faltaParaDesplegar", () => {
  it("con todo listo no falta nada", () => {
    expect(faltaParaDesplegar(brief())).toEqual([]);
  });

  it("sin copy no se puede analizar ni desplegar", () => {
    expect(faltaParaAnalizar(brief({ copy: "   " }))).toHaveLength(1);
    expect(faltaParaDesplegar(brief({ copy: "" }))[0]).toMatch(/copy/);
  });

  it("con imagen, exige describirla: el panel no ve píxeles", () => {
    expect(faltaParaDesplegar(brief({ tieneImagen: true }))).toEqual([
      "Describe la imagen: el panel sintético lee palabras, no píxeles.",
    ]);
    expect(faltaParaDesplegar(brief({ tieneImagen: true, visual: "Pollo dorado" }))).toEqual([]);
  });

  it("sin propuesta, pide correr el estratega", () => {
    expect(faltaParaDesplegar(brief({ propuesta: null, propuestaPara: null }))[0]).toMatch(/estratega/i);
  });

  it("si cambió el copy, el canal o el formato después de la propuesta, la da por vencida", () => {
    const otroCopy = brief({ copy: "Otro copy" });
    expect(propuestaVencida(otroCopy)).toBe(true);
    expect(faltaParaDesplegar(otroCopy).join(" ")).toMatch(/nuevo/i);
    expect(propuestaVencida(brief({ canal: "instagram" }))).toBe(true);
    expect(propuestaVencida(brief({ formato: "click_to_whatsapp" }))).toBe(true);
    expect(propuestaVencida(brief({ copy: "  ¡Hola, vecino! Combo familiar a $39.900.  " }))).toBe(false);
  });

  it("no deja desplegar con el público vacío", () => {
    expect(faltaParaDesplegar(brief({ publico: "  " }))).toEqual(["El brief del público objetivo está vacío."]);
  });
});

describe("peticionDelEstratega", () => {
  it("lleva el copy, canal, formato y la visual solo si hay imagen", () => {
    expect(peticionDelEstratega(brief({ visual: "algo" }))).toEqual({
      pieza: brief().copy,
      canal: "whatsapp",
      formato: "directo_outbound",
      es_pauta: true,
      sondear_reputacion: true,
    });
    expect(peticionDelEstratega(brief({ tieneImagen: true, visual: " Pollo dorado ", marca: " Brasa " }))).toEqual({
      pieza: brief().copy,
      canal: "whatsapp",
      formato: "directo_outbound",
      es_pauta: true,
      sondear_reputacion: true,
      visual: "Pollo dorado",
      marca: "Brasa",
    });
  });
});

describe("peticionDeSimulacion", () => {
  it("arma un grupo nuevo con el público editado y la marca de la agencia o del estratega", () => {
    expect(peticionDeSimulacion(brief({ publico: " Mamás de Belén " }))).toEqual({
      pieza: brief().copy,
      canal: "whatsapp",
      formato: "directo_outbound",
      es_pauta: true,
      publico: "Mamás de Belén",
      marca: "Brasa Aburrá",
      ciudad: PROPUESTA.ciudad,
      zonas: PROPUESTA.zonas,
    });
    expect(peticionDeSimulacion(brief({ marca: "Otra" })).marca).toBe("Otra");
  });

  it("si la agencia vació el público, usa el de la propuesta; sin propuesta, no arma nada", () => {
    expect(peticionDeSimulacion(brief({ publico: "" })).publico).toBe(PROPUESTA.publico);
    expect(() => peticionDeSimulacion(brief({ propuesta: null }))).toThrow();
  });

  it("lo que arma pasa la misma revisión que hace la ruta /api/simular", () => {
    const leida = leerPeticion(peticionDeSimulacion(brief({ tieneImagen: true, visual: "Pollo" })));
    expect(leida).toEqual({ peticion: peticionDeSimulacion(brief({ tieneImagen: true, visual: "Pollo" })) });
  });
});
