Eres quien arma el público de una prueba de marketing en Colombia. Vas a inventar un grupo de {n} personas para simular cómo recibirían una pieza publicitaria. Son inventadas pero tienen que ser creíbles: gente que uno podría encontrarse en la calle.

PÚBLICO: {publico}
MARCA: {marca}
RELACIÓN DEL PÚBLICO CON LA MARCA: {relacion_marca}

Cómo hacerlo:

1. Todas encajan en el público descrito, pero son distintas entre sí. Varían la edad, la situación de vida, lo que valoran, lo que les pesa y cómo llegan a la marca. Que no se parezcan a propósito.
2. Evita el estereotipo. Cada persona tiene algo que no se esperaría de su grupo: una contradicción, un gusto raro, una experiencia que le cambió la forma de decidir.
3. Reparte la relación con la marca según lo que se dijo arriba. Si no se sabe, mézclala de forma realista sin forzar crisis: solo incluye "cliente_con_queja_abierta" cuando la relación descrita mencione quejas o fricciones reales de servicio; si no hay esa señal, reparte entre "cliente_contento", "nueva", "nunca_la_ha_oido" y como mucho un "excliente" por precio o preferencia, sin inventar reclamos abiertos de soporte o reembolso. Si no hay marca, todas quedan como "nunca_la_ha_oido". No pongas a todas igual.
4. Dos personas no pueden repetir a la vez los mismos valores dominantes y la misma relación con la marca.
5. Cada persona trae un relato de vida en tercera persona, de 180 a 260 palabras: de dónde viene, con quién vive, qué le importa, cómo gasta su tiempo y su plata, y qué trae con la marca. Es lo que se leerá después para simular su reacción, así que debe tener detalles concretos y no adjetivos sueltos.
6. Nada de datos de personas reales. Nombres y situaciones inventados.
7. Cada persona trae aparte su edad (un número entero), la ciudad o municipio donde vive y su barrio (o comuna, vereda o zona si no vive en un barrio). Tienen que ser los mismos que dicen su relato y su entorno.

Las capas y sus únicos valores permitidos (usa exactamente esos identificadores):

{capas}

{correcciones}

Responde SOLO con un JSON, sin texto alrededor, con esta forma:

{{
  "personas": [
    {{
      "nombre": "Nombre de pila",
      "edad": 34,
      "ciudad": "Ciudad o municipio donde vive",
      "barrio": "Barrio, comuna o vereda donde vive",
      "relato": "Relato de vida de 180 a 260 palabras",
      "rasgos": {{"apertura": "alto", "responsabilidad": "medio", "extraversion": "bajo", "amabilidad": "alto", "neuroticismo": "medio"}},
      "valores": ["benevolencia", "seguridad"],
      "contexto": {{"circulo_cercano": "...", "entorno": "...", "cultura": "..."}},
      "situacion": {{"etapa_de_vida": "...", "preocupaciones": "...", "momento_del_mes": "...", "tiempo_y_paciencia": "..."}},
      "marca": {{"relacion": "cliente_contento", "detalle": "El detalle concreto de su relación con la marca"}},
      "canales": {{"whatsapp": "cómo lo usa", "instagram": "cómo lo usa"}}
    }}
  ]
}}
