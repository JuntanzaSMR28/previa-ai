import { describe, expect, it } from "vitest";
import mock from "@/mocks/simulacion-medellin.json";
import type { Consecuencia, Persona, RespuestaDelMotor } from "./tipos";
import { LO_QUE_HIZO, armarVoces, cuantasPersonas, iniciales, lugarDe } from "./voces";

const MOCK = mock as RespuestaDelMotor;

function sinReaccionDe(nombre: string, falla?: string): RespuestaDelMotor {
  const reacciones = MOCK.simulacion.reacciones.filter((r) => r.persona !== nombre);
  const fallas = falla ? { [nombre]: falla } : {};
  return { ...MOCK, simulacion: { ...MOCK.simulacion, reacciones, fallas } };
}

describe("armarVoces", () => {
  it("junta a cada persona con su reacción, en el orden del grupo", () => {
    const voces = armarVoces(MOCK);
    expect(voces.map((v) => v.persona.nombre)).toEqual(MOCK.grupo.personas.map((p) => p.nombre));
    for (const voz of voces) {
      expect(voz.reaccion?.persona).toBe(voz.persona.nombre);
      expect(voz.falla).toBeNull();
    }
  });

  it("le da a cada carta el color de su consecuencia", () => {
    expect(armarVoces(MOCK).map((v) => v.estado)).toEqual([
      "actua", // actua
      "reclama", // reclama
      "desconfia", // desconfia
      "ni-lo-vio", // ni_lo_vio
      "actua", // actua
      "desconfia", // se_va_callado
    ]);
  });

  it("a quien no se pudo simular le deja su carta con el motivo y sin color", () => {
    const voces = armarVoces(sinReaccionDe("Dora", "La respuesta se cortó"));
    expect(voces).toHaveLength(6);
    const dora = voces.find((v) => v.persona.nombre === "Dora");
    expect(dora).toMatchObject({ reaccion: null, estado: null, falla: "La respuesta se cortó" });
  });

  it("si falta una reacción sin motivo, no la esconde", () => {
    const dora = armarVoces(sinReaccionDe("Dora")).find((v) => v.persona.nombre === "Dora");
    expect(dora?.falla).toBeTruthy();
  });
});

describe("LO_QUE_HIZO", () => {
  it("tiene una etiqueta corta para cada consecuencia que manda el motor", () => {
    const consecuencias = Object.keys(MOCK.etiquetas.consecuencias) as Consecuencia[];
    expect(Object.keys(LO_QUE_HIZO).sort()).toEqual([...consecuencias].sort());
  });
});

describe("iniciales", () => {
  it("toma la primera letra de los dos primeros nombres", () => {
    expect(iniciales("Luz Marina")).toBe("LM");
    expect(iniciales("Julián")).toBe("J");
    expect(iniciales("  maría   josé  ")).toBe("MJ");
  });

  it("salta las partículas y respeta las tildes", () => {
    expect(iniciales("María del Carmen")).toBe("MC");
    expect(iniciales("Ángela de los Ríos")).toBe("ÁR");
  });
});

describe("lugarDe", () => {
  const luzMarina = MOCK.grupo.personas[0];

  it("dice barrio y ciudad", () => {
    expect(lugarDe(luzMarina)).toBe("Manrique, Medellín");
  });

  it("con solo uno de los dos, dice ese", () => {
    expect(lugarDe({ ...luzMarina, barrio: null })).toBe("Medellín");
    expect(lugarDe({ ...luzMarina, ciudad: null })).toBe("Manrique");
  });

  it("en un grupo viejo, sin barrio ni ciudad aparte, usa su entorno", () => {
    const vieja: Persona = { ...luzMarina, barrio: null, ciudad: null, edad: null };
    expect(lugarDe(vieja)).toBe("Manrique Oriental, Medellín, estrato 2");
  });
});

describe("cuantasPersonas", () => {
  it("dice el conteo en palabras", () => {
    expect(cuantasPersonas(6)).toBe("Seis personas");
    expect(cuantasPersonas(1)).toBe("Una persona");
  });

  it("fuera de lo que arma el motor, vuelve a las cifras", () => {
    expect(cuantasPersonas(12)).toBe("12 personas");
  });
});
