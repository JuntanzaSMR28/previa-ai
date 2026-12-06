"""Síntesis: de las reacciones del grupo a un resumen en tono de colega, sin jerga.

El spec prohíbe hacia afuera los porcentajes y los nombres de teorías o de rasgos. No se
confía en que el prompt lo consiga siempre: `detectar_jerga` lo verifica en el texto y, si
algo se cuela, se regenera una vez diciéndole al modelo qué quitar.
"""

from __future__ import annotations

import re
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import lru_cache
from typing import Any, Callable, Iterator

from previa.almacen import RAIZ, leer_texto
from previa.personas import Grupo, Persona, cargar_capas
from previa.simulacion import (
    COMO_SE_DICE,
    ETIQUETAS_DE_LECTURA,
    PREGUNTAS_DE_LECTURA,
    Consecuencia,
    ErrorSimulacion,
    Pieza,
    Reaccion,
    Simulacion,
    cargar_canales,
    correr_simulacion,
    foto_del_costo,
    texto_visual,
)

INTENTOS_DE_SINTESIS = 2  # la primera vez y una regeneración
# El razonamiento interno del modelo cuenta dentro del tope (aprendizaje de agentes/ y del grupo).
TOPE_DE_TOKENS_DE_SINTESIS = 12288


class ErrorSintesis(ErrorSimulacion):
    """No hay con qué armar la síntesis, o el modelo no la devolvió con la forma pedida."""


# Lo que no se dice hacia afuera. Cada regla es (qué es, patrones) y los patrones se buscan en
# el texto en minúsculas y sin tildes, así que "Extroversión" y "extroversion" cuentan igual.
# No van las palabras de las capas que también se usan a diario (seguridad, poder, logro,
# tradición, responsabilidad, amabilidad, apertura, conformidad): un colega las dice sin nombrar
# ningún rasgo, y vetarlas obligaría a regenerar por nada. Solo entra lo que nadie dice en una charla.
_PROHIBIDO = (
    (
        "un porcentaje",
        (r"\d+(?:[.,]\d+)?\s*%", r"%", r"\bpor\s?ciento\b", r"\bporcentaj\w*", r"\bporcentual\w*"),
    ),
    ("un puntaje", (r"\bpuntaje\w*", r"\bpuntuacion\w*", r"\bscore\w*")),
    (
        "el nombre de una teoría",
        (
            r"\bcinco grandes\b", r"\bbig five\b", r"\bschwartz\b", r"\bbronfenbrenner\b", r"\bscherer\b",
            r"\bmaslow\b", r"\bappraisal\b", r"\bmbti\b", r"\bmyers[- ]briggs\b", r"\beneagrama\b",
            r"\bocc\b", r"\bvaloracion cognitiva\b",
        ),
    ),
    (
        "el nombre de un rasgo o de un valor",
        (
            r"\bneuroticism\w*", r"\bextr[ao]versi\w*", r"\bextr[ao]vert\w*", r"\bintroversi\w*",
            r"\bintrovert\w*", r"\bapertura a la experiencia\b", r"\brasgos? de (?:la )?personalidad\b",
            r"\bautodireccion\b", r"\bhedonismo\b", r"\buniversalismo\b", r"\bbenevolencia\b",
        ),
    ),
    (
        "jerga de psicología",
        (r"\bsesgos? cognitiv\w*", r"\bdisonancia cognitiv\w*", r"\bheuristic\w*", r"\bperfil(?:es)? psicologic\w*"),
    ),
)
_REGLAS = tuple((motivo, re.compile("|".join(patrones))) for motivo, patrones in _PROHIBIDO)
_SIN_TILDES = str.maketrans("áéíóúü", "aeiouu")


@lru_cache(maxsize=1)
def _regla_de_codigos_internos() -> re.Pattern[str]:
    """Los códigos con que el programa nombra consecuencias, preguntas y relaciones con la marca.

    Se arman desde donde viven y no con una regla general de "palabra_con_guion_bajo": así un
    usuario de Instagram como @frisby_co no cuenta como código. Los que no llevan guion bajo
    (actua, desconfia) son palabras corrientes y se dejan pasar.
    """
    codigos = [
        *(c.value for c in Consecuencia),
        *PREGUNTAS_DE_LECTURA,
        *cargar_capas()["relacion_marca"]["opciones"],
    ]
    return re.compile(r"\b(?:" + "|".join(re.escape(c) for c in codigos if "_" in c) + r")\b")


