import { describe, expect, it } from "vitest";
import { explicarFalla, type OrigenDeFalla } from "./fallas";

const ORIGENES: OrigenDeFalla[] = ["entrada", "configuracion", "modelo", "interno", "red"];

describe("explicarFalla", () => {
  it("da un mensaje en español latino para cada código y cada tarea, y el texto del motor aparte", () => {
    for (const tarea of ["estratega", "simulacion"] as const) {
      for (const codigo of ORIGENES.filter((c) => c !== "red")) {
        const explicada = explicarFalla({ codigo, detalle: "Falta API_KEY en el .env (mira .env.example)." }, tarea);
        expect(explicada.mensaje.length).toBeGreaterThan(10);
        expect(explicada.detalle).toBe("Falta API_KEY en el .env (mira .env.example).");
      }
    }
  });

  it("dice si hubo cobro según de quién fue la falla", () => {
    expect(explicarFalla({ codigo: "configuracion", detalle: "" }, "simulacion").mensaje).toMatch(/No hubo ningún cobro/);
    expect(explicarFalla({ codigo: "modelo", detalle: "" }, "simulacion").mensaje).toMatch(/ya fue facturada/);
    expect(explicarFalla({ codigo: "modelo", detalle: "" }, "estratega").mensaje).toMatch(/cada intento tiene cargo/);
  });

  it("sin texto del motor, o si la falla es de la red, no hay detalle", () => {
    expect(explicarFalla({ codigo: "interno", detalle: "  " }, "estratega").detalle).toBeNull();
    expect(explicarFalla({ codigo: "red", detalle: "TypeError: fetch failed" }, "estratega")).toEqual({
      mensaje: "No se pudo conectar con el servidor. Verifica que la aplicación web siga ejecutándose.",
      detalle: null,
    });
  });
});
