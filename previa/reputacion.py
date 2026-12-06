"""Tracker de reputación y memoria viva de marcas en redes sociales.

Sondea la conversación pública de una marca en TikTok, X (Twitter), Reddit,
Google Reviews y foros locales, manteniendo un expediente estructurado en disco
con vigencia (TTL de 7 días) para inyectar dolores y virtudes reales en los
arquetipos sintéticos de Previa.ai.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from previa.almacen import RAIZ, escribir_json, leer_json

CARPETA_MARCAS = RAIZ / "conocimiento" / "marcas"
DIAS_DE_VIGENCIA = 2  # 48 horas: evita repetir gasto el mismo día sin arrastrar reputación obsoleta

TEMPERATURAS_VALIDAS = ("favorable", "friccion_latente", "en_crisis", "neutra")
RECONOCIMIENTOS_VALIDOS = ("alto", "medio", "emergente", "desconocido")
ORIGENES_VALIDOS = ("memoria_modelo", "redes_en_vivo", "cache_local", "muestra_demo", "sin_huella")


def slug_marca(nombre: str) -> str:
    """Convierte el nombre de una marca en un identificador limpio para archivos.

    Ej: "Brasa Aburrá" -> "brasa-aburra", "McDonald's" -> "mcdonalds"
    """
    normalizado = unicodedata.normalize("NFKD", nombre)
    sin_tildes = "".join(c for c in normalizado if not unicodedata.combining(c)).lower()
    limpio = re.sub(r"[^a-z0-9]+", "-", sin_tildes).strip("-")
    return limpio or "marca-desconocida"


@dataclass
class MencionRedSocial:
    plataforma: str  # "tiktok", "twitter", "reddit", "google_reviews", "otra"
    resumen: str
    sentimiento: str  # "positivo", "negativo", "neutral"

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, datos: dict[str, Any]) -> MencionRedSocial:
        return cls(
            plataforma=str(datos.get("plataforma", "otra")),
            resumen=str(datos.get("resumen", "")),
            sentimiento=str(datos.get("sentimiento", "neutral")),
        )


@dataclass
class ExpedienteMarca:
    marca: str
    ciudad: str
    fecha_sondeo: str  # ISO 8601
    vigente_hasta: str  # ISO 8601
    reconocimiento: str  # "alto", "medio", "emergente", "desconocido"
    temperatura: str  # "favorable", "friccion_latente", "en_crisis", "neutra"
    dolores_recurrentes: list[str] = field(default_factory=list)
    virtudes_reconocidas: list[str] = field(default_factory=list)
    menciones_clave: list[MencionRedSocial] = field(default_factory=list)
    resumen_ejecutivo: str = ""
    origen: str = "muestra_demo"  # "redes_en_vivo", "cache_local", "muestra_demo", "sin_huella"

    def esta_vigente(self, ahora: datetime | None = None) -> bool:
        """Determina si el expediente sigue dentro del período de vigencia (TTL)."""
        ahora = ahora or datetime.now()
        try:
            limite = datetime.fromisoformat(self.vigente_hasta)
            return ahora <= limite
        except (ValueError, TypeError):
            return False

    def a_dict(self) -> dict[str, Any]:
        return {
            "marca": self.marca,
            "ciudad": self.ciudad,
            "fecha_sondeo": self.fecha_sondeo,
            "vigente_hasta": self.vigente_hasta,
            "reconocimiento": self.reconocimiento,
            "temperatura": self.temperatura,
            "dolores_recurrentes": list(self.dolores_recurrentes),
            "virtudes_reconocidas": list(self.virtudes_reconocidas),
            "menciones_clave": [m.a_dict() for m in self.menciones_clave],
            "resumen_ejecutivo": self.resumen_ejecutivo,
            "origen": self.origen,
        }

    @classmethod
    def de_dict(cls, datos: dict[str, Any]) -> ExpedienteMarca:
        menciones = [
            MencionRedSocial.de_dict(m) if isinstance(m, dict) else m
            for m in datos.get("menciones_clave", [])
        ]
        return cls(
            marca=str(datos.get("marca", "")),
            ciudad=str(datos.get("ciudad", "")),
            fecha_sondeo=str(datos.get("fecha_sondeo", datetime.now().isoformat())),
            vigente_hasta=str(
                datos.get("vigente_hasta", (datetime.now() + timedelta(days=DIAS_DE_VIGENCIA)).isoformat())
            ),
            reconocimiento=str(datos.get("reconocimiento", "medio")),
            temperatura=str(datos.get("temperatura", "neutra")),
            dolores_recurrentes=[str(d) for d in datos.get("dolores_recurrentes", [])],
            virtudes_reconocidas=[str(v) for v in datos.get("virtudes_reconocidas", [])],
            menciones_clave=menciones,
            resumen_ejecutivo=str(datos.get("resumen_ejecutivo", "")),
            origen=str(datos.get("origen", "muestra_demo")),
        )


def cargar_cache(slug: str, carpeta: Path | None = None) -> ExpedienteMarca | None:
    """Recupera el expediente guardado si existe y aún está vigente."""
    carpeta = carpeta or CARPETA_MARCAS
    ruta = carpeta / f"{slug}.json"
    if not ruta.exists():
        return None
    try:
        datos = leer_json(ruta)
        exp = ExpedienteMarca.de_dict(datos)
        if exp.esta_vigente():
            exp.origen = "cache_local"
            return exp
        return None
    except Exception:
        return None


def guardar_cache(expediente: ExpedienteMarca, carpeta: Path | None = None) -> Path:
    """Persiste el expediente en disco como memoria viva de marca."""
    carpeta = carpeta or CARPETA_MARCAS
    carpeta.mkdir(parents=True, exist_ok=True)
    slug = slug_marca(expediente.marca)
    ruta = carpeta / f"{slug}.json"
    escribir_json(ruta, expediente.a_dict())
    return ruta


def crear_expediente_sin_huella(marca: str, ciudad: str) -> ExpedienteMarca:
    """Expediente para marcas nuevas o sin presencia detectable en internet (Cold Start)."""
    ahora = datetime.now()
    vigente = ahora + timedelta(days=DIAS_DE_VIGENCIA)
    return ExpedienteMarca(
        marca=marca,
        ciudad=ciudad,
        fecha_sondeo=ahora.isoformat(timespec="seconds"),
        vigente_hasta=vigente.isoformat(timespec="seconds"),
        reconocimiento="desconocido",
        temperatura="neutra",
        dolores_recurrentes=[
            "Desconfianza inicial por falta de trayectoria visible",
            "Exigencia de mayor prueba social antes de pagar o brindar datos",
        ],
        virtudes_reconocidas=["Oportunidad de causar una primera impresión limpia sin sesgos negativos"],
        menciones_clave=[],
        resumen_ejecutivo=(
            f"{marca} no registra volumen relevante de quejas ni menciones públicas en redes en {ciudad}. "
            "El panel evaluará la pieza desde el escepticismo natural hacia un anunciante desconocido."
        ),
        origen="sin_huella",
    )


def formatear_afinidad(afinidad: str | None) -> str:
    """Directiva de reparto según qué tanto conoce la audiencia a la marca."""
    valor = (afinidad or "").strip().lower()
    if valor == "afines":
        return (
            "Audiencia objetivo: CLIENTES Y PÚBLICO AFÍN (orgánico o remarketing). "
            "La gran mayoría del grupo (4 a 6 personas) ya conoce, sigue o usa esta marca "
            "(reparte entre 'cliente_contento', 'excliente' y solo 'cliente_con_queja_abierta' si hay fricción real). "
            "No pongas personas en 'nunca_la_ha_oido'."
        )
    if valor == "frio":
        return (
            "Audiencia objetivo: PÚBLICO FRÍO (tráfico nuevo / adquisición). "
            "La mayoría del grupo (4 a 5 personas) no ha comprado ni sigue a la marca todavía "
            "(reparte principalmente entre 'nunca_la_ha_oido' y 'nueva')."
        )
    return ""


def formatear_relacion_marca(expediente: ExpedienteMarca | None) -> str:
    """Genera la directiva contextual para alimentar el prompt de `generar_grupo`."""
    if not expediente or expediente.reconocimiento == "desconocido":
        return (
            "La marca es nueva o poco conocida en este mercado. "
            "Reparte las personas como 'nunca_la_ha_oido' o 'nueva', con la cautela natural "
            "hacia un remitente que no conocen."
        )

    lineas = [
        f"Contexto real de reputación pública ({expediente.temperatura}, reconocimiento {expediente.reconocimiento}):"
    ]
    if expediente.dolores_recurrentes:
        lineas.append("Quejas y dolores frecuentes observados en redes sociales:")
        for dolor in expediente.dolores_recurrentes[:3]:
            lineas.append(f"  * {dolor}")
    if expediente.virtudes_reconocidas:
        lineas.append("Puntos favorables y virtudes reconocidas:")
        for virtud in expediente.virtudes_reconocidas[:2]:
            lineas.append(f"  * {virtud}")

    lineas.append(
        "Instrucción de reparto: Si asignas a alguien como 'cliente_con_queja_abierta' o 'desconfia', "
        "fundamenta su detalle en uno de los dolores reales de arriba. Si asignas a alguien como "
        "'cliente_contento', fundamenta su experiencia en las virtudes reales citadas."
    )
    return "\n".join(lineas)


def obtener_reputacion_marca(
    marca: str,
    ciudad: str = "Medellín",
    *,
    forzar_refresco: bool = False,
    modo: str = "mock",
    modelo: Any = None,
    carpeta: Path | None = None,
) -> ExpedienteMarca:
    """Punto de entrada principal para consultar o sondear la reputación de una marca.

    Revisa primero el caché local con TTL de 7 días. Si no existe o se fuerza,
    dispara el sondeo o devuelve la muestra de demostración según el modo.
    """
    nombre = marca.strip()
    if not nombre or nombre.lower() in ("null", "none", "ninguna", "sin marca", "no especificada"):
        return crear_expediente_sin_huella(nombre or "Marca no especificada", ciudad)

    slug = slug_marca(nombre)
    carpeta = carpeta or CARPETA_MARCAS

    # 1. Consultar caché si no se fuerza el refresco
    if not forzar_refresco:
        en_cache = cargar_cache(slug, carpeta)
        if en_cache is not None:
            return en_cache

    # 2. Si estamos en modo mock o sin modelo real:
    # Revisar si existe un archivo fixture de muestra (ej. brasa-aburra.json)
    ruta_fixture = carpeta / f"{slug}.json"
    if ruta_fixture.exists():
        try:
            datos = leer_json(ruta_fixture)
            exp = ExpedienteMarca.de_dict(datos)
            exp.origen = "muestra_demo"
            return exp
        except Exception:
            pass

    # Si la marca no tiene fixture predefinido en modo mock, tratar como marca emergente o sin huella
    # (sin guardar en caché para no contaminar futuras corridas reales con un falso sin_huella).
    if modo == "mock" or modelo is None:
        return crear_expediente_sin_huella(nombre, ciudad)

    # 3. Modo real: Sondeo en vivo con búsqueda web (:online en OpenRouter)
    prompt = (
        "Eres un analista de reputación y social listening en Colombia. "
        "Busca información pública y reciente en internet (noticias, reseñas de Google, X/Twitter, Reddit, TikTok, quejas de consumidores) sobre esta marca:\n\n"
        f"MARCA: {nombre}\n"
        f"CIUDAD / MERCADO: {ciudad}\n\n"
        "REGLA ESTRICTA: NO inventes quejas, elogios ni menciones. Si la marca es muy pequeña o no encuentras evidencia pública verificable, responde con "
        '"reconocimiento": "desconocido", "temperatura": "neutra", listas vacías y dilo en resumen_ejecutivo.\n\n'
        "Responde SOLO con un JSON válido con esta estructura:\n"
        "{\n"
        '  "reconocimiento": "alto" | "medio" | "emergente" | "desconocido",\n'
        '  "temperatura": "favorable" | "friccion_latente" | "en_crisis" | "neutra",\n'
        '  "dolores_recurrentes": ["dolor 1", "dolor 2", "dolor 3"],\n'
        '  "virtudes_reconocidas": ["virtud 1", "virtud 2"],\n'
        '  "menciones_clave": [\n'
        '    {"plataforma": "tiktok"|"twitter"|"reddit"|"google_reviews"|"otra", "resumen": "...", "sentimiento": "positivo"|"negativo"|"neutral"}\n'
        "  ],\n"
        '  "resumen_ejecutivo": "..."\n'
        "}"
    )

    try:
        usa_web = "openrouter.ai" in str(getattr(modelo, "base_url", "") or "")
        try:
            datos = modelo.json(prompt, rol="principal", web=True)
        except TypeError:
            # Modelos de prueba o wrappers antiguos que no aceptan el parámetro `web`.
            datos = modelo.json(prompt, rol="principal")
        ahora = datetime.now()
        vigente = ahora + timedelta(days=DIAS_DE_VIGENCIA)
        reconocimiento = str(datos.get("reconocimiento", "medio"))
        origen_real = "sin_huella" if reconocimiento == "desconocido" else ("redes_en_vivo" if usa_web else "memoria_modelo")
        exp = ExpedienteMarca(
            marca=nombre,
            ciudad=ciudad,
            fecha_sondeo=ahora.isoformat(timespec="seconds"),
            vigente_hasta=vigente.isoformat(timespec="seconds"),
            reconocimiento=reconocimiento,
            temperatura=str(datos.get("temperatura", "neutra")),
            dolores_recurrentes=[str(d) for d in datos.get("dolores_recurrentes", [])],
            virtudes_reconocidas=[str(v) for v in datos.get("virtudes_reconocidas", [])],
            menciones_clave=[
                MencionRedSocial.de_dict(m) if isinstance(m, dict) else m
                for m in datos.get("menciones_clave", [])
            ],
            resumen_ejecutivo=str(datos.get("resumen_ejecutivo", "")),
            origen=origen_real,
        )
        guardar_cache(exp, carpeta)
        return exp
    except Exception:
        # Fallback de seguridad resiliente
        exp_fallback = crear_expediente_sin_huella(nombre, ciudad)
        return exp_fallback
