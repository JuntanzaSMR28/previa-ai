"""Mide una corrida real completa tal como la hace la web: estratega, grupo, pre-lectura, personas y síntesis.

Sirve para diseñar las pantallas con datos y no con supuestos: cuánto tarda cada fase y cada
persona, cuánto cuesta cada llamada (el costo que reporta el proveedor) y qué devolvió el modelo,
tal cual, antes de leerlo como JSON.

    python medir_corrida.py --caso frisby

Hace lo mismo que la interfaz. Primero le pide la propuesta al estratega, con la marca del caso
como pista (la que la agencia escribiría en Brand), y después lanza la simulación con el público
propuesto, que arma un grupo nuevo; la marca es la pista o, sin ella, la que leyó el estratega. Va
por el mismo puente que las rutas de la web (`previa.puente.atender`), pero en este proceso, para
poder medir cada llamada; lo que la web suma al arrancar Python en cada petición se mide aparte.

Llama al modelo real: cuesta lo que una corrida de la web (unos US$0,32) y tarda unos minutos, así
que conviene correrlo en segundo plano. Cada llamada se anota en disco apenas termina: si la
corrida se corta, lo ya pagado queda medido. El grupo y la corrida se guardan donde los guarda la
web (grupos/ y simulaciones/) y la medición, con cada respuesta cruda, en mediciones/. Las tres
carpetas están fuera de git.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import httpx

from previa.almacen import RAIZ, leer_texto
from previa.puente import ErrorPuente, _modelo_desde_env, atender
from previa.simulacion import foto_del_costo

CARPETA_DE_MEDICIONES = RAIZ / "mediciones"
CASOS = RAIZ / "casos" / "reales.json"
COSTO_ANUNCIADO = "unos US$0,32 (el estratega, unos US$0,02, y la simulación con grupo nuevo, unos US$0,30)"
# Copiados de web/src/lib/previa/motor.ts: la web corta cada petición a los 3 y a los 5 minutos.
LIMITES_DE_LA_WEB = {"estratega": 180, "simulacion": 300}

# Cada llamada se reconoce por su prompt; así no hay que tocar el motor para saber de qué fase es.
PROMPTS_POR_FASE = {
    "estratega": "estratega.md",
    "grupo": "personas.md",
    "prelectura": "prelectura.md",
    "persona": "simulacion.md",
    "sintesis": "sintesis.md",
}


class Registro:
    """Lo que pasó en la corrida, con los tiempos en segundos desde que empezó la medición.

    Con `diario`, cada llamada, aviso y respuesta se agrega a ese archivo (una línea JSON) apenas
    pasa: es lo que queda si la corrida se corta, aunque sea con kill -9.
    """

    def __init__(self, reloj: Callable[[], float] = time.monotonic, diario: Path | None = None) -> None:
        self._reloj = reloj
        self._inicio = reloj()
        self._cerrojo = threading.Lock()
        self._diario = diario.open("a", encoding="utf-8") if diario else None
        self.llamadas: list[dict[str, Any]] = []
        self.avisos: list[dict[str, Any]] = []

    def ahora(self) -> float:
        return round(self._reloj() - self._inicio, 3)

    def _al_diario(self, tipo: str, datos: dict[str, Any]) -> None:
        if self._diario:
            self._diario.write(json.dumps({"tipo": tipo, **datos}, ensure_ascii=False, default=str) + "\n")
            self._diario.flush()

    def anotar_llamada(self, llamada: dict[str, Any]) -> None:
        with self._cerrojo:
            self.llamadas.append(llamada)
            self._al_diario("llamada", llamada)

    def anotar_aviso(self, texto: str) -> None:
        with self._cerrojo:
            aviso = {"t": self.ahora(), "texto": texto}
            self.avisos.append(aviso)
            self._al_diario("aviso", aviso)

    def anotar_respuesta(self, de: str, respuesta: dict[str, Any]) -> None:
        with self._cerrojo:
            self._al_diario("respuesta", {"t": self.ahora(), "de": de, "respuesta": respuesta})

    def cerrar(self) -> None:
        if self._diario:
            self._diario.close()
            self._diario = None


def _del_uso(respuesta: Any) -> dict[str, Any]:
    """Lo que trae una respuesta del proveedor: texto, por qué terminó, tokens y costo."""
    uso = getattr(respuesta, "usage", None)
    costo = getattr(uso, "cost", None)
    eleccion = respuesta.choices[0] if getattr(respuesta, "choices", None) else None
    return {
        "texto_crudo": getattr(getattr(eleccion, "message", None), "content", None),
        "finish_reason": getattr(eleccion, "finish_reason", None),
        "tokens_entrada": getattr(uso, "prompt_tokens", None),
        "tokens_salida": getattr(uso, "completion_tokens", None),
        "usd": float(costo) if costo is not None else None,
    }


def instrumentar(modelo: Any, registro: Registro) -> None:
    """Hace que `modelo` anote cada llamada al proveedor: fase, tiempos, tokens, costo y texto crudo.

    Envuelve métodos de esta instancia y nada más: `json` sabe de qué fase es la llamada (por el
    prompt); `_llamar_con_reintentos` es la llamada al proveedor, que se repite si el JSON vino
    roto; y `_acumular_costo` ve la respuesta aunque se corte por el tope de tokens, que se paga
    igual. Las personas corren en hilos, así que el estado va en una variable propia de cada hilo.

    Si el cliente es el del SDK, además anota cada pedido HTTP con su estado: los reintentos por
    red, límite de tasa o caída del proveedor (los del SDK y los del motor), que si no se verían
    como una sola llamada lenta.
    """
    fases = {leer_texto(RAIZ / "prompts" / archivo): fase for fase, archivo in PROMPTS_POR_FASE.items()}
    local = threading.local()
    json_original = modelo.json
    llamar_original = modelo._llamar_con_reintentos
    acumular_original = modelo._acumular_costo

    def json_medido(prompt: str, **kwargs: Any) -> dict:
        local.fase = fases.get(prompt, "otra")
        local.persona = kwargs.get("nombre") if local.fase == "persona" else None
        # Las correcciones son una llamada nueva del motor con lo que objetó a la anterior.
        local.correcciones = kwargs.get("correcciones") or None
        local.intento = 0
        try:
            return json_original(prompt, **kwargs)
        finally:
            local.fase = local.persona = local.correcciones = None

    def acumular_medido(respuesta: Any) -> None:
        local.cobrada = respuesta
        acumular_original(respuesta)

    def llamar_medido(modelo_id: str, mensaje: str, max_tokens: int) -> tuple[str, Any]:
        local.intento = getattr(local, "intento", 0) + 1
        local.cobrada = None
        local.http = []
        llamada: dict[str, Any] = {
            "fase": getattr(local, "fase", None) or "otra",
            "persona": getattr(local, "persona", None),
            "intento": local.intento,
            "correcciones_pedidas": getattr(local, "correcciones", None),
            "modelo": modelo_id,
            "inicio": registro.ahora(),
        }
        try:
            texto, respuesta = llamar_original(modelo_id, mensaje, max_tokens)
        except Exception as error:
            # Cortada por el tope de tokens: el motor ya la cobró y aquí queda lo que se pagó.
            if local.cobrada is not None:
                llamada.update(_del_uso(local.cobrada))
            llamada.update(fin=registro.ahora(), http=local.http, error=f"{type(error).__name__}: {error}")
            registro.anotar_llamada(llamada)
            raise
        llamada.update(_del_uso(respuesta), texto_crudo=texto, fin=registro.ahora(), http=local.http)
        registro.anotar_llamada(llamada)
        return texto, respuesta

    def al_pedir(pedido: httpx.Request) -> None:
        if hasattr(local, "http"):
            local.http.append(
                {"inicio": registro.ahora(), "reintento_del_sdk": int(pedido.headers.get("x-stainless-retry-count", 0))}
            )

    def al_responder(respuesta: httpx.Response) -> None:
        pendientes = [p for p in getattr(local, "http", []) if "estado" not in p]
        if pendientes:
            pendientes[-1].update(estado=respuesta.status_code, fin=registro.ahora())

    modelo.json = json_medido
    modelo._llamar_con_reintentos = llamar_medido
    modelo._acumular_costo = acumular_medido
    http = getattr(modelo.cliente, "_client", None)  # el cliente httpx del SDK de OpenAI
    if isinstance(http, httpx.Client):
        http.event_hooks["request"].append(al_pedir)
        http.event_hooks["response"].append(al_responder)


def _segundos(llamada: dict[str, Any]) -> float:
    return round(llamada["fin"] - llamada["inicio"], 3)


def _reintentos_de_red(llamada: dict[str, Any]) -> int:
    return max(0, len(llamada.get("http") or []) - 1)


def _resumen_de_fase(llamadas: list[dict[str, Any]]) -> dict[str, Any] | None:
    """De la primera llamada a la última: con las personas en paralelo, es lo que se espera de verdad."""
    if not llamadas:
        return None
    usd = [ll["usd"] for ll in llamadas if ll.get("usd") is not None]
    return {
        "inicio": min(ll["inicio"] for ll in llamadas),
        "fin": max(ll["fin"] for ll in llamadas),
        "segundos": round(max(ll["fin"] for ll in llamadas) - min(ll["inicio"] for ll in llamadas), 3),
        "llamadas": len(llamadas),
        "fallidas": sum(1 for ll in llamadas if ll.get("error")),
        "usd": round(sum(usd), 6) if usd else None,
        # Pagadas o no, de estas no se sabe el costo: la suma de la fase queda corta.
        "llamadas_sin_costo": len(llamadas) - len(usd),
        "reintentos_de_red": sum(_reintentos_de_red(ll) for ll in llamadas),
    }


def resumir(registro: Registro, simulacion: dict[str, Any] | None = None, estratega_ok: bool = False) -> dict[str, Any]:
    """Las fases en orden, cada persona con su llegada y sus intentos, y lo que devolvió el estratega."""
    por_fase: dict[str, list[dict[str, Any]]] = {}
    for llamada in registro.llamadas:
        por_fase.setdefault(llamada["fase"], []).append(llamada)
    fases = {fase: _resumen_de_fase(por_fase.get(fase, [])) for fase in [*PROMPTS_POR_FASE, "otra"]}
    fallas = (simulacion or {}).get("simulacion", {}).get("fallas", {}) if (simulacion or {}).get("ok") else {}
    inicio_de_personas = fases["persona"]["inicio"] if fases["persona"] else 0.0
    personas: dict[str, dict[str, Any]] = {}
    for llamada in sorted(por_fase.get("persona", []), key=lambda ll: ll["inicio"]):
        persona = personas.setdefault(
            llamada["persona"],
            {"inicio": llamada["inicio"], "fin": llamada["fin"], "intentos": 0, "usd": 0.0, "reintentos_de_red": 0},
        )
        persona["fin"] = max(persona["fin"], llamada["fin"])
        persona["intentos"] += 1
        persona["reintentos_de_red"] += _reintentos_de_red(llamada)
        # Si de una llamada no se sabe el costo, el de la persona tampoco: None y no una suma corta.
        persona["usd"] = None if persona["usd"] is None or llamada.get("usd") is None else round(
            persona["usd"] + llamada["usd"], 6
        )
        persona["segundos"] = round(persona["fin"] - persona["inicio"], 3)
        # Cuándo le llega a la pantalla, contado desde que arranca la fase de personas.
        persona["llegada"] = round(persona["fin"] - inicio_de_personas, 3)
    for nombre, persona in personas.items():
        persona["fallo"] = fallas.get(nombre)
    crudo = sorted(por_fase.get("estratega", []), key=lambda ll: ll["inicio"])
    return {
        "fases": {fase: datos for fase, datos in fases.items() if datos},
        "personas": personas,
        # En orden. `json_roto_antes`: repetía la anterior porque su texto no se leyó como JSON.
        # `correcciones_pedidas`: lo que el motor le objetó a la propuesta anterior. La última es
        # la aceptada si el estratega salió bien.
        "estratega_crudo": [
            {
                "llamada": numero,
                "json_roto_antes": ll["intento"] > 1,
                "correcciones_pedidas": ll.get("correcciones_pedidas"),
                "aceptada": estratega_ok and numero == len(crudo),
                "segundos": _segundos(ll),
                "usd": ll.get("usd"),
                "finish_reason": ll.get("finish_reason"),
                "texto": ll.get("texto_crudo"),
                "error": ll.get("error"),
            }
            for numero, ll in enumerate(crudo, 1)
        ],
    }


def peticion_al_estratega(caso: dict[str, Any]) -> dict[str, Any]:
    """Lo que manda el Stage 1 al estratega: la pieza, el canal, la descripción visual y la marca.

    La relación con la marca del caso no va: en la web no hay dónde escribirla, y el estratega no
    la inventa (si pesa, la deja en sus dudas).
    """
    peticion = {"accion": "proponer_panel", "pieza": caso["pieza"], "canal": caso["canal"]}
    for campo in ("visual", "marca"):
        if caso.get(campo):
            peticion[campo] = caso[campo]
    return peticion


def peticion_de_simulacion(estratega: dict[str, Any], propuesta: dict[str, Any]) -> dict[str, Any]:
    """Como `peticionDeSimulacion` de la web: el público propuesto y la marca escrita o, si no, la leída."""
    peticion = {
        "pieza": estratega["pieza"],
        "canal": estratega["canal"],
        "publico": propuesta["publico"],
    }
    if estratega.get("visual"):
        peticion["visual"] = estratega["visual"]
    marca = estratega.get("marca") or propuesta.get("marca")
    if marca:
        peticion["marca"] = marca
    return peticion


def _atender_sin_reventar(peticion: dict[str, Any], modelo: Any, **opciones: Any) -> dict[str, Any]:
    """Como el `main` del puente: una falla inesperada vuelve como "interno" y la medición se guarda igual.

    Para entonces ya puede haber gasto, y sin la medición no se sabría cuánto ni en qué llamada se cayó.
    """
    try:
        return atender(peticion, modelo, **opciones)
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "error": f"Falla inesperada del motor: {type(error).__name__}: {error}", "codigo": "interno"}


def _armar(
    caso: dict[str, Any],
    modelo: Any,
    registro: Registro,
    tramos: dict[str, dict[str, Any]],
    estratega: dict[str, Any] | None,
    simulacion: dict[str, Any] | None,
) -> dict[str, Any]:
    for tramo in tramos.values():
        if "fin" in tramo:
            tramo["segundos"] = round(tramo["fin"] - tramo["inicio"], 3)
    salio = {de: bool(respuesta and respuesta["ok"]) for de, respuesta in (("estratega", estratega), ("simulacion", simulacion))}
    return {
        "caso": caso["id"],
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelos": {"principal": modelo.modelo_principal, "personas": modelo.modelo_personas},
        "tramos": tramos,
        **resumir(registro, simulacion, estratega_ok=salio["estratega"]),
        "costo_del_motor": {
            "estratega": (estratega or {}).get("costo"),
            "grupo": simulacion.get("costo_grupo") if salio["simulacion"] else None,
            "simulacion": simulacion["simulacion"]["costo"] if salio["simulacion"] else None,
            "total": foto_del_costo(modelo),
        },
        "avisos": registro.avisos,
        "llamadas": registro.llamadas,
        "respuestas": {"estratega": estratega, "simulacion": simulacion},
    }


def medir(
    caso: dict[str, Any],
    modelo: Any,
    *,
    registro: Registro | None = None,
    avisar: Callable[[str], None] = lambda texto: None,
    al_cortarse: Callable[[dict[str, Any]], None] = lambda parcial: None,
    **carpetas: Any,
) -> dict[str, Any]:
    """Corre el estratega y la simulación con `modelo` y devuelve la medición completa.

    Si algo la corta (Ctrl+C, SIGTERM), le pasa a `al_cortarse` lo medido hasta ahí, marcado como
    interrumpido, y deja seguir el corte. Cuando el corte llega, las personas que ya estaban en
    camino terminan (y se pagan) antes de que suba: quedan medidas.
    """
    registro = registro or Registro()
    instrumentar(modelo, registro)
    tramos: dict[str, dict[str, Any]] = {}
    estratega = simulacion = None

    def aviso(texto: str) -> None:
        registro.anotar_aviso(texto)
        avisar(f"[{registro.ahora():7.1f} s] {texto}")

    try:
        pedido_al_estratega = peticion_al_estratega(caso)
        tramos["estratega"] = {"inicio": registro.ahora()}
        estratega = _atender_sin_reventar(pedido_al_estratega, modelo, avisar=aviso)
        tramos["estratega"]["fin"] = registro.ahora()
        registro.anotar_respuesta("estratega", estratega)
        if estratega["ok"]:
            aviso(f"El estratega respondió en {tramos['estratega']['fin'] - tramos['estratega']['inicio']:.1f} s.")
            pedido_de_simulacion = peticion_de_simulacion(pedido_al_estratega, estratega["propuesta"])
            tramos["simulacion"] = {"inicio": registro.ahora()}
            simulacion = _atender_sin_reventar(pedido_de_simulacion, modelo, avisar=aviso, **carpetas)
            tramos["simulacion"]["fin"] = registro.ahora()
            registro.anotar_respuesta("simulacion", simulacion)
    except BaseException as corte:
        parcial = _armar(caso, modelo, registro, tramos, estratega, simulacion)
        parcial["interrumpida"] = type(corte).__name__
        al_cortarse(parcial)
        raise
    return _armar(caso, modelo, registro, tramos, estratega, simulacion)


def problemas_de_la_corrida(medicion: dict[str, Any]) -> list[str]:
    """Lo que hace que la corrida no sea completa: sin esto, una caída a mitad se leería como una corrida buena."""
    problemas = []
    if medicion.get("interrumpida"):
        problemas.append(f"se cortó a mitad ({medicion['interrumpida']})")
    estratega, simulacion = medicion["respuestas"]["estratega"], medicion["respuestas"]["simulacion"]
    for de, respuesta in (("estratega", estratega), ("simulacion", simulacion)):
        if respuesta and not respuesta["ok"]:
            problemas.append(f"falló {de} ({respuesta['codigo']}): {respuesta['error']}")
    if estratega and estratega["ok"] and simulacion is None:
        problemas.append("la simulación no llegó a correr")
    if simulacion and simulacion["ok"]:
        sim = simulacion["simulacion"]
        if not sim["reacciones"]:
            problemas.append("no se pudo simular a nadie")
        for nombre, motivo in sim["fallas"].items():
            problemas.append(f"{nombre} quedó sin reacción: {motivo}")
        if simulacion["sin_sintesis"]:
            problemas.append(f"sin síntesis: {simulacion['sin_sintesis']}")
    sin_costo = sum(1 for ll in medicion["llamadas"] if ll.get("usd") is None)
    if sin_costo:
        problemas.append(f"{sin_costo} llamada(s) sin costo informado: el costo total queda corto")
    return problemas


def texto_del_resumen(medicion: dict[str, Any]) -> str:
    """Lo que se imprime al terminar; el detalle completo queda en el JSON."""
    lineas = [f"Caso: {medicion['caso']} · modelos: {medicion['modelos']}"]
    simulacion = medicion["respuestas"]["simulacion"]
    if simulacion and simulacion["ok"]:
        lineas.append(f"Grupo: {simulacion['grupo']['nombre']} · simulación: {simulacion['simulacion']['id']}")
    arranque = max((s for s in medicion.get("arranque") or [] if s is not None), default=0.0)
    for nombre, tramo in medicion["tramos"].items():
        if "segundos" not in tramo:
            lineas.append(f"{nombre}: no terminó")
            continue
        lineas.append(f"{nombre}: {tramo['segundos']} s")
        if tramo["segundos"] + arranque > LIMITES_DE_LA_WEB[nombre]:
            lineas.append(f"  OJO: en la web este tramo se habría cortado (límite de {LIMITES_DE_LA_WEB[nombre]} s)")
    for fase, datos in medicion["fases"].items():
        detalles = [f"{datos['llamadas']} llamada(s)"]
        if datos["fallidas"]:
            detalles.append(f"{datos['fallidas']} fallida(s)")
        if datos["reintentos_de_red"]:
            detalles.append(f"{datos['reintentos_de_red']} reintento(s) de red")
        costo = f"US${datos['usd']}"
        if datos["llamadas_sin_costo"]:
            costo += f" + {datos['llamadas_sin_costo']} sin costo informado"
        lineas.append(f"  {fase}: {datos['segundos']} s, {', '.join(detalles)}, {costo}")
    for nombre, persona in sorted(medicion["personas"].items(), key=lambda par: par[1]["llegada"]):
        linea = (
            f"    {nombre}: llegó a los {persona['llegada']} s de empezar las personas"
            f" (su llamada: {persona['segundos']} s), {persona['intentos']} intento(s), US${persona['usd']}"
        )
        if persona["reintentos_de_red"]:
            linea += f", {persona['reintentos_de_red']} reintento(s) de red"
        if persona["fallo"]:
            linea += f" · SIN REACCIÓN: {persona['fallo']}"
        lineas.append(linea)
    total = medicion["costo_del_motor"]["total"]
    lineas.append(f"Costo total (lo que cuenta el motor): US${round(total['usd'], 6)} en {total['llamadas']} llamadas")
    por_llamada = round(sum(ll.get("usd") or 0.0 for ll in medicion["llamadas"]), 6)
    if abs(por_llamada - total["usd"]) > 1e-6:
        lineas.append(f"  La suma por llamada da US${por_llamada}: la diferencia es de llamadas sin uso registrado")
    if medicion.get("arranque"):
        lineas.append(
            f"Arranque del puente por petición de la web: {medicion['arranque']} s"
            " (sin la primera conexión al proveedor, que la web paga en cada petición)"
        )
    aceptada = [c for c in medicion["estratega_crudo"] if c["aceptada"]]
    if aceptada:
        lineas.append(f"Respuesta cruda del estratega (llamada {aceptada[0]['llamada']} de {len(medicion['estratega_crudo'])}):")
        lineas.append(aceptada[0]["texto"] or "")
    problemas = problemas_de_la_corrida(medicion)
    if problemas:
        lineas.append("CORRIDA INCOMPLETA:")
        lineas.extend(f"  - {problema}" for problema in problemas)
    return "\n".join(lineas)


def medir_arranque(veces: int = 3) -> list[float | None]:
    """Lo que tarda la web en arrancar el puente, sin el modelo: Python, los imports y una respuesta.

    La web corre `python -m previa.puente` en cada petición (con PREVIA_PYTHON si está); con una
    acción que no existe, el puente contesta de inmediato y sin gastar, así que el tiempo es el del
    arranque y nada más.
    """
    tiempos: list[float | None] = []
    for _ in range(veces):
        inicio = time.monotonic()
        try:
            subprocess.run(
                [os.environ.get("PREVIA_PYTHON") or sys.executable, "-m", "previa.puente"],
                input='{"accion": "medir_arranque"}',
                capture_output=True,
                text=True,
                cwd=RAIZ,
                check=False,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            tiempos.append(None)
            continue
        tiempos.append(round(time.monotonic() - inicio, 3))
    return tiempos


def buscar_caso(clave: str, casos: list[dict[str, Any]]) -> dict[str, Any]:
    """Por id completo o por un pedazo que lo identifique sin dudas ("frisby")."""
    exactos = [c for c in casos if c["id"] == clave]
    if exactos:
        return exactos[0]
    parecidos = [c for c in casos if clave.lower() in c["id"].lower()]
    if len(parecidos) == 1:
        return parecidos[0]
    disponibles = ", ".join(c["id"] for c in casos)
    raise SystemExit(f"No hay un solo caso que diga «{clave}». Los que hay: {disponibles}")


def _guardar(medicion: dict[str, Any], archivo: Path) -> None:
    archivo.write_text(json.dumps(medicion, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main(argv: list[str] | None = None, **carpetas: Any) -> int:
    """`carpetas` cambia dónde van el grupo y la simulación (para probar sin tocar las de la web)."""
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0], epilog=f"Llama al modelo real: cuesta {COSTO_ANUNCIADO}."
    )
    parser.add_argument("--caso", default="frisby", help="id del caso de casos/reales.json, o un pedazo (frisby)")
    parser.add_argument("--salida", type=Path, default=CARPETA_DE_MEDICIONES, help="dónde guardar la medición")
    args = parser.parse_args(argv)

    caso = buscar_caso(args.caso, json.loads(CASOS.read_text(encoding="utf-8"))["casos"])
    args.salida.mkdir(parents=True, exist_ok=True)  # antes de gastar: si no se puede escribir, que falle aquí
    try:
        modelo = _modelo_desde_env()
    except ErrorPuente as error:
        print(f"{error} Sin eso no se puede medir: la corrida usa el modelo real.", file=sys.stderr)
        return 2

    nombre = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{caso['id']}"
    archivo, diario = args.salida / f"{nombre}.json", args.salida / f"{nombre}.jsonl"

    def avisar(texto: str) -> None:
        print(texto, file=sys.stderr, flush=True)

    avisar(f"Llama al modelo real: cuesta {COSTO_ANUNCIADO} y tarda unos minutos.")
    avisar(f"Cada llamada se anota apenas termina en {diario}")
    # SIGTERM (un kill, o el fin de la sesión) pasa por el mismo camino que Ctrl+C: guarda lo medido.
    sigterm_anterior = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    registro = Registro(diario=diario)
    try:
        medicion = medir(
            caso, modelo, registro=registro, avisar=avisar, al_cortarse=lambda parcial: _guardar(parcial, archivo), **carpetas
        )
    except (KeyboardInterrupt, SystemExit) as corte:
        avisar(f"La corrida se cortó. Lo medido y lo ya pagado está en {archivo} y {diario}")
        return corte.code if isinstance(corte, SystemExit) and isinstance(corte.code, int) else 130
    finally:
        registro.cerrar()
        signal.signal(signal.SIGTERM, sigterm_anterior)

    _guardar(medicion, archivo)  # antes del arranque: lo pagado ya queda guardado
    avisar("Midiendo el arranque del puente (sin gastar)...")
    medicion["arranque"] = medir_arranque()
    _guardar(medicion, archivo)
    print(texto_del_resumen(medicion))
    print(f"Medición completa, con cada respuesta cruda: {archivo}")
    return 1 if problemas_de_la_corrida(medicion) else 0


if __name__ == "__main__":
    sys.exit(main())