def detectar_jerga(texto: str) -> list[str]:
    """Lo que `texto` dice y no se puede decir hacia afuera, cada hallazgo con su motivo.

    Vacía si el texto está limpio. Los conteos en palabras ("dos de seis ni lo vieron") pasan.
    """
    plano = texto.lower().translate(_SIN_TILDES)
    hallazgos: list[str] = []
    for motivo, regla in (*_REGLAS, ("un código interno", _regla_de_codigos_internos())):
        for encontrado in regla.finditer(plano):
            hallazgo = f"{motivo} («{encontrado.group(0)}»)"
            if hallazgo not in hallazgos:
                hallazgos.append(hallazgo)
    return hallazgos


def validar_sintesis(datos: Any) -> list[str]:
    """Problemas de la respuesta del modelo; vacía si trae el texto de la síntesis."""
    if not isinstance(datos, dict):
        return ["la respuesta debe ser un objeto JSON"]
    texto = datos.get("sintesis")
    if not isinstance(texto, str) or not texto.strip():
        return ['falta "sintesis" con el texto de la síntesis']
    return []


@dataclass
class Sintesis:
    texto: str
    avisos: list[str]  # lo que quedó mal aun después de regenerar; vacía si salió limpia
    intentos: int  # 1 si salió a la primera, 2 si hubo que regenerarla

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Sintesis":
        return cls(**datos)


def _primera_frase(relato: str) -> str:
    return re.split(r"(?<=[.!?…])\s+", relato.strip(), maxsplit=1)[0]


def _texto_de_reaccion(reaccion: Reaccion, persona: Persona | None, marca: str | None, capas: dict[str, Any]) -> str:
    """Una persona como se la contaría un colega: quién es, qué trae con la marca y qué hizo.

    Va todo en palabras de gente: sin códigos de consecuencia ni capas. Del relato solo la
    primera frase (edad, oficio, dónde vive); el resto de su vida ya se nota en lo que dijo.
    """
    lineas = [f"{reaccion.persona.upper()} — {COMO_SE_DICE[reaccion.consecuencia]}"]
    if persona:
        lineas.append(f"Quién es: {_primera_frase(persona.relato)}")
        if marca:
            relacion = capas["relacion_marca"]["opciones"][persona.marca["relacion"]]
            lineas.append(f"Con {marca}: {relacion}. {persona.marca['detalle']}")
    lineas += _ruta(reaccion)
    return "\n".join(lineas)


def _ruta(reaccion: Reaccion) -> list[str]:
    """Lo que le llegó a la persona, qué la detuvo o no, qué pensó y lo que contaría."""
    lineas = [
        f"Le llegó: {reaccion.exposicion}",
        f"{'Se detuvo' if reaccion.se_detuvo else 'No se detuvo'}: {reaccion.por_que}",
    ]
    for clave in PREGUNTAS_DE_LECTURA if reaccion.lectura else ():
        lineas.append(f"· {ETIQUETAS_DE_LECTURA[clave]} {reaccion.lectura[clave]}")
    lineas.append(f'Lo que contaría: "{reaccion.testimonio}"')
    return lineas


def _texto_del_grupo(sim: Simulacion, grupo: Grupo) -> str:
    respondieron = len(sim.reacciones)
    lineas = [f"Público: {grupo.publico}"]
    if sim.marca:
        lineas.append(f"Marca: {sim.marca}")
    lineas.append(f"Personas que respondieron: {respondieron}")
    if sim.fallas:
        lineas.append(
            f"No se pudo simular a {', '.join(sim.fallas)}: no las cuentes en nada; "
            f"todo conteo es sobre las {respondieron} que sí respondieron."
        )
    return "\n".join(lineas)


