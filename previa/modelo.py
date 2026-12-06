"""Cliente al modelo de IA: conexión, reintentos, validación de JSON y costo.

Cualquier proveedor compatible con la API de OpenAI sirve (pensado para
OpenRouter, ver SPEC.md). Hay dos roles configurables, `principal` y
`personas`, porque cada uno puede terminar usando un modelo distinto.
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

MAX_TOKENS_POR_DEFECTO = 8192
INTENTOS_DE_RED = 3
ESPERA_ENTRE_INTENTOS = 2.0  # segundos; se duplica en cada intento (backoff)


class ErrorRespuestaModelo(Exception):
    """El modelo no respondió (fallo de red persistente) o no devolvió JSON válido."""


class ErrorConfiguracionModelo(ErrorRespuestaModelo):
    """El proveedor rechazó la llamada por el .env: llave inválida, sin saldo, sin permiso o un modelo que no existe.

    Es un `ErrorRespuestaModelo` para que quien ya lo atrapa siga igual; el puente lo distingue
    porque no es una falla del modelo ni costó nada, y lo arregla quien edita el .env.
    """


# Lo que el proveedor contesta cuando el problema está en el .env: reintentar daría lo mismo.
ESTADOS_DE_CONFIGURACION = (401, 402, 403, 404)


@dataclass
class Costo:
    """Acumula llamadas, tokens y costo en USD de una sesión con el modelo."""

    llamadas: int = 0
    tokens_entrada: int = 0
    tokens_salida: int = 0
    usd: float = 0.0
    # Las personas se simulan en paralelo y todas suman a este mismo contador.
    _cerrojo: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False, compare=False)

    def sumar(self, *, tokens_entrada: int, tokens_salida: int, usd: float | None) -> None:
        with self._cerrojo:
            self.llamadas += 1
            self.tokens_entrada += tokens_entrada
            self.tokens_salida += tokens_salida
            if usd is not None:
                self.usd += usd

    def __str__(self) -> str:
        tokens = self.tokens_entrada + self.tokens_salida
        return f"{self.llamadas} llamadas · {tokens} tokens · US${self.usd:.4f}"


def _parsear_json(texto: str | None) -> dict | None:
    """Intenta leer `texto` como un diccionario JSON; `None` si no se puede."""
    if not texto:
        return None
    texto = texto.strip()
    if texto.startswith("```"):
        # Algunos modelos envuelven el JSON en ```json ... ``` pese a que se les pide que no.
        texto = texto.strip("`").removeprefix("json").strip()
    try:
        # strict=False: al separar párrafos, los modelos suelen escribir saltos de línea reales dentro
        # del texto y no "\n" escapado; con el lector estricto eso costaba una llamada de reintento.
        datos = json.loads(texto, strict=False)
    except json.JSONDecodeError:
        return None
    return datos if isinstance(datos, dict) else None


def _json_con_reintento(pedir_texto: Callable[[], str], *, modelo_id: str) -> dict:
    """Pide el texto, lo valida como JSON y, si viene mal, reintenta una sola vez.

    Comparten esta función `Modelo` y `ModeloFalso` para que las pruebas con el
    modelo falso verifiquen el mismo contrato de reintento que usa el real.
    """
    datos = _parsear_json(pedir_texto())
    if datos is not None:
        return datos
    datos = _parsear_json(pedir_texto())
    if datos is None:
        raise ErrorRespuestaModelo(
            f"El modelo {modelo_id} no devolvió JSON válido tras un reintento."
        )
    return datos


class Modelo:
    """Cliente para un proveedor compatible con la API de OpenAI.

    Se pasa como argumento a cada función que lo necesita, nunca como global,
    para poder cambiarlo por `ModeloFalso` en las pruebas (ver SPEC.md).
    """

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        modelo_principal: str,
        modelo_personas: str,
        max_tokens: int = MAX_TOKENS_POR_DEFECTO,
    ) -> None:
        self.cliente = OpenAI(api_key=api_key, base_url=base_url)
        self.base_url = base_url
        self.modelo_principal = modelo_principal
        self.modelo_personas = modelo_personas
        self.max_tokens = max_tokens
        self.costo = Costo()

    @classmethod
    def desde_env(cls) -> "Modelo":
        """Arma el cliente leyendo variables de entorno (cárguelas antes con `dotenv`)."""
        return cls(
            api_key=os.environ["API_KEY"],
            base_url=os.environ["PROVEEDOR_URL"],
            modelo_principal=os.environ["MODEL_PRINCIPAL"],
            modelo_personas=os.environ["MODEL_PERSONAS"],
        )

    def json(
        self,
        prompt: str,
        *,
        rol: str = "personas",
        max_tokens: int | None = None,
        web: bool = False,
        **variables: Any,
    ) -> dict:
        """Llama al modelo y devuelve su respuesta como diccionario.

        Rellena `prompt` con `variables` (`str.format`). Nunca devuelve algo
        vacío en silencio: si el JSON viene mal formado dos veces, lanza
        `ErrorRespuestaModelo`. `max_tokens` cambia el tope solo para esta llamada.
        Si `web=True` y el proveedor es OpenRouter, activa `:online` para búsqueda web real.
        """
        modelo_id = self.modelo_principal if rol == "principal" else self.modelo_personas
        if web and "openrouter.ai" in (self.base_url or "") and not modelo_id.endswith(":online"):
            modelo_id = f"{modelo_id}:online"
        mensaje_base = prompt.format(**variables)
        intento = {"n": 0}

        def pedir_texto() -> str:
            mensaje = mensaje_base
            if intento["n"] > 0:
                mensaje += (
                    "\n\nTu respuesta anterior no era JSON válido."
                    " Responde solo el JSON, sin texto alrededor."
                )
            intento["n"] += 1
            texto, respuesta = self._llamar_con_reintentos(modelo_id, mensaje, max_tokens or self.max_tokens)
            self._acumular_costo(respuesta)
            return texto

        return _json_con_reintento(pedir_texto, modelo_id=modelo_id)

    def _llamar_con_reintentos(self, modelo_id: str, mensaje: str, max_tokens: int) -> tuple[str, Any]:
        """Reintenta ante fallas de red, límite de tasa o caídas del proveedor, con espera creciente."""
        ultimo_error: Exception | None = None
        for intento in range(INTENTOS_DE_RED):
            try:
                respuesta = self.cliente.chat.completions.create(
                    model=modelo_id,
                    messages=[{"role": "user", "content": mensaje}],
                    max_tokens=max_tokens,
                    # Le pide a OpenRouter el costo real de la llamada en `usage.cost`
                    # (criterio de la Tarea 2); otros proveedores lo ignoran sin fallar.
                    extra_body={"usage": {"include": True}},
                )
                if respuesta.choices[0].finish_reason == "length":
                    # Reintentar daría lo mismo y se pagaría dos veces; esta llamada se pagó igual.
                    self._acumular_costo(respuesta)
                    raise ErrorRespuestaModelo(
                        f"La respuesta de {modelo_id} se cortó al llegar al tope de {max_tokens} tokens."
                    )
                return respuesta.choices[0].message.content or "", respuesta
            except (APIConnectionError, RateLimitError, APIStatusError) as error:
                estado = getattr(error, "status_code", None)
                if isinstance(error, APIStatusError) and estado in ESTADOS_DE_CONFIGURACION:
                    raise ErrorConfiguracionModelo(
                        f"El proveedor rechazó la llamada a {modelo_id} ({estado}): revisa API_KEY, el saldo y"
                        f" el nombre del modelo en el .env. Detalle: {error}"
                    ) from None
                # Los demás 4xx (petición mal armada) tampoco cambian al repetirla; solo vale
                # reintentar la red, el límite de tasa y las caídas del proveedor (5xx).
                if isinstance(error, APIStatusError) and not isinstance(error, RateLimitError) and estado < 500:
                    raise ErrorRespuestaModelo(f"El modelo {modelo_id} rechazó la llamada ({estado}): {error}") from None
                ultimo_error = error
                if intento < INTENTOS_DE_RED - 1:
                    time.sleep(ESPERA_ENTRE_INTENTOS * (2**intento))
        raise ErrorRespuestaModelo(
            f"El modelo {modelo_id} falló tras {INTENTOS_DE_RED} intentos: {ultimo_error}"
        )

    def _acumular_costo(self, respuesta: Any) -> None:
        uso = getattr(respuesta, "usage", None)
        if uso is None:
            return
        # OpenRouter agrega el costo real en `usage.cost` si se pide con
        # `extra_body={"usage": {"include": True}}`; si no está, queda sin costo
        # y se calcularía con tabla de precios (pendiente de confirmar, ver Tarea 2).
        costo_extra = getattr(uso, "cost", None)
        self.costo.sumar(
            tokens_entrada=getattr(uso, "prompt_tokens", 0) or 0,
            tokens_salida=getattr(uso, "completion_tokens", 0) or 0,
            usd=float(costo_extra) if costo_extra is not None else None,
        )


class ModeloFalso:
    """Modelo de mentira para las pruebas: sin red y sin costo real.

    Se le da una lista de respuestas (dict ya armado, o texto crudo para
    simular JSON mal formado) y las devuelve en orden, una por intento
    dentro de `json()`. Así las pruebas cubren el reintento sin llamar a nadie.
    """

    def __init__(self, respuestas: list[Any]) -> None:
        self._respuestas = list(respuestas)
        self.llamadas: list[dict] = []
        self.costo = Costo()
        self.modelo_principal = "falso-principal"
        self.modelo_personas = "falso-personas"
        self.max_tokens = MAX_TOKENS_POR_DEFECTO

    def json(
        self,
        prompt: str,
        *,
        rol: str = "personas",
        max_tokens: int | None = None,
        web: bool = False,
        **variables: Any,
    ) -> dict:
        self.llamadas.append({"prompt": prompt, "rol": rol, "variables": variables, "max_tokens": max_tokens, "web": web})
        modelo_id = self.modelo_principal if rol == "principal" else self.modelo_personas

        def pedir_texto() -> str:
            if not self._respuestas:
                raise ErrorRespuestaModelo("ModeloFalso se quedó sin respuestas configuradas.")
            respuesta = self._respuestas.pop(0)
            self.costo.sumar(tokens_entrada=0, tokens_salida=0, usd=0.0)
            return respuesta if isinstance(respuesta, str) else json.dumps(respuesta)

        return _json_con_reintento(pedir_texto, modelo_id=modelo_id)
