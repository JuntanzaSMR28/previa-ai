"""Benchmark ciego reproducible de Previa.ai (Brazo A base vs. Brazo B anclado en voz real).

Uso:
  python benchmarks/correr_benchmark.py --validar
  python benchmarks/correr_benchmark.py --correr --veces 1
  python benchmarks/correr_benchmark.py --correr --caso 2026-05-nequi-ryan-castro --veces 1
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

RAIZ_BENCH = Path(__file__).resolve().parent
RAIZ_REPO = RAIZ_BENCH.parent
if str(RAIZ_REPO) not in sys.path:
    sys.path.insert(0, str(RAIZ_REPO))

from dotenv import load_dotenv

from previa.modelo import Modelo
from previa.personas import Grupo, cargar_grupo, generar_grupo, guardar_grupo
from previa.simulacion import Pieza, Simulacion, correr_simulacion, foto_del_costo
from previa.sintesis import agregar_sintesis

ARCHIVO_CASOS = RAIZ_BENCH / "casos_2026.json"
CARPETA_GRUPOS = RAIZ_REPO / "resultados" / "benchmark_grupos"
CARPETA_SALIDAS = RAIZ_REPO / "resultados" / "benchmarks"

COSTO_GRUPO = 0.14
COSTO_SIMULACION = 0.13
COSTO_SINTESIS = 0.022


def leer_casos(solo_id: str | None = None) -> list[dict[str, Any]]:
    datos = json.loads(ARCHIVO_CASOS.read_text(encoding="utf-8"))
    casos = list(datos["casos"])
    if solo_id:
        casos = [c for c in casos if c["id"] == solo_id]
        if not casos:
            raise SystemExit(f"No existe el caso {solo_id!r} en {ARCHIVO_CASOS}.")
    return casos


def construir_pieza(caso: dict[str, Any], brazo: str) -> Pieza:
    return Pieza(
        texto=caso["pieza"],
        canal=caso["canal"],
        visual=caso.get("visual_base"),
        es_pauta=bool(caso.get("es_pauta", True)),
        emisor=caso.get("emisor_explicito") if brazo == "b" else None,
    )


def estimar_costo(casos: list[dict[str, Any]], veces: int) -> tuple[float, int, int]:
    grupos_nuevos = sum(
        1
        for caso in casos
        for brazo in ("a", "b")
        if not (CARPETA_GRUPOS / f"{caso['id']}-{brazo}.json").exists()
    )
    corridas = len(casos) * 2 * veces
    return round(grupos_nuevos * COSTO_GRUPO + corridas * (COSTO_SIMULACION + COSTO_SINTESIS), 2), grupos_nuevos, corridas


def resumen_consecuencias(reacciones: list[dict[str, Any]]) -> str:
    conteo = Counter(r["consecuencia"] for r in reacciones)
    return ", ".join(f"{k}: {v}" for k, v in conteo.most_common())


def validar(solo_id: str | None, veces: int) -> int:
    load_dotenv(RAIZ_REPO / ".env")
    casos = leer_casos(solo_id)
    estimado, grupos_nuevos, corridas = estimar_costo(casos, veces)
    faltan = [v for v in ("API_KEY", "PROVEEDOR_URL", "MODEL_PRINCIPAL", "MODEL_PERSONAS") if not os.environ.get(v, "").strip()]
    print(f"Casos ({len(casos)}): {', '.join(c['id'] for c in casos)}")
    print(f"Grupos nuevos: {grupos_nuevos} | Simulaciones: {corridas} | Estimado: ~US${estimado:.2f}")
    if faltan:
        print(f"Faltan variables en .env: {', '.join(faltan)}")
    return 0


def obtener_o_crear_grupo(caso: dict[str, Any], brazo: str, modelo: Modelo) -> Grupo:
    CARPETA_GRUPOS.mkdir(parents=True, exist_ok=True)
    nombre = f"{caso['id']}-{brazo}"
    if (CARPETA_GRUPOS / f"{nombre}.json").exists():
        return cargar_grupo(nombre, CARPETA_GRUPOS)
    grupo = generar_grupo(
        nombre,
        caso["publico_neutro"],
        modelo,
        marca=caso.get("marca"),
        citas_reales=caso.get("citas_reales_previas") if brazo == "b" else None,
    )
    guardar_grupo(grupo, CARPETA_GRUPOS)
    return grupo


def generar_reporte_ciego(carpeta_run: Path, resultados: dict[str, Any], casos: list[dict[str, Any]]) -> None:
    rng = random.Random()
    clave: dict[str, Any] = {}
    lineas = ["# Reporte Ciego — Benchmark 2026 (Previa.ai)", ""]
    for caso in casos:
        cid = caso["id"]
        orden = ["a", "b"]
        rng.shuffle(orden)
        clave[cid] = {"version_1": f"brazo_{orden[0]}", "version_2": f"brazo_{orden[1]}"}
        lineas.extend([
            "---",
            f"## `{cid}` ({caso['marca']} · {caso['canal']})",
            f"**Resultado real:** {caso['resultado_real']['reaccion_dominante']}",
            "",
        ])
        for idx, brazo in enumerate(orden, start=1):
            lineas.append(f"### Versión {idx}")
            for i, corrida in enumerate(resultados[cid][brazo], start=1):
                sint = corrida.get("sintesis")
                texto_sint = sint.get("texto") if isinstance(sint, dict) else sint
                lineas.append(f"- **Corrida {i}** ({resumen_consecuencias(corrida['reacciones'])}):")
                lineas.append(f"  > {texto_sint or '(sin síntesis)'}")
            lineas.append("")
    (carpeta_run / "reporte_ciego.md").write_text("\n".join(lineas), encoding="utf-8")
    (carpeta_run / "clave_ciega.json").write_text(json.dumps(clave, ensure_ascii=False, indent=2), encoding="utf-8")


def correr(solo_id: str | None, veces: int) -> int:
    load_dotenv(RAIZ_REPO / ".env")
    casos = leer_casos(solo_id)
    modelo = Modelo.desde_env()
    carpeta_run = CARPETA_SALIDAS / datetime.now().strftime("%Y%m%d-%H%M%S")
    carpeta_run.mkdir(parents=True, exist_ok=True)
    resultados: dict[str, Any] = {}
    for caso in casos:
        cid = caso["id"]
        resultados[cid] = {}
        for brazo in ("a", "b"):
            grupo = obtener_o_crear_grupo(caso, brazo, modelo)
            pieza = construir_pieza(caso, brazo)
            corridas: list[dict[str, Any]] = []
            for n in range(1, veces + 1):
                sim: Simulacion = correr_simulacion(grupo, pieza, modelo)
                if sim.reacciones:
                    agregar_sintesis(sim, grupo, modelo)
                datos = sim.a_dict()
                corridas.append(datos)
                (carpeta_run / f"{cid}-{brazo}-r{n}.json").write_text(
                    json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            resultados[cid][brazo] = corridas
    generar_reporte_ciego(carpeta_run, resultados, casos)
    costo = foto_del_costo(modelo)
    (carpeta_run / "resumen_costo.json").write_text(json.dumps(costo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Benchmark terminado. Costo real: US${costo['usd']:.4f} ({costo['llamadas']} llamadas). Salida: {carpeta_run}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark ciego A/B de Previa.ai.")
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--validar", action="store_true")
    modo.add_argument("--correr", action="store_true")
    parser.add_argument("--caso", default=None)
    parser.add_argument("--veces", type=int, default=1)
    args = parser.parse_args()
    return validar(args.caso, args.veces) if args.validar else correr(args.caso, args.veces)


if __name__ == "__main__":
    raise SystemExit(main())