def _variables(sim: Simulacion, grupo: Grupo) -> dict[str, str]:
    capas = cargar_capas()
    personas = {p.nombre: p for p in grupo.personas}
    reacciones = "\n\n".join(_texto_de_reaccion(r, personas.get(r.persona), sim.marca, capas) for r in sim.reacciones)
    return {
        "grupo": _texto_del_grupo(sim, grupo),
        "canal": cargar_canales()["canales"][sim.pieza.canal]["nombre"],
        "pieza": sim.pieza.texto,
        "visual": texto_visual(sim.pieza.visual),
        # Sin las dudas: son del informe, y a quien resume solo le sirve lo que las personas tenían.
        "prelectura": sim.prelectura.a_texto(),
        "reacciones": reacciones,
    }


def _correcciones(problemas: list[str]) -> str:
    return "CORRIGE ESTO respecto a tu intento anterior:\n" + "\n".join(f"- {p}" for p in problemas)


_COMO_CORREGIR = (
    "los conteos van en palabras (\"dos de seis\") y lo demás como lo diría un amigo, "
    "sin porcentajes ni términos de psicología"
)


def _redactar(
    archivo_del_prompt: str,
    variables: dict[str, str],
    modelo: Any,
    revisar: Callable[[str], list[str]] = lambda texto: [],
) -> Sintesis:
    """Pide el texto al modelo principal y lo regenera una vez si trae jerga o `revisar` objeta algo.

    Si el detector o `revisar` encuentran algo se regenera, diciéndole qué; si sigue ahí se
    entrega con aviso, en vez de esconderlo o de tirar lo ya pagado.
    """
    prompt = leer_texto(RAIZ / "prompts" / archivo_del_prompt)
    sucias: list[tuple[str, list[str]]] = []
    problemas: list[str] = []
    correcciones = ""
    for intento in range(1, INTENTOS_DE_SINTESIS + 1):
        datos = modelo.json(
            prompt, rol="principal", max_tokens=TOPE_DE_TOKENS_DE_SINTESIS, correcciones=correcciones, **variables
        )
        problemas = validar_sintesis(datos)
        if problemas:
            correcciones = _correcciones(problemas)
            continue
        texto = datos["sintesis"].strip()
        hallazgos, objeciones = detectar_jerga(texto), revisar(texto)
        if not hallazgos and not objeciones:
            return Sintesis(texto=texto, avisos=[], intentos=intento)
        avisos = [f"Quedó {h} en la síntesis aun después de regenerarla." for h in hallazgos]
        avisos += [f"Aun después de regenerarla, {o}." for o in objeciones]
        sucias.append((texto, avisos))
        correcciones = _correcciones(
            [*(f"escribiste {h}" for h in hallazgos), *objeciones, *([_COMO_CORREGIR] if hallazgos else [])]
        )
    if not sucias:
        raise ErrorSintesis("La síntesis no salió válida:\n" + "\n".join(f"- {p}" for p in problemas))
    # La menos sucia; si empatan, la última, que ya vino con la corrección.
    texto, avisos = min(reversed(sucias), key=lambda intento: len(intento[1]))
    return Sintesis(texto=texto, avisos=avisos, intentos=INTENTOS_DE_SINTESIS)


def sintetizar(sim: Simulacion, grupo: Grupo, modelo: Any) -> Sintesis:
    """El resumen de colega de lo que pasó en el grupo, sin porcentajes ni jerga.

    Va con el modelo principal y en una sola llamada para todo el grupo: agrupar por patrón
    exige ver a todas juntas, y aquí ya no hay nada que contagiar, porque cada persona
    hizo su ruta por su cuenta.
    """
    if not sim.reacciones:
        raise ErrorSintesis("No hay reacciones que resumir: nadie del grupo pudo ser simulado.")
    return _redactar("sintesis.md", _variables(sim, grupo), modelo)


@contextmanager
def _cobrando(destino: Any, modelo: Any) -> Iterator[None]:
    """Suma a `destino.costo` y `destino.segundos` lo que gaste y tarde el bloque, aunque falle:
    esas llamadas ya se pagaron."""
    inicio, antes = time.time(), foto_del_costo(modelo)
    try:
        yield
    finally:
        despues = foto_del_costo(modelo)
        for clave in despues:
            destino.costo[clave] += despues[clave] - antes[clave]
        destino.costo["usd"] = round(destino.costo["usd"], 6)
        destino.segundos = round(destino.segundos + time.time() - inicio, 1)


