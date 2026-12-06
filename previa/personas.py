"""Personas sintéticas: generar un grupo desde un público, validarlo, guardarlo y cargarlo.

El grupo se genera en una sola llamada para que el modelo vea a todas y las
haga distintas a propósito; después el código revisa que no se repitan.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any

from previa.almacen import RAIZ, escribir_json, leer_json, leer_texto

PALABRAS_MIN = 150
PALABRAS_MAX = 300
N_MIN = 5
N_MAX = 8
EDAD_MIN = 14
EDAD_MAX = 99
INTENTOS_DE_GENERACION = 2  # la primera vez y una regeneración
# 6 relatos con sus capas ocupan ~6.000 tokens y el razonamiento del modelo cuenta dentro
# del tope; con 8192 una corrida real quedó a 400 tokens de cortarse.
TOPE_DE_TOKENS_DEL_GRUPO = 16000

_NOMBRE_DE_GRUPO = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class ErrorGrupo(Exception):
    """El grupo no se pudo generar, guardar o cargar."""


@dataclass
class Persona:
    nombre: str
    relato: str
    rasgos: dict[str, str]
    valores: list[str]
    contexto: dict[str, str]
    situacion: dict[str, str]
    marca: dict[str, str]
    canales: dict[str, str]
    # Dónde vive y cuántos años tiene, como datos aparte para ubicarla en el mapa y en su carta.
    # Van al final y con valor por defecto para que los grupos guardados antes de tenerlos sigan
    # cargando; un grupo nuevo siempre los trae (lo exige `validar_persona`).
    ciudad: str | None = None
    barrio: str | None = None
    edad: int | None = None

    @property
    def relacion_marca(self) -> str:
        return self.marca["relacion"]


@dataclass
class Grupo:
    nombre: str
    publico: str
    marca: str | None
    personas: list[Persona]
    avisos: list[str] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Grupo":
        return cls(
            nombre=datos["nombre"],
            publico=datos["publico"],
            marca=datos["marca"],
            personas=[Persona(**p) for p in datos["personas"]],
            avisos=list(datos["avisos"]),
        )


def cargar_capas() -> dict[str, Any]:
    return leer_json(RAIZ / "conocimiento" / "capas.json")


def _texto_lleno(valor: Any) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _campos_de_texto(datos: Any, esperados: list[str]) -> str | None:
    """Devuelve el problema si `datos` no trae exactamente esos campos con texto."""
    if not isinstance(datos, dict):
        return "no es un bloque de campos"
    faltan = [c for c in esperados if not _texto_lleno(datos.get(c))]
    if faltan:
        return "faltan o están vacíos: " + ", ".join(faltan)
    return None


def validar_persona(datos: Any, capas: dict[str, Any]) -> list[str]:
    """Lista de problemas de una persona; vacía si está completa y con valores permitidos."""
    if not isinstance(datos, dict):
        return ["la persona no es un objeto"]
    problemas: list[str] = []
    nombre = datos.get("nombre")
    etiqueta = nombre if _texto_lleno(nombre) else "?"
    if not _texto_lleno(nombre):
        problemas.append("una persona no trae nombre")

    def falla(texto: str) -> None:
        problemas.append(f"{etiqueta}: {texto}")

    for campo in ("ciudad", "barrio"):
        if not _texto_lleno(datos.get(campo)):
            falla(f"no trae {campo}")
    edad = datos.get("edad")
    # bool es subclase de int en Python: sin excluirlo, "edad": true pasaría como 1.
    if isinstance(edad, bool) or not isinstance(edad, int) or not EDAD_MIN <= edad <= EDAD_MAX:
        falla(f"la edad debe ser un número entero entre {EDAD_MIN} y {EDAD_MAX}")

    relato = datos.get("relato")
    if not _texto_lleno(relato):
        falla("no trae relato")
    else:
        palabras = len(relato.split())
        if not PALABRAS_MIN <= palabras <= PALABRAS_MAX:
            falla(f"el relato tiene {palabras} palabras y debe tener entre {PALABRAS_MIN} y {PALABRAS_MAX}")

    dimensiones = list(capas["rasgos"]["dimensiones"])
    niveles = capas["rasgos"]["niveles"]
    rasgos = datos.get("rasgos")
    if not isinstance(rasgos, dict) or set(rasgos) != set(dimensiones):
        falla("los rasgos deben ser exactamente: " + ", ".join(dimensiones))
    elif any(rasgos[d] not in niveles for d in dimensiones):
        falla("cada rasgo debe ser " + ", ".join(niveles))

    permitidos = capas["valores"]["opciones"]
    valores = datos.get("valores")
    minimo, maximo = capas["valores"]["minimo"], capas["valores"]["maximo"]
    if not isinstance(valores, list) or not minimo <= len(valores) <= maximo:
        falla(f"debe tener entre {minimo} y {maximo} valores")
    elif len(set(valores)) != len(valores) or any(v not in permitidos for v in valores):
        falla("los valores deben ser distintos y de la lista permitida")

    for capa in ("contexto", "situacion"):
        problema = _campos_de_texto(datos.get(capa), list(capas[capa]["campos"]))
        if problema:
            falla(f"{capa}: {problema}")

    marca = datos.get("marca")
    if not isinstance(marca, dict) or marca.get("relacion") not in capas["relacion_marca"]["opciones"]:
        falla("la relación con la marca debe ser una de: " + ", ".join(capas["relacion_marca"]["opciones"]))
    elif not _texto_lleno(marca.get("detalle")):
        falla("la relación con la marca no trae detalle")

    canales = datos.get("canales")
    permitidos_canales = capas["canales"]["opciones"]
    if (
        not isinstance(canales, dict)
        or not canales
        or any(c not in permitidos_canales or not _texto_lleno(t) for c, t in canales.items())
    ):
        falla("los canales deben ser algunos de: " + ", ".join(permitidos_canales) + ", cada uno con cómo lo usa")

    return problemas


def validar_grupo(datos: Any, n: int, capas: dict[str, Any]) -> list[str]:
    """Lista de problemas del grupo completo; vacía si se puede usar."""
    if not isinstance(datos, dict) or not isinstance(datos.get("personas"), list):
        return ['la respuesta debe ser {"personas": [...]}']
    personas = datos["personas"]
    problemas: list[str] = []
    if len(personas) != n:
        problemas.append(f"se pidieron {n} personas y llegaron {len(personas)}")
    for persona in personas:
        problemas.extend(validar_persona(persona, capas))
    nombres = [p.get("nombre") for p in personas if isinstance(p, dict)]
    if len(set(nombres)) != len(nombres):
        problemas.append("hay nombres repetidos")
    return problemas


def parejas_repetidas(personas: list[Persona]) -> list[tuple[str, str]]:
    """Parejas que repiten a la vez los mismos valores dominantes y la relación con la marca."""
    return [
        (a.nombre, b.nombre)
        for a, b in combinations(personas, 2)
        if set(a.valores) == set(b.valores) and a.relacion_marca == b.relacion_marca
    ]


def _correcciones(problemas: list[str]) -> str:
    lista = "\n".join(f"- {p}" for p in problemas)
    return f"CORRIGE ESTO respecto a tu intento anterior:\n{lista}\n"


def _aviso_de_repetidas(parejas: list[tuple[str, str]]) -> list[str]:
    return [
        f"{a} y {b} quedaron con los mismos valores y la misma relación con la marca."
        for a, b in parejas
    ]


def _validar_nombre_de_grupo(nombre: str) -> None:
    if not _NOMBRE_DE_GRUPO.match(nombre):
        raise ErrorGrupo(
            f"Nombre de grupo inválido: {nombre!r}. Usa minúsculas, números y guiones (ej. mamas-medellin)."
        )


def formatear_citas_reales(citas: list[str], *, limite: int = 15) -> str:
    """Formatea reseñas o comentarios reales anonimizados para anclar la generación del grupo."""
    limpias = [c.strip() for c in citas if isinstance(c, str) and c.strip()][:limite]
    if not limpias:
        return ""
    lineas = [
        "Voces reales del mercado/clientes (usa este lenguaje, dolores y elogios reales como anclaje sin copiarlos literal):"
    ]
    lineas.extend(f'  - "{cita}"' for cita in limpias)
    lineas.append(
        "Reparte las relaciones con la marca según este panorama real (algunos satisfechos, algunos escépticos o nuevos); no inventes crisis donde las citas muestran balance."
    )
    return "\n".join(lineas)


def generar_grupo(
    nombre: str,
    publico: str,
    modelo: Any,
    *,
    marca: str | None = None,
    n: int = 6,
    relacion_marca: str | None = None,
    expediente_marca: Any | None = None,
    citas_reales: list[str] | None = None,
    registro: list[dict] | None = None,
) -> Grupo:
    """Genera un grupo de `n` personas para el público descrito.

    Si el resultado tiene capas incompletas o dos personas repetidas, se
    regenera una vez con las correcciones. Capas incompletas dos veces son un
    error (nunca se rellena en silencio); repetidas dos veces se entrega con aviso.

    Si se pasa `registro`, recibe una anotación por intento con lo que salió mal
    (`problemas` de capas, `repetidas` de valores y marca), para medir por qué se regenera.
    """
    _validar_nombre_de_grupo(nombre)
    if not N_MIN <= n <= N_MAX:
        raise ErrorGrupo(f"El grupo debe tener entre {N_MIN} y {N_MAX} personas, no {n}.")
    if expediente_marca and not relacion_marca:
        from previa.reputacion import formatear_relacion_marca
        relacion_marca = formatear_relacion_marca(expediente_marca)
    bloque_citas = formatear_citas_reales(citas_reales or [])
    if bloque_citas:
        relacion_marca = f"{relacion_marca}\n\n{bloque_citas}" if relacion_marca else bloque_citas
    capas = cargar_capas()
    prompt = leer_texto(RAIZ / "prompts" / "personas.md")
    correcciones = ""
    respaldo: Grupo | None = None

    for intento in range(INTENTOS_DE_GENERACION):
        datos = modelo.json(
            prompt,
            rol="principal",
            max_tokens=TOPE_DE_TOKENS_DEL_GRUPO,
            n=n,
            publico=publico,
            marca=marca or "ninguna (no hay marca)",
            relacion_marca=relacion_marca or "no se sabe: repártela de forma realista",
            capas=json.dumps(capas, ensure_ascii=False, indent=2),
            correcciones=correcciones,
        )
        ultimo = intento == INTENTOS_DE_GENERACION - 1
        problemas = validar_grupo(datos, n, capas)
        if registro is not None:
            registro.append({"intento": intento + 1, "problemas": problemas, "repetidas": []})
        if problemas:
            if respaldo:
                return respaldo
            if ultimo:
                raise ErrorGrupo("El modelo no armó un grupo válido:\n" + "\n".join(f"- {p}" for p in problemas))
            correcciones = _correcciones(problemas)
            continue

        personas = [Persona(**{c: p[c] for c in Persona.__dataclass_fields__}) for p in datos["personas"]]
        repetidas = parejas_repetidas(personas)
        if registro is not None:
            registro[-1]["repetidas"] = [list(pareja) for pareja in repetidas]
        grupo = Grupo(nombre, publico, marca, personas, _aviso_de_repetidas(repetidas))
        if not repetidas or ultimo:
            return grupo
        respaldo = grupo
        correcciones = _correcciones(
            [f"{a} y {b} repiten valores y relación con la marca; cambia a una de las dos." for a, b in repetidas]
        )

    raise ErrorGrupo("No se pudo generar el grupo.")  # inalcanzable: el último intento siempre retorna o lanza


def _ruta_de_grupo(nombre: str, carpeta: Path | None) -> Path:
    _validar_nombre_de_grupo(nombre)
    return (carpeta or RAIZ / "grupos") / f"{nombre}.json"


def guardar_grupo(grupo: Grupo, carpeta: Path | None = None) -> Path:
    ruta = _ruta_de_grupo(grupo.nombre, carpeta)
    escribir_json(ruta, grupo.a_dict())
    return ruta


def cargar_grupo(nombre: str, carpeta: Path | None = None) -> Grupo:
    ruta = _ruta_de_grupo(nombre, carpeta)
    if not ruta.exists():
        raise ErrorGrupo(f"No existe el grupo {nombre!r} (busqué en {ruta}).")
    return Grupo.desde_dict(leer_json(ruta))
