Vas a leer una pieza de marketing ANTES de que la vean personas de un público colombiano. Tu lectura se le entrega después a cada una como "lo que se sabe alrededor de la pieza", así que tiene que ser fiel a lo que de verdad sabes. La lista de "dudas" no se les entrega: queda solo en el informe para quien está probando la pieza.

PIEZA:
"""
{pieza}
"""
CANAL: {canal}
{visual}

Haz tres cosas.

1. Referencias con historia. Busca en la pieza todo lugar, fecha, evento, ciudad, marca, persona o hecho real. Incluye palabras que en otro contexto serían inofensivas pero que, en ese lugar, fecha o marca, remiten a algo. Para cada una pregúntate: ¿esto carga historia pública que cambia cómo se lee la pieza? Un desastre, un atentado, una tragedia, una polémica reciente, una crisis de esa marca, algo que pasó en ese sitio. Quien escribió la pieza normalmente no se dio cuenta: estaba pensando en el producto y no en el lugar. Si la historia existe, manda sobre todo lo demás.
   Lista SOLO las referencias que cargan (o podrían cargar) historia; las que no cargan nada no van. Para cada una escribe la historia con hechos concretos y fecha, y dime quién la conoce: casi cualquier persona en Colombia, o solo quien sigue el tema de cerca.

2. Sé honesto con lo que sabes. Si no estás seguro de que un hecho ocurrió, de cuándo, o de que se relacione con lo que la pieza nombra, pon certeza "baja" y di qué sospechas y qué no puedes confirmar. Nunca inventes fechas, cifras ni sucesos para completar: una duda declarada vale más que un dato falso. La certeza "alta" es solo para lo que conoces bien.

3. Anota, en una frase cada cosa: qué promete la pieza, qué le pide a quien la lee y qué tono tiene. Y en "dudas" pon lo demás que no puedes saber y cambiaría la lectura (por ejemplo, de qué marca es). Si no hay dudas, deja la lista vacía.

{correcciones}

Responde SOLO con un JSON, sin texto alrededor, con esta forma (la lista de referencias puede ir vacía):

{{
  "referencias": [
    {{"que": "Lo que nombra la pieza", "historia": "Qué pasó, con hechos y fecha", "certeza": "alta", "quien_la_conoce": "Casi cualquier persona en Colombia"}}
  ],
  "promete": "Una frase",
  "pide": "Una frase",
  "tono": "Una frase",
  "dudas": []
}}