def agregar_sintesis(
    sim: Simulacion, grupo: Grupo, modelo: Any, *, avisar: Callable[[str], None] = lambda texto: None
) -> None:
    """Hace la síntesis de la corrida, la deja en `sim` y le suma lo que costó y tardó."""
    avisar("Armando la síntesis...")
    with _cobrando(sim, modelo):
        sintesis = sintetizar(sim, grupo, modelo)
    sim.sintesis = sintesis.a_dict()


@dataclass
class Comparacion:
    """Dos piezas frente al mismo grupo: las dos corridas completas y lo que cambió entre ellas."""

    fecha: str
    grupo: str
    marca: str | None
    a: Simulacion
    b: Simulacion
    costo: dict[str, Any]  # lo de las dos corridas más la síntesis comparativa
    segundos: float
    id: str = ""
    sintesis: dict[str, Any] | None = None

    def parejas(self) -> list[tuple[Reaccion, Reaccion]]:
        """Quienes respondieron a las dos piezas, en el orden del grupo."""
        de_b = {r.persona: r for r in self.b.reacciones}
        return [(r, de_b[r.persona]) for r in self.a.reacciones if r.persona in de_b]

    def cambiaron(self) -> list[str]:
        return [a.persona for a, b in self.parejas() if a.consecuencia != b.consecuencia]

    def sin_pareja(self) -> dict[str, str]:
        """Quienes no pudieron ser simuladas con una de las dos piezas y por eso no se comparan."""
        faltas: dict[str, str] = {}
        for etiqueta, sim in (("A", self.a), ("B", self.b)):
            for nombre, motivo in sim.fallas.items():
                faltas[nombre] = f"no se pudo simular con la pieza {etiqueta}: {motivo}"
        return faltas

    def a_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "fecha": self.fecha,
            "grupo": self.grupo,
            "marca": self.marca,
            "a": self.a.a_dict(),
            "b": self.b.a_dict(),
            "costo": self.costo,
            "segundos": self.segundos,
            "sintesis": self.sintesis,
        }

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Comparacion":
        return cls(
            id=datos["id"],
            fecha=datos["fecha"],
            grupo=datos["grupo"],
            marca=datos["marca"],
            a=Simulacion.desde_dict(datos["a"]),
            b=Simulacion.desde_dict(datos["b"]),
            costo=datos["costo"],
            segundos=datos["segundos"],
            sintesis=datos.get("sintesis"),
        )


def correr_comparacion(
    grupo: Grupo, pieza_a: Pieza, pieza_b: Pieza, modelo: Any, *, avisar: Callable[[str], None] = lambda texto: None
) -> Comparacion:
    """Las dos piezas frente al mismo `grupo` ya cargado: nadie se regenera entre una y otra.

    Cada pieza tiene su propia pre-lectura y cada persona la vive por su cuenta. Van una
    tras otra y no a la vez, para no duplicar las llamadas simultáneas contra el proveedor.
    """
    sim_a = correr_simulacion(grupo, pieza_a, modelo, avisar=lambda texto: avisar(f"Pieza A: {texto}"))
    sim_b = correr_simulacion(grupo, pieza_b, modelo, avisar=lambda texto: avisar(f"Pieza B: {texto}"))
    costo = {clave: sim_a.costo[clave] + sim_b.costo[clave] for clave in sim_a.costo}
    costo["usd"] = round(costo["usd"], 6)
    ahora = datetime.now()
    return Comparacion(
        id=f"{ahora.strftime('%Y%m%d-%H%M%S')}-{grupo.nombre}-comparacion",
        fecha=ahora.isoformat(timespec="seconds"),
        grupo=grupo.nombre,
        marca=grupo.marca,
        a=sim_a,
        b=sim_b,
        costo=costo,
        segundos=round(sim_a.segundos + sim_b.segundos, 1),
    )


