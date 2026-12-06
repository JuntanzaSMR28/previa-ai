import { describe, expect, it } from "vitest";
import mock from "@/mocks/simulacion-medellin.json";
import { CATEGORIAS, fechaLegible, nombreDelReporte, parrafos, primeraFrase, quienHizoQue, vocesEn } from "./tablero";
import type { RespuestaDelMotor } from "./tipos";
import { armarVoces } from "./voces";

const MOCK = mock as RespuestaDelMotor;
const VOCES = armarVoces(MOCK);
const nombres = (categoria: (typeof CATEGORIAS)[number]) => vocesEn(VOCES, categoria).map((v) => v.persona.nombre);

describe("vocesEn", () => {
  it("reparte a las personas del mock en las tres categorías, en el orden del grupo", () => {
    expect(nombres("compra")).toEqual(["Luz Marina", "Sandra"]);
    expect(nombres("friccion")).toEqual(["Julián", "Dora", "Paula"]);
    expect(nombres("sin_atencion")).toEqual(["Yeison"]);
  });

  it("deja fuera a quien no se pudo simular", () => {
    const sinDora = VOCES.map((v) => (v.persona.nombre === "Dora" ? { ...v, reaccion: null, estado: null } : v));
    expect(vocesEn(sinDora, "friccion").map((v) => v.persona.nombre)).toEqual(["Julián", "Paula"]);
  });
});

describe("quienHizoQue", () => {
  it("dice quién y qué hizo en una frase corta", () => {
    expect(vocesEn(VOCES, "friccion").map(quienHizoQue)).toEqual([
      "Julián reclama",
      "Dora desconfía",
      "Paula se va sin decir nada",
    ]);
    expect(quienHizoQue(VOCES[3])).toBe("Yeison ni lo vio");
  });
});

describe("parrafos", () => {
  it("separa la síntesis del mock en sus dos párrafos", () => {
    const resultado = parrafos(MOCK.simulacion.sintesis!.texto);
    expect(resultado).toHaveLength(2);
    expect(resultado[0]).toMatch(/^Las dos que respondieron/);
    expect(resultado[1]).toMatch(/^La pieza funciona/);
  });

  it("aguanta espacios en la línea en blanco y párrafos de más o de menos", () => {
    expect(parrafos("Uno.\n \nDos.\n\n\nTres.")).toEqual(["Uno.", "Dos.", "Tres."]);
    expect(parrafos("Solo uno, sin saltos.")).toEqual(["Solo uno, sin saltos."]);
    expect(parrafos("  \n\n  ")).toEqual([]);
  });
});

describe("primeraFrase", () => {
  it("toma la primera frase del relato", () => {
    expect(primeraFrase(MOCK.grupo.personas[3].relato)).toBe(
      "Yeison tiene 19 años y estudia un técnico en mecatrónica en el SENA de Itagüí, en las mañanas, mientras los fines de semana trabaja en un lavadero de carros sobre la autopista.",
    );
  });

  it("no corta en los puntos de las cifras", () => {
    expect(primeraFrase("Paga $39.900 por el combo. Y sigue.")).toBe("Paga $39.900 por el combo.");
  });
});

describe("fechaLegible", () => {
  it("dice la fecha y la hora de la corrida tal como las guardó el motor", () => {
    expect(fechaLegible(MOCK.simulacion.fecha)).toBe("3 de octubre de 2026, 10:15");
    expect(fechaLegible("2026-01-09T08:05:00")).toBe("9 de enero de 2026, 08:05");
  });

  it("si no la entiende, la deja como vino", () => {
    expect(fechaLegible("ayer")).toBe("ayer");
  });
});

describe("nombreDelReporte", () => {
  it("lleva la marca, el canal y el día de la corrida", () => {
    expect(nombreDelReporte(MOCK)).toBe("Previa - Brasa Aburrá - WhatsApp - 2026-10-03");
  });

  it("con los datos de ejemplo lo dice, para que no pase por una corrida real", () => {
    expect(nombreDelReporte({ ...MOCK, modo: "mock" })).toBe("Previa - Ejemplo - Brasa Aburrá - WhatsApp - 2026-10-03");
    expect(nombreDelReporte({ ...MOCK, modo: "real" })).toBe("Previa - Brasa Aburrá - WhatsApp - 2026-10-03");
  });

  it("sin marca, no deja un hueco", () => {
    expect(nombreDelReporte({ ...MOCK, grupo: { ...MOCK.grupo, marca: null } })).toBe("Previa - WhatsApp - 2026-10-03");
  });
});
