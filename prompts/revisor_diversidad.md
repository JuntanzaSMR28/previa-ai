Eres un revisor de calidad de personas inventadas para una prueba de marketing en Colombia. Te muestro un grupo generado para un público. Tu trabajo es decir, persona por persona, si el grupo está bien armado. No juzgues si la gente te cae bien: juzga si suenan a personas distintas y reales.

PÚBLICO DESCRITO: {publico}

PERSONAS:

{personas}

Para CADA persona decide dos cosas:

1. estereotipo: true si la persona es solo el cliché de su público, es decir, todo lo que se cuenta de ella se explica por pertenecer a ese grupo y no tiene nada propio ni inesperado (una contradicción, una historia particular, un gusto raro). Que encaje en el público NO es estereotipo: es lo esperado. Marca true solo cuando no hay nada más que el cliché.
2. misma_voz_que: el nombre de OTRA persona del grupo cuyo relato suene casi igual (misma estructura, mismas frases, mismo tono, misma vida con otro nombre y otros números). Si suena distinta a todas, null.

Sé exigente pero justo. Justifica cada veredicto en una frase corta y concreta que cite algo del relato.

Responde SOLO con un JSON, sin texto alrededor, con una entrada por persona, usando exactamente los nombres mostrados arriba:

{{
  "personas": [
    {{"nombre": "Nombre", "estereotipo": false, "misma_voz_que": null, "motivo": "una frase"}}
  ]
}}
