"""Agente estratega: antes de simular, lee la pieza y propone el panel que de verdad la recibiría.

La web lo muestra en el primer paso para que la agencia no tenga que describir el público a mano:
dice en qué ciudad, qué público (el texto exacto que después recibe `generar_grupo`) y cómo se
reparten las personas por zonas de esa ciudad. Es una propuesta, no una decisión: la agencia
puede editar el público antes de lanzar la simulación.

No inventa historia con la marca. Si quienes reciben la pieza ya le compran o tienen una queja no
se sabe leyendo el copy, y es justo lo que más pesa en cómo reacciona cada persona (la pregunta 8
del spec pesa más que todas las demás); si importa, va en las dudas para que la agencia lo cuente.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

from previa.almacen import RAIZ, leer_texto
from previa.personas import N_MAX, N_MIN
from previa.simulacion import Pieza, cargar_canales, texto_visual
from previa.sintesis import detectar_jerga

INTENTOS_DE_PROPUESTA = 2  # la primera vez y una corrección
# El público viaja tal cual a `generar_grupo` y la agencia lo edita a mano: una o dos frases, no un informe.
MAX_CARACTERES_DEL_PUBLICO = 400
RAZONES = (1, 4)  # cuántas razones, como mínimo y como máximo
# Lo que algunos modelos escriben entre comillas cuando querían decir null: pasaría como el nombre de una marca.
_MARCAS_QUE_NO_SON_MARCA = ("null", "none", "ninguna", "n/a", "na", "no aplica")
_MARCAS_QUE_EMPIEZAN_SIN_SERLO = ("sin marca", "no especific", "desconocid", "no nombra", "no hay", "no se menciona")


class ErrorEstratega(Exception):
    """El tamaño del panel no sirve, o el modelo no devolvió una propuesta válida."""


@dataclass
class Zona:
    zona: str  # barrio, comuna o municipio
    personas: int
    perfil: str  # quiénes son, en una frase
    nse: int | None = None  # estrato socioeconómico 1 al 6

    def a_dict(self) -> dict[str, Any]:
        d = {"zona": self.zona, "personas": self.personas, "perfil": self.perfil}
        if self.nse is not None:
            d["nse"] = self.nse
        return d


@dataclass
class Propuesta:
    ciudad: str
    publico: str  # el texto exacto que recibe `generar_grupo`, con el reparto por zonas
    marca: str | None
    zonas: list[Zona]
    razones: list[str]  # por qué este panel, en lenguaje de gente
    dudas: list[str]  # lo que no se pudo saber de la pieza; vacía si no hay
    alerta_formato: str | None = None  # advertencia de formato, o None si encaja bien
    reputacion: Any | None = None  # ExpedienteMarca de redes sociales o None si no aplica

    def a_dict(self) -> dict[str, Any]:
        d = {
            "ciudad": self.ciudad,
            "publico": self.publico,
            "marca": self.marca,
            "zonas": [z.a_dict() for z in self.zonas],
            "razones": self.razones,
            "dudas": self.dudas,
        }
        if self.alerta_formato is not None:
            d["alerta_formato"] = self.alerta_formato
        if self.reputacion is not None:
            d["reputacion"] = self.reputacion.a_dict() if hasattr(self.reputacion, "a_dict") else self.reputacion
        return d

    @classmethod
    def desde_dict(cls, datos: dict[str, Any]) -> "Propuesta":
        from previa.reputacion import ExpedienteMarca
        rep_datos = datos.get("reputacion")
        reputacion = ExpedienteMarca.de_dict(rep_datos) if isinstance(rep_datos, dict) else None
        return cls(
            ciudad=datos["ciudad"],
            publico=datos["publico"],
            marca=datos["marca"],
            zonas=[
                Zona(
                    zona=z["zona"],
                    personas=z["personas"],
                    perfil=z["perfil"],
                    nse=int(z["nse"]) if z.get("nse") is not None else None,
                )
                for z in datos["zonas"]
            ],
            razones=list(datos["razones"]),
            dudas=list(datos["dudas"]),
            alerta_formato=datos.get("alerta_formato"),
            reputacion=reputacion,
        )


def _texto_lleno(valor: Any) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _para_comparar(texto: str) -> str:
    """En minúsculas, sin tildes y con espacios simples: "Medellín" y "medellin " son la misma pista."""
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    return " ".join("".join(c for c in descompuesto if not unicodedata.combining(c)).split())


def _palabras(texto: str) -> list[str]:
    return re.sub(r"[^\w]+", " ", _para_comparar(texto)).split()


def _respeta_la_pista(valor: Any, pista: str) -> bool:
    """Si `valor` nombra la pista, sin importar tildes, mayúsculas, guiones ni espacios.

    Contenida y no igual: con la pista "Medellín", "Medellín y el Valle de Aburrá" la respeta.
    Se compara por palabras enteras y no por letras sueltas, para que "coca cola" acepte
    "Coca-Cola" (si no, se pagaría una corrección por un guion) y "Oma" no acepte "Paloma".
    """
    if not isinstance(valor, str):
        return False
    buscada, palabras = "".join(_palabras(pista)), _palabras(valor)
    return bool(buscada) and any(
        "".join(palabras[inicio:fin]) == buscada
        for inicio in range(len(palabras))
        for fin in range(inicio + 1, len(palabras) + 1)
    )


def _no_es_marca(valor: str) -> bool:
    normal = _para_comparar(valor)
    return normal in _MARCAS_QUE_NO_SON_MARCA or normal.startswith(_MARCAS_QUE_EMPIEZAN_SIN_SERLO)


def _nombre_corto(zona: str) -> str:
    """El barrio sin su municipio ni aclaraciones: "La Magnolia, Envigado" -> "la magnolia"."""
    return _para_comparar(re.split(r"[,(]", zona, maxsplit=1)[0])


def _es_entero(valor: Any) -> bool:
    # bool es subclase de int en Python: sin excluirlo, "personas": true pasaría como 1.
    return isinstance(valor, int) and not isinstance(valor, bool)


def _problemas_de_zonas(zonas: Any, n: int) -> list[str]:
    if not isinstance(zonas, list) or not zonas:
        return ["zonas debe ser una lista con al menos una zona"]
    problemas: list[str] = []
    suma, se_puede_sumar = 0, True
    vistas: set[str] = set()
    for i, zona in enumerate(zonas, 1):
        if not isinstance(zona, dict):
            problemas.append(f"la zona {i} no es un objeto")
            se_puede_sumar = False
            continue
        for campo in ("zona", "perfil"):
            if not _texto_lleno(zona.get(campo)):
                problemas.append(f"la zona {i} no trae {campo}")
        if _texto_lleno(zona.get("zona")):
            nombre = _para_comparar(zona["zona"])
            if nombre in vistas:
                problemas.append(f'la zona {i} repite "{zona["zona"]}": junta sus personas en una sola zona o usa otra')
            vistas.add(nombre)
        personas = zona.get("personas")
        if not _es_entero(personas) or personas < 1:
            problemas.append(f"la zona {i} debe traer personas como un número entero de 1 o más")
            se_puede_sumar = False
        else:
            suma += personas
        nse = zona.get("nse")
        if nse is not None and (not _es_entero(nse) or not 1 <= nse <= 6):
            problemas.append(f"la zona {i} debe traer nse como un estrato entero entre 1 y 6")
    # Con una zona rota la suma no dice nada: ya hay un problema más preciso que corregir.
    if se_puede_sumar and suma != n:
        problemas.append(f"las personas de las zonas suman {suma} y deben sumar {n}")
    return problemas


def _textos_hacia_afuera(datos: dict[str, Any]) -> list[tuple[str, str]]:
    """Todo lo que la agencia lee en la propuesta, con dónde está cada texto."""
    textos = [(campo, datos[campo]) for campo in ("ciudad", "publico") if _texto_lleno(datos.get(campo))]
    if _texto_lleno(datos.get("alerta_formato")):
        textos.append(("la alerta de formato", datos["alerta_formato"]))
    zonas = datos.get("zonas")
    for i, zona in enumerate(zonas if isinstance(zonas, list) else [], 1):
        for campo, nombre in (("zona", "el nombre"), ("perfil", "el perfil")):
            if isinstance(zona, dict) and _texto_lleno(zona.get(campo)):
                textos.append((f"{nombre} de la zona {i}", zona[campo]))
    for lista, nombre in (("razones", "la razón"), ("dudas", "la duda")):
        valores = datos.get(lista)
        for i, texto in enumerate(valores if isinstance(valores, list) else [], 1):
            if _texto_lleno(texto):
                textos.append((f"{nombre} {i}", texto))
    return textos


def _zonas_que_faltan_en_el_publico(publico: str, zonas: list[dict[str, Any]]) -> list[str]:
    """Las zonas que el público no nombra: quien arma el grupo solo recibe el público, no las zonas."""
    nombrado = " ".join(_palabras(publico))
    return [z["zona"] for z in zonas if " ".join(_palabras(_nombre_corto(z["zona"]))) not in nombrado]


def validar_propuesta(
    datos: Any, n: int, *, marca: str | None = None, ciudad: str | None = None
) -> list[str]:
    """Problemas de la propuesta; vacía si sirve para armar un grupo de `n` personas.

    Las zonas tienen que sumar exactamente `n`: el reparto se le entrega a quien arma el grupo
    para que lo siga, y uno que no cuadra lo obligaría a adivinar a quién quitar o agregar.

    `marca` y `ciudad` son las pistas de la agencia, si las dio. La propuesta tiene que
    respetarlas: quien escribió "Medellín" en el primer paso no puede recibir en silencio un
    panel de Bogotá.
    """
    if not isinstance(datos, dict):
        return ["la respuesta debe ser un objeto JSON"]
    problemas = [f"falta {campo}" for campo in ("ciudad", "publico") if not _texto_lleno(datos.get(campo))]
    if ciudad and _texto_lleno(datos.get("ciudad")) and not _respeta_la_pista(datos["ciudad"], ciudad):
        problemas.append(f'ciudad debe ser la que dio la agencia ("{ciudad}"), no "{datos["ciudad"]}"')
    publico = datos.get("publico")
    if _texto_lleno(publico) and len(publico) > MAX_CARACTERES_DEL_PUBLICO:
        problemas.append(
            f"publico tiene {len(publico)} caracteres y debe tener {MAX_CARACTERES_DEL_PUBLICO} como mucho"
        )

    # Sin la clave no se sabe si la pieza no nombra marca o si el modelo la olvidó: se pide, no se supone.
    if "marca" not in datos:
        problemas.append("falta marca (null, sin comillas, si la pieza no nombra ninguna)")
    elif datos["marca"] is not None and (not _texto_lleno(datos["marca"]) or _no_es_marca(datos["marca"])):
        problemas.append("marca debe ser el nombre de la marca, o null (sin comillas) si la pieza no nombra ninguna")
    elif marca and not _respeta_la_pista(datos["marca"], marca):
        problemas.append(f'marca debe ser la que dio la agencia ("{marca}")')

    problemas_de_zonas = _problemas_de_zonas(datos.get("zonas"), n)
    problemas += problemas_de_zonas
    # Las zonas se le muestran a la agencia, pero a `generar_grupo` solo le llega el público: si no
    # las nombra, el panel que se simula no es el que la agencia aprobó.
    if not problemas_de_zonas and _texto_lleno(publico):
        for zona in _zonas_que_faltan_en_el_publico(publico, datos["zonas"]):
            problemas.append(f'publico debe nombrar la zona "{zona}" y cuántas personas salen de ahí')

    minimo, maximo = RAZONES
    razones = datos.get("razones")
    if (
        not isinstance(razones, list)
        or not minimo <= len(razones) <= maximo
        or not all(_texto_lleno(r) for r in razones)
    ):
        problemas.append(f"razones debe ser una lista de {minimo} a {maximo} frases")
    dudas = datos.get("dudas")
    if not isinstance(dudas, list) or not all(_texto_lleno(d) for d in dudas):
        problemas.append("dudas debe ser una lista de frases (vacía si no hay)")

    if "alerta_formato" in datos and datos["alerta_formato"] is not None:
        if not _texto_lleno(datos["alerta_formato"]):
            problemas.append("alerta_formato debe ser un texto con una observación o null si encaja bien")

    for donde, texto in _textos_hacia_afuera(datos):
        problemas += [f"{donde} trae {hallazgo}: dilo en lenguaje de gente" for hallazgo in detectar_jerga(texto)]
    return problemas


def proponer_panel(
    pieza: Pieza,
    modelo: Any,
    *,
    marca: str | None = None,
    ciudad: str | None = None,
    enfoque_nse: str | None = None,
    n: int = 6,
    sondear_reputacion: bool = False,
) -> Propuesta:
    """Lee la pieza con el modelo principal y propone a quiénes ponerla, repartidos por zonas."""
    if not _es_entero(n) or not N_MIN <= n <= N_MAX:
        raise ErrorEstratega(f"El panel debe tener entre {N_MIN} y {N_MAX} personas, no {n}.")
    prompt = leer_texto(RAIZ / "prompts" / "estratega.md")
    nombre_canal = cargar_canales()["canales"][pieza.canal]["nombre"]
    formato_detalle = "no especificado"
    if pieza.formato:
        f_info = cargar_canales()["canales"][pieza.canal].get("formatos", {}).get(pieza.formato)
        if f_info:
            tipo = "Pauta publicitaria" if pieza.es_pauta else "Contenido orgánico"
            formato_detalle = f"{f_info['nombre']} ({tipo}): {f_info['criterio']}"
    correcciones = ""
    for _ in range(INTENTOS_DE_PROPUESTA):
        datos = modelo.json(
            prompt,
            rol="principal",
            pieza=pieza.texto,
            canal=nombre_canal,
            formato=formato_detalle,
            visual=texto_visual(pieza.visual),
            marca=marca or "no la dieron: usa la que nombre la pieza, o null si no nombra ninguna",
            ciudad=ciudad or "no la dieron: dedúcela de la pieza",
            enfoque_nse=enfoque_nse or "no lo dieron: dedúcelo de la pieza",
            n=n,
            correcciones=correcciones,
        )
        problemas = validar_propuesta(datos, n, marca=marca, ciudad=ciudad)
        if not problemas:
            propuesta = Propuesta.desde_dict(datos)
            if sondear_reputacion and propuesta.marca:
                from previa.reputacion import obtener_reputacion_marca
                modo = "mock" if not hasattr(modelo, "proveedor") else "real"
                try:
                    propuesta.reputacion = obtener_reputacion_marca(
                        propuesta.marca, propuesta.ciudad, modo=modo, modelo=modelo
                    )
                except Exception:
                    pass
            return propuesta
        correcciones = "CORRIGE ESTO respecto a tu intento anterior:\n" + "\n".join(f"- {p}" for p in problemas)
    raise ErrorEstratega("La propuesta del panel no salió válida:\n" + "\n".join(f"- {p}" for p in problemas))