def _texto_de_pareja(
    a: Reaccion, b: Reaccion, persona: Persona | None, marca: str | None, capas: dict[str, Any]
) -> str:
    """Una persona con las dos piezas, y dicho en la primera línea si su reacción cambió."""
    if a.consecuencia != b.consecuencia:
        cambio = f"CAMBIÓ: de «{COMO_SE_DICE[a.consecuencia]}» con la A a «{COMO_SE_DICE[b.consecuencia]}» con la B"
    else:
        cambio = f"IGUAL en las dos: «{COMO_SE_DICE[a.consecuencia]}»"
    lineas = [f"{a.persona.upper()} — {cambio}"]
    if persona:
        lineas.append(f"Quién es: {_primera_frase(persona.relato)}")
        if marca:
            relacion = capas["relacion_marca"]["opciones"][persona.marca["relacion"]]
            lineas.append(f"Con {marca}: {relacion}. {persona.marca['detalle']}")
    for etiqueta, reaccion in (("A", a), ("B", b)):
        lineas.append(f"Con la pieza {etiqueta}:")
        lineas += [f"  {linea}" for linea in _ruta(reaccion)]
    return "\n".join(lineas)


def _variables_de_comparacion(comp: Comparacion, grupo: Grupo) -> dict[str, str]:
    capas = cargar_capas()
    personas = {p.nombre: p for p in grupo.personas}
    parejas = comp.parejas()
    lineas = [f"Público: {grupo.publico}"]
    if comp.marca:
        lineas.append(f"Marca: {comp.marca}")
    lineas.append(f"Personas que respondieron a las dos piezas: {len(parejas)}")
    if sin_pareja := comp.sin_pareja():
        lineas.append(
            f"No se compara a {', '.join(sin_pareja)}: no las cuentes en nada; "
            f"todo conteo es sobre las {len(parejas)} que respondieron a las dos."
        )
    return {
        "grupo": "\n".join(lineas),
        "canal": cargar_canales()["canales"][comp.a.pieza.canal]["nombre"],
        "pieza_a": comp.a.pieza.texto,
        "visual_a": texto_visual(comp.a.pieza.visual),
        "prelectura_a": comp.a.prelectura.a_texto(),
        "pieza_b": comp.b.pieza.texto,
        "visual_b": texto_visual(comp.b.pieza.visual),
        "prelectura_b": comp.b.prelectura.a_texto(),
        "parejas": "\n\n".join(_texto_de_pareja(a, b, personas.get(a.persona), comp.marca, capas) for a, b in parejas),
    }


def _sin_nombrar(texto: str, nombres: list[str]) -> list[str]:
    """Las que el texto no menciona, por su primer nombre y sin importar las tildes."""
    plano = texto.lower().translate(_SIN_TILDES)
    faltan = []
    for nombre in nombres:
        primero = nombre.split()[0].lower().translate(_SIN_TILDES)
        if not re.search(rf"\b{re.escape(primero)}\b", plano):
            faltan.append(nombre)
    return faltan


def sintetizar_comparacion(comp: Comparacion, grupo: Grupo, modelo: Any) -> Sintesis:
    """Qué cambió entre las dos piezas, en quiénes y por qué, en una llamada para todo el grupo.

    Quién cambió lo decide el código (cambió la consecuencia) y se le dice al modelo ya resuelto.
    Además se exige que la síntesis nombre a cada una de las que cambiaron (criterio 8 del spec):
    si no lo hace se regenera una vez, y si no se corrige se entrega con aviso.
    """
    if not comp.parejas():
        raise ErrorSintesis("No hay a quién comparar: nadie del grupo respondió a las dos piezas.")
    cambiaron = comp.cambiaron()

    def revisar(texto: str) -> list[str]:
        return [f"no nombra a {n}, cuya reacción cambió entre las dos piezas" for n in _sin_nombrar(texto, cambiaron)]

    return _redactar("comparacion.md", _variables_de_comparacion(comp, grupo), modelo, revisar)


def agregar_sintesis_de_comparacion(
    comp: Comparacion, grupo: Grupo, modelo: Any, *, avisar: Callable[[str], None] = lambda texto: None
) -> None:
    """Hace la síntesis comparativa, la deja en `comp` y le suma lo que costó y tardó."""
    avisar("Armando la síntesis de la comparación...")
    with _cobrando(comp, modelo):
        sintesis = sintetizar_comparacion(comp, grupo, modelo)
    comp.sintesis = sintesis.a_dict()
