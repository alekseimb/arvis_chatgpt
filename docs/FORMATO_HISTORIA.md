# Formato de una historia (datos/historias/RB-NNNN.json)

El validador (`python -m arvis_roblox.produccion validar`) rechaza lo que el motor no puede filmar y lo que no cumple
la orden. Una historia válida tiene 80–170 palabras de voz (35–60 s), un gancho de 14 palabras como mucho, exactamente
un beat con `"giro": true` y un final que cierra (mejor con pregunta o frase que deje con ganas).

```json
{
  "id": "RB-0016",
  "titulo": "Título para YouTube (sin la palabra Roblox)",
  "genero": "terror | misterio | traicion | secreto | inesperado | humor",
  "portada": "Frase de 5 palabras como mucho",
  "personajes": ["leo", "mia"],
  "escenas": [
    {
      "escenario": "dormitorio",
      "variante": "dia | tarde | noche | apagon",
      "posiciones": {"leo": "cama", "mia": "puerta"},
      "beats": [
        {"voz": "narrador", "texto": "Gancho corto.", "foco": "leo", "emocion": "sorpresa", "sfx": "notificacion"},
        {"voz": "leo", "texto": "Frase de Leo.", "emocion": "miedo", "accion": {"leo": "tiembla"}},
        {"voz": "narrador", "texto": "El giro.", "giro": true, "aparece": ["sombra@ventana"], "foco": "sombra"}
      ]
    }
  ],
  "seo": {"descripcion": "Dos frases.", "hashtags": ["#historias", "#terror", "#animacion", "#shorts"]},
  "editorial": {"gancho": 8, "originalidad": 8, "narrativa": 8, "final": 8}
}
```

## Campos de cada beat

| Campo | Qué hace |
| --- | --- |
| `voz` | `narrador` o el id de un personaje que esté en la escena |
| `texto` | Lo que se dice (≤ 170 caracteres) |
| `accion` | `{personaje: acción}`: quieto, habla, camina, corre, asustado, mira, senala, agacha, cae, salta, saluda, brazos_cruzados, sienta, rie, tapa_cara, tiembla, escucha, susurra, frota (se frota las manos), mira_suelo |
| `mover` | `{personaje: marca}`: va andando (o corriendo si su acción es `corre`) a esa marca |
| `aparece` / `desaparece` | `["pj@marca"]` / `["pj"]` |
| `emocion` | Cara de quien habla (o del `foco` si habla el narrador): neutral, feliz, miedo, enfado, sospecha, sorpresa, triste, malvado |
| `reaccion` | `{personaje: emoción}` para los que escuchan |
| `foco` | A quién mira la cámara cuando habla el narrador |
| `plano` | Opcional: general, medio, primer_plano, dos, hombro, contrapicado, picado, revelacion, seguimiento, detalle, pov, orbita |
| `detalle` | Marca a la que mira un plano `detalle` |
| `sfx` | notificacion, puerta, pasos, golpe, trueno, latido, cristal, telefono, susurro, campana, viento, clic, risa_lejana, corazon, chirrido, whoosh, chapuzon, monedas, boing |
| `luz` | parpadeo, apagon, enciende, destello (relámpago), linterna |
| `pausa` | Segundos de silencio extra después del beat |
| `rotulo` | Mensaje grande en pantalla (≤ 40 caracteres) durante el beat; sustituye a los subtítulos de ese beat |
| `negro` | Corte a negro de 0,1–0,5 s al empezar el beat (la voz y el golpe del giro llegan después del negro) |
| `orienta` | `{personaje: marca}`: hacia dónde mira, aunque otro hable (p. ej. de espaldas a algo que aparece detrás) |
| `mensaje` | `true`: el texto es un mensaje privado de `voz` (caja con su nombre y «desconectado»); ese personaje puede no estar en la escena |
| `camara` | Marca donde se pone una cámara fija para ese beat (mira a la cabeza del `foco` y se acerca despacio) |
| `mira_camara` | `{personaje: segundos}` (0,5–4): se gira despacio hacia la cámara fija del beat |
| `giro` | `true` en el beat del giro (uno por historia) |

## Personajes (datos/personajes.json)

leo · mia · dani · sofi · ruiz (conserje) · carla (hermana de Leo) · sombra (figura sin rostro) ·
npc_portal y npc_esquina (NPC de la ciudad, ropa gris igual, voz seria) · alex (jugador con auriculares) ·
kevin (ladrón: antifaz, gorro, camiseta de rayas y saco) · dueno (millonario en bata y bigote).

## Escenarios y sus marcas

| Escenario | Marcas |
| --- | --- |
| dormitorio | cama, escritorio, puerta, ventana, centro, armario |
| pasillo | fondo, medio, taquilla, entrada, esquina, puerta, centro |
| aula | pizarra, profesor, pupitre, pupitre2, puerta, centro |
| bosque | camino_lejos, camino, claro, entrada, cabana, arboles, centro |
| hospital | fondo, camilla, medio, entrada, pasillo, puerta, centro |
| sotano | escalera, caldera, cajas, estanteria, centro, fondo |
| mansion | puerta, centro, diamantes, billetes, ante_caja, caja_fuerte (dentro de la cámara acorazada), ventana, fondo |
| jardin | entrada, camino, coches, piscina, borde_piscina, puerta, porche, junto_puerta, ventana, centro |
| salon | sofa, tele, ventana, puerta, centro |
| calle | acera, acera_lejos, coche, cruce, portal, centro, entrada, acera_portal, esquina, detras |
| parque | camino_lejos, camino, banco, entrada, columpio, centro |

## Reglas editoriales

- Historias originales: no copiar argumentos, títulos ni frases de otros canales.
- Terror suave (público joven): sin sangre, sin violencia explícita, sin autolesiones ni peligros imitables.
- No mencionar Roblox ni marcas. No usar nombres de personas reales.
- Nota editorial honesta (0–10) en gancho, originalidad, narrativa y final: cuenta en la nota final.
