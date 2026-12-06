"""Simulación: la pieza, el conocimiento de canales, la pre-lectura y la ruta de cada persona."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Callable

from previa.almacen import RAIZ, leer_json, leer_texto
from previa.modelo import ErrorRespuestaModelo
from previa.personas import Grupo, Persona, cargar_capas

INTENTOS_DE_PRELECTURA = 2  # la primera vez y una corrección
CERTEZAS = ("alta", "baja")
INTENTOS_DE_SIMULACION = 2  # la primera vez y una corrección
MAX_EN_PARALELO = 6
# El razonamiento interno del modelo cuenta dentro del tope (aprendizaje de agentes/ y del grupo).
TOPE_DE_TOKENS_DE_PERSONA = 12288
FRASES_DEL_TESTIMONIO = (2, 4)


class ErrorSimulacion(Exception):
    """La pieza, el canal o la pre-lectura no sirven."""


def cargar_canales() -> dict[str, Any]:
    return leer_json(RAIZ / "conocimiento" / "canales.json")


def _canal_valido(canal: str) -> str:
    nombre = canal.strip().lower()
    disponibles = cargar_canales()["canales"]
    if nombre not in disponibles:
        raise ErrorSimulacion(f"Canal desconocido: {canal!r}. Canales disponibles: {', '.join(disponibles)}.")
    return nombre


@dataclass
class Pieza:
    texto: str
    canal: str
    visual: str | None = None  # descripción en palabras de la imagen, si la hay
    formato: str | None = None  # sub-formato específico (ej. 'reels_ad', 'in_feed_ad')
    es_pauta: bool = True  # True si es anuncio patrocinado, False si es orgánico
    emisor: str | None = None  # quién publica o envía la pieza (ej. cuenta oficial, negocio nuevo)

    def __post_init__(self) -> None:
        if not self.texto.strip():
            raise ErrorSimulacion("La pieza está vacía.")
        self.canal = _canal_valido(self.canal)
        if self.formato:
            formatos = cargar_canales()["canales"][self.canal].get("formatos", {})
            if formatos and self.formato not in formatos:
                disponibles = ", ".join(formatos.keys())
                raise ErrorSimulacion(
                    f"Formato desconocido {self.formato!r} para el canal {self.canal!r}. "
                    f"Formatos disponibles: {disponibles}."
                )


def texto_de_canal(canal: str, formato: str | None = None, es_pauta: bool = True) -> str:
    """Cómo se lee una pieza en este canal; lo no verificado va marcado como tal."""
    datos = cargar_canales()["canales"][_canal_valido(canal)]
    tipo = "Anuncio publicitario patrocinado (Pauta)" if es_pauta else "Publicación orgánica"
    lineas = [f"{datos['nombre']} ({tipo}): {datos['criterio']}"]
    if formato and "formatos" in datos and formato in datos["formatos"]:
        f_info = datos["formatos"][formato]
        lineas.append(f"Formato específico [{f_info['nombre']}]: {f_info['criterio']}")
    lineas += [f"- {dato['afirmacion']} [{dato['estado']}]" for dato in datos["datos"]]
    return "\n".join(lineas)


def _texto_lleno(valor: Any) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


@dataclass
class Prelectura:
    referencias: list[dict[str, str]]
    promete: str
    pide: str
    tono: str
    dudas: list[str]

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Prelectura":
        return cls(**datos)

    def a_texto(self) -> str:
        """Lo que se le entrega a cada persona como lo que se sabe alrededor de la pieza.

        Sin las dudas: son del informe. Si la pre-lectura duda de si la promoción es
        real, pasárselo a las personas las hace desconfiar a todas por el mismo motivo,
        que no salió de ninguna de ellas.
        """
        lineas = []
        for r in self.referencias:
            aviso = " (no está confirmado)" if r["certeza"] == "baja" else ""
            lineas.append(f"- {r['que']}: {r['historia']}{aviso} Lo conoce: {r['quien_la_conoce'].rstrip('.')}.")
        if not lineas:
            lineas.append("- La pieza no nombra nada del mundo real que cargue historia.")
        lineas.append(f"La pieza promete: {self.promete}")
        lineas.append(f"Le pide a quien la lee: {self.pide}")
        lineas.append(f"Tono: {self.tono}")
        return "\n".join(lineas)

    def a_texto_para_informe(self) -> str:
        """Lo mismo que ven las personas, más lo que no se pudo saber de la pieza."""
        return "\n".join([self.a_texto(), *(f"No se sabe: {duda}" for duda in self.dudas)])


def validar_prelectura(datos: Any) -> list[str]:
    """Problemas de la pre-lectura; vacía si trae todo con la forma pedida."""
    if not isinstance(datos, dict):
        return ["la respuesta debe ser un objeto JSON"]
    problemas = [f"falta {campo}" for campo in ("promete", "pide", "tono") if not _texto_lleno(datos.get(campo))]
    dudas = datos.get("dudas")
    if not isinstance(dudas, list) or not all(_texto_lleno(d) for d in dudas):
        problemas.append("dudas debe ser una lista de frases (vacía si no hay)")
    referencias = datos.get("referencias")
    if not isinstance(referencias, list):
        return problemas + ["referencias debe ser una lista (vacía si no hay)"]
    for i, r in enumerate(referencias, 1):
        if not isinstance(r, dict):
            problemas.append(f"la referencia {i} no es un objeto")
            continue
        for campo in ("que", "historia", "quien_la_conoce"):
            if not _texto_lleno(r.get(campo)):
                problemas.append(f"la referencia {i} no trae {campo}")
        if r.get("certeza") not in CERTEZAS:
            problemas.append(f"la referencia {i} debe tener certeza {' o '.join(CERTEZAS)}")
    return problemas


def texto_visual(visual: str | None, emisor: str | None = None) -> str:
    partes = []
    if emisor:
        partes.append(f"EMISOR (quién publica o envía la pieza): {emisor}")
    if visual:
        partes.append(f"IMAGEN (la pieza la incluye; descrita en palabras): {visual}")
    return "\n".join(partes)


def prelectura(pieza: Pieza, modelo: Any) -> Prelectura:
    """Lee la pieza una sola vez, con el modelo principal, antes de ponerla frente a las personas.

    Se hace aparte y con el modelo principal porque el conocimiento del mundo es
    justo lo que fallan los modelos baratos; hacerlo una vez por pieza sale más
    barato que en cada persona. Si el modelo duda, lo marca en vez de inventar.
    """
    prompt = leer_texto(RAIZ / "prompts" / "prelectura.md")
    nombre_canal = cargar_canales()["canales"][pieza.canal]["nombre"]
    correcciones = ""
    for _ in range(INTENTOS_DE_PRELECTURA):
        datos = modelo.json(
            prompt,
            rol="principal",
            pieza=pieza.texto,
            canal=nombre_canal,
            visual=texto_visual(pieza.visual, pieza.emisor),
            correcciones=correcciones,
        )
        problemas = validar_prelectura(datos)
        if not problemas:
            return Prelectura(
                referencias=datos["referencias"],
                promete=datos["promete"],
                pide=datos["pide"],
                tono=datos["tono"],
                dudas=datos["dudas"],
            )
        correcciones = "CORRIGE ESTO respecto a tu intento anterior:\n" + "\n".join(f"- {p}" for p in problemas)
    raise ErrorSimulacion("La pre-lectura no salió válida:\n" + "\n".join(f"- {p}" for p in problemas))


class Consecuencia(str, Enum):
    NI_LO_VIO = "ni_lo_vio"
    LO_IGNORA = "lo_ignora"
    ACTUA = "actua"
    DESCONFIA = "desconfia"
    SE_VA_CALLADO = "se_va_callado"
    RECLAMA = "reclama"


PREGUNTAS_DE_LECTURA = (
    "bueno_o_malo",
    "le_cree",
    "la_entienden",
    "decide_con_calma",
    "encaja_con_lo_que_valora",
    "le_gusta_como_se_ve_y_suena",
    "que_dirian_los_suyos",
    "que_trae_con_la_marca",
)

_PRIMERA_PERSONA = re.compile(r"\b(yo|me|mi|mis|mí|conmigo|nos|nosotr[oa]s|mío|mía|míos|mías)\b", re.IGNORECASE)


@dataclass
class Reaccion:
    persona: str
    exposicion: str
    se_detuvo: bool
    por_que: str  # por qué se detuvo o no, en su voz
    lectura: dict[str, str]  # las 8 preguntas; vacío si no se detuvo
    consecuencia: Consecuencia
    testimonio: str
    # Ejes estructurados de diagnóstico (opcionales para mantener compatibilidad con corridas previas).
    emocion_dominante: str | None = None
    punto_confuso: str | None = None
    objecion_principal: str | None = None

    def a_dict(self) -> dict[str, Any]:
        datos = {**asdict(self), "consecuencia": self.consecuencia.value}
        for campo in ("emocion_dominante", "punto_confuso", "objecion_principal"):
            if datos[campo] is None:
                del datos[campo]
        return datos

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Reaccion":
        return cls(**{**datos, "consecuencia": Consecuencia(datos["consecuencia"])})

    @classmethod
    def desde_json(cls, datos: dict[str, Any], *, persona: str) -> "Reaccion":
        """Arma la reacción desde un JSON que ya pasó `validar_reaccion`."""
        def _limpiar(campo: str) -> str | None:
            valor = datos.get(campo)
            return valor.strip() or None if isinstance(valor, str) else None

        return cls(
            persona=persona,
            exposicion=datos["exposicion"],
            se_detuvo=datos["se_detuvo"],
            por_que=datos["por_que"],
            lectura=datos["lectura"],
            consecuencia=Consecuencia(datos["consecuencia"].strip().lower()),
            testimonio=datos["testimonio"],
            emocion_dominante=_limpiar("emocion_dominante"),
            punto_confuso=_limpiar("punto_confuso"),
            objecion_principal=_limpiar("objecion_principal"),
        )


def _frases(texto: str) -> int:
    return len([f for f in re.split(r"(?<=[.!?…])\s+", texto.strip()) if f.strip()])


def validar_reaccion(datos: Any) -> list[str]:
    """Problemas de la reacción; vacía si la ruta está completa y es coherente.

    La coherencia es lo que importa: ni_lo_vio va con lectura vacía y solo con eso;
    quien se detuvo responde las ocho preguntas y termina en otra consecuencia.
    """
    if not isinstance(datos, dict):
        return ["la respuesta debe ser un objeto JSON"]
    problemas = [f"falta {c}" for c in ("exposicion", "por_que") if not _texto_lleno(datos.get(c))]

    se_detuvo = datos.get("se_detuvo")
    if not isinstance(se_detuvo, bool):
        problemas.append("se_detuvo debe ser true o false")

    valor = datos.get("consecuencia")
    valores = [c.value for c in Consecuencia]
    consecuencia = valor.strip().lower() if isinstance(valor, str) else None
    if consecuencia not in valores:
        problemas.append("consecuencia debe ser una de: " + ", ".join(valores))
    elif isinstance(se_detuvo, bool):
        if not se_detuvo and consecuencia != Consecuencia.NI_LO_VIO:
            problemas.append("si no se detuvo, la consecuencia es ni_lo_vio")
        if se_detuvo and consecuencia == Consecuencia.NI_LO_VIO:
            problemas.append("ni_lo_vio es solo para quien no se detuvo")

    lectura = datos.get("lectura")
    if not isinstance(lectura, dict):
        problemas.append("lectura debe ser un objeto (vacío si no se detuvo)")
    elif se_detuvo is False:
        if lectura:
            problemas.append("si no se detuvo, la lectura va vacía")
    elif se_detuvo is True:
        if set(lectura) != set(PREGUNTAS_DE_LECTURA):
            problemas.append("la lectura debe traer exactamente: " + ", ".join(PREGUNTAS_DE_LECTURA))
        vacias = [k for k in PREGUNTAS_DE_LECTURA if not _texto_lleno(lectura.get(k))]
        if vacias and set(lectura) == set(PREGUNTAS_DE_LECTURA):
            problemas.append("hay respuestas vacías en la lectura: " + ", ".join(vacias))

    testimonio = datos.get("testimonio")
    if not _texto_lleno(testimonio):
        problemas.append("falta testimonio")
    else:
        minimo, maximo = FRASES_DEL_TESTIMONIO
        if not minimo <= _frases(testimonio) <= maximo:
            problemas.append(f"el testimonio debe tener de {minimo} a {maximo} frases")
        if not _PRIMERA_PERSONA.search(testimonio):
            problemas.append("el testimonio debe estar en primera persona (yo, me, mi...)")

    for campo in ("emocion_dominante", "punto_confuso", "objecion_principal"):
        if campo in datos and datos[campo] is not None and not isinstance(datos[campo], str):
            problemas.append(f"{campo} debe ser texto o null")
    return problemas


def _ficha(persona: Persona, capas: dict[str, Any]) -> str:
    """Lo que la persona tiene presente, con las capas dichas en lenguaje corriente."""
    contexto, situacion = persona.contexto, persona.situacion
    valores = "; ".join(capas["valores"]["opciones"][v] for v in persona.valores)
    rasgos = "; ".join(f"{capas['rasgos']['dimensiones'][d]}: {nivel}" for d, nivel in persona.rasgos.items())
    return "\n".join(
        [
            f"- Tu círculo cercano: {contexto['circulo_cercano']}",
            f"- Tu entorno: {contexto['entorno']}",
            f"- Tu cultura: {contexto['cultura']}",
            f"- Tu etapa de vida: {situacion['etapa_de_vida']}",
            f"- Lo que te preocupa hoy: {situacion['preocupaciones']}",
            f"- Cómo vas de plata y de ánimo en el mes: {situacion['momento_del_mes']}",
            f"- Tu tiempo y tu paciencia para una pieza como esta: {situacion['tiempo_y_paciencia']}",
            f"- Lo que más valoras: {valores}",
            f"- Cómo eres (bajo, medio o alto en cada cosa): {rasgos}",
        ]
    )


def _relacion_con_la_marca(persona: Persona, marca: str | None, capas: dict[str, Any]) -> str:
    if not marca:
        return "No hay una marca en este ejercicio: no traes historia previa con quien manda la pieza."
    relacion = capas["relacion_marca"]["opciones"][persona.marca["relacion"]]
    return f"Con {marca}: {relacion}. {persona.marca['detalle']}"


def _uso_del_canal(persona: Persona, canal: str, nombre_canal: str) -> str:
    uso = persona.canales.get(canal)
    if uso:
        return f"{nombre_canal}: {uso}"
    return f"No sueles usar {nombre_canal}, así que es poco probable que una pieza por ahí te llegue."


def simular(persona: Persona, pieza: Pieza, prelectura: Prelectura, modelo: Any, *, marca: str | None = None) -> Reaccion:
    """Pone a una persona frente a la pieza, sola.

    No recibe lo que dijeron las demás: si lo viera, el grupo se contagia y
    terminan sonando a una sola persona. Por eso aquí solo entran esta persona,
    la pieza y la pre-lectura, que es igual para todas.
    """
    capas = cargar_capas()
    nombre_canal = cargar_canales()["canales"][pieza.canal]["nombre"]
    prompt = leer_texto(RAIZ / "prompts" / "simulacion.md")
    correcciones = ""
    for _ in range(INTENTOS_DE_SIMULACION):
        datos = modelo.json(
            prompt,
            rol="personas",
            max_tokens=TOPE_DE_TOKENS_DE_PERSONA,
            nombre=persona.nombre,
            relato=persona.relato,
            ficha=_ficha(persona, capas),
            marca_y_relacion=_relacion_con_la_marca(persona, marca, capas),
            uso_del_canal=_uso_del_canal(persona, pieza.canal, nombre_canal),
            criterio_del_canal=texto_de_canal(pieza.canal, pieza.formato, pieza.es_pauta),
            prelectura=prelectura.a_texto(),
            canal=nombre_canal,
            pieza=pieza.texto,
            visual=texto_visual(pieza.visual, pieza.emisor),
            correcciones=correcciones,
        )
        problemas = validar_reaccion(datos)
        if not problemas:
            return Reaccion.desde_json(datos, persona=persona.nombre)
        correcciones = "CORRIGE ESTO respecto a tu intento anterior:\n" + "\n".join(f"- {p}" for p in problemas)
    raise ErrorSimulacion(f"No se pudo simular a {persona.nombre}:\n" + "\n".join(f"- {p}" for p in problemas))


def simular_grupo(
    grupo: Grupo, pieza: Pieza, prelectura: Prelectura, modelo: Any
) -> tuple[list[Reaccion], dict[str, str]]:
    """Simula a todo el grupo, cada persona en su llamada aislada y en paralelo.

    Devuelve las reacciones (en el orden del grupo) y, aparte, las personas que no
    se pudieron simular con el motivo: nunca se rellena una reacción en silencio, y
    una falla no tira a la basura las llamadas de las demás, que ya se pagaron.
    """

    def una(persona: Persona) -> tuple[Reaccion | None, str | None]:
        try:
            return simular(persona, pieza, prelectura, modelo, marca=grupo.marca), None
        except (ErrorSimulacion, ErrorRespuestaModelo) as error:
            return None, str(error)

    with ThreadPoolExecutor(max_workers=MAX_EN_PARALELO) as hilos:
        resultados = list(hilos.map(una, grupo.personas))
    reacciones = [reaccion for reaccion, _ in resultados if reaccion]
    fallas = {p.nombre: error for p, (_, error) in zip(grupo.personas, resultados) if error}
    return reacciones, fallas


# Cómo se dice cada consecuencia hacia afuera: sin códigos internos.
COMO_SE_DICE = {
    Consecuencia.NI_LO_VIO: "Ni lo vio",
    Consecuencia.LO_IGNORA: "Lo vio y siguió de largo",
    Consecuencia.ACTUA: "Actúa (compra, responde, comparte)",
    Consecuencia.DESCONFIA: "Se queda, pero desconfiando",
    Consecuencia.SE_VA_CALLADO: "Se va callado",
    Consecuencia.RECLAMA: "Reclama en público",
}

# Las preguntas como las responde la persona: en primera persona.
ETIQUETAS_DE_LECTURA = {
    "bueno_o_malo": "¿Es bueno o malo para mí?",
    "le_cree": "¿Le creo, o me suena a cuento?",
    "la_entienden": "¿Siento que me entienden, o que me echan la culpa?",
    "decide_con_calma": "¿Puedo decidir con calma, o siento que me acorralan?",
    "encaja_con_lo_que_valora": "¿Encaja con lo que valoro?",
    "le_gusta_como_se_ve_y_suena": "¿Me gusta cómo se ve y cómo suena?",
    "que_dirian_los_suyos": "¿Qué dirían los míos?",
    "que_trae_con_la_marca": "¿Qué traigo yo con esta marca?",
}


@dataclass
class Simulacion:
    """Una corrida completa: lo que se probó, lo que hizo cada persona y lo que costó."""

    fecha: str
    grupo: str
    marca: str | None
    pieza: Pieza
    prelectura: Prelectura
    reacciones: list[Reaccion]
    fallas: dict[str, str]
    costo: dict[str, Any]  # llamadas, tokens_entrada, tokens_salida, usd
    segundos: float
    id: str = ""
    # El resumen de colega (`previa.sintesis.Sintesis` hecho diccionario). Va como diccionario
    # porque `sintesis` depende de este módulo y no al revés; `None` si todavía no se hizo.
    sintesis: dict[str, Any] | None = None

    def a_dict(self) -> dict[str, Any]:
        pieza_dict = asdict(self.pieza)
        if pieza_dict.get("emisor") is None:
            pieza_dict.pop("emisor", None)
        return {
            "id": self.id,
            "fecha": self.fecha,
            "grupo": self.grupo,
            "marca": self.marca,
            "pieza": pieza_dict,
            "prelectura": self.prelectura.a_dict(),
            "reacciones": [r.a_dict() for r in self.reacciones],
            "fallas": self.fallas,
            "costo": self.costo,
            "segundos": self.segundos,
            "sintesis": self.sintesis,
        }

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Simulacion":
        return cls(
            id=datos["id"],
            fecha=datos["fecha"],
            grupo=datos["grupo"],
            marca=datos["marca"],
            pieza=Pieza(**datos["pieza"]),
            prelectura=Prelectura.desde_dict(datos["prelectura"]),
            reacciones=[Reaccion.desde_dict(r) for r in datos["reacciones"]],
            fallas=datos["fallas"],
            costo=datos["costo"],
            segundos=datos["segundos"],
            sintesis=datos.get("sintesis"),  # las corridas anteriores a la síntesis no la traen
        )


def foto_del_costo(modelo: Any) -> dict[str, Any]:
    c = modelo.costo
    return {"llamadas": c.llamadas, "tokens_entrada": c.tokens_entrada, "tokens_salida": c.tokens_salida, "usd": c.usd}


def correr_simulacion(
    grupo: Grupo, pieza: Pieza, modelo: Any, *, avisar: Callable[[str], None] = lambda texto: None
) -> Simulacion:
    """Pre-lectura de la pieza y después cada persona por su cuenta, midiendo tiempo y costo.

    El costo es lo que gastó esta corrida, aunque el modelo ya traiga gasto anterior.
    `id` queda como el nombre base; al guardarla se le puede sumar un número si ya existe.
    """
    inicio = time.time()
    antes = foto_del_costo(modelo)
    avisar("Leyendo la pieza...")
    lectura = prelectura(pieza, modelo)
    avisar(f"Simulando a {len(grupo.personas)} personas, cada una por su cuenta...")
    reacciones, fallas = simular_grupo(grupo, pieza, lectura, modelo)
    despues = foto_del_costo(modelo)
    costo = {clave: despues[clave] - antes[clave] for clave in despues}
    costo["usd"] = round(costo["usd"], 6)
    ahora = datetime.now()
    return Simulacion(
        id=f"{ahora.strftime('%Y%m%d-%H%M%S')}-{grupo.nombre}",
        fecha=ahora.isoformat(timespec="seconds"),
        grupo=grupo.nombre,
        marca=grupo.marca,
        pieza=pieza,
        prelectura=lectura,
        reacciones=reacciones,
        fallas=fallas,
        costo=costo,
        segundos=round(time.time() - inicio, 1),
    )
