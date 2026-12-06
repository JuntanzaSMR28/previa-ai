import { describe, expect, it } from "vitest";
import mock from "@/mocks/simulacion-medellin.json";
import { CATEGORIA, ESTADO, balance } from "./estados";
import type { Consecuencia, RespuestaDelMotor } from "./tipos";

const MOCK = mock as RespuestaDelMotor;
const CONSECUENCIAS = Object.keys(MOCK.etiquetas.consecuencias) as Consecuencia[];

describe("el mapeo de estados definido para el tablero (03/10/2026)", () => {
  it("cubre las seis consecuencias que manda el motor", () => {
    expect(CONSECUENCIAS).toHaveLength(6);
    for (const consecuencia of CONSECUENCIAS) {
      expect(ESTADO[consecuencia]).toBeDefined();
      expect(CATEGORIA[consecuencia]).toBeDefined();
    }
  });

  it("se va callado es ámbar y fricción; siguió de largo es slate y sin atención", () => {
    expect([ESTADO.se_va_callado, CATEGORIA.se_va_callado]).toEqual(["desconfia", "friccion"]);
    expect([ESTADO.lo_ignora, CATEGORIA.lo_ignora]).toEqual(["ni-lo-vio", "sin_atencion"]);
  });

  it("solo actuar cuenta como compra", () => {
    expect(CONSECUENCIAS.filter((c) => CATEGORIA[c] === "compra")).toEqual(["actua"]);
  });
});

describe("balance", () => {
  it("cuenta personas por categoría: 2 de 6 compra, 3 de 6 fricción, 1 de 6 sin atención", () => {
    expect(balance(MOCK.simulacion.reacciones)).toEqual({ compra: 2, friccion: 3, sin_atencion: 1, total: 6 });
  });

  it("el total son las reacciones que llegaron, no el tamaño del grupo", () => {
    expect(balance(MOCK.simulacion.reacciones.slice(0, 4)).total).toBe(4);
    expect(balance([])).toEqual({ compra: 0, friccion: 0, sin_atencion: 0, total: 0 });
  });
});
