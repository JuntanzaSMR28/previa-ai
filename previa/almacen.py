"""Lectura y escritura de archivos JSON y de texto (prompts, conocimiento y simulaciones)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent

_ID_VALIDO = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class ErrorAlmacen(Exception):
    """Un archivo guardado no se pudo encontrar o el nombre pedido no es válido."""


def leer_json(ruta: Path) -> Any:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def escribir_json(ruta: Path, datos: Any) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # ensure_ascii=False: los relatos quedan legibles con tildes al abrir el archivo.
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def leer_texto(ruta: Path) -> str:
    return Path(ruta).read_text(encoding="utf-8")


def _ruta_de_simulacion(id_: str, carpeta: Path | None) -> Path:
    # El id se vuelve nombre de archivo: solo minúsculas, números y guiones, sin rutas.
    if not _ID_VALIDO.match(id_):
        raise ErrorAlmacen(f"Identificador de simulación inválido: {id_!r}.")
    return (Path(carpeta) if carpeta else RAIZ / "simulaciones") / f"{id_}.json"


def guardar_simulacion(datos: dict[str, Any], carpeta: Path | None = None) -> Path:
    """Guarda la corrida sin pisar otra: si el id ya existe, le suma un número.

    El id definitivo queda en `datos["id"]` y es el nombre del archivo.
    """
    base = datos["id"]
    candidato, n = base, 1
    while _ruta_de_simulacion(candidato, carpeta).exists():
        n += 1
        candidato = f"{base}-{n}"
    datos["id"] = candidato
    ruta = _ruta_de_simulacion(candidato, carpeta)
    escribir_json(ruta, datos)
    return ruta


def cargar_simulacion(id_: str, carpeta: Path | None = None) -> dict[str, Any]:
    ruta = _ruta_de_simulacion(id_, carpeta)
    if not ruta.exists():
        raise ErrorAlmacen(f"No existe la simulación {id_!r} (busqué en {ruta}).")
    return leer_json(ruta)


def listar_simulaciones(carpeta: Path | None = None) -> list[str]:
    """Los ids guardados, del más viejo al más nuevo (el id empieza por la fecha)."""
    carpeta = Path(carpeta) if carpeta else RAIZ / "simulaciones"
    return sorted(ruta.stem for ruta in carpeta.glob("*.json")) if carpeta.exists() else []
