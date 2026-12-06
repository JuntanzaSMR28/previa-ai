import { describe, expect, it } from "vitest";
import mock from "@/mocks/simulacion-medellin.json";
import { CATEGORIA } from "./estados";
import { SELLO, SELLO_DE_CATEGORIA } from "./sellos";
import type { Consecuencia, RespuestaDelMotor } from "./tipos";

const CONSECUENCIAS = Object.keys((mock as RespuestaDelMotor).etiquetas.consecuencias) as Consecuencia[];

describe("SELLO", () => {
  it("tiene un sello para cada consecuencia que manda el motor", () => {
    expect(Object.keys(SELLO).sort()).toEqual([...CONSECUENCIAS].sort());
  });

  it("cada sello empieza por el de su categoría: el color y el texto dicen lo mismo", () => {
    for (const consecuencia of CONSECUENCIAS) {
      expect(SELLO[consecuencia].startsWith(SELLO_DE_CATEGORIA[CATEGORIA[consecuencia]].split(" / ")[0])).toBe(true);
    }
  });

  it("distingue las fricciones entre sí", () => {
    expect(new Set([SELLO.desconfia, SELLO.se_va_callado, SELLO.reclama]).size).toBe(3);
  });
});
