# Mejoras visuales · v1.2 (13/12/2026)

Orden de Aleksei: mejorar la calidad visual de todo el sistema sin cambiar el aspecto de bloques, sin deformar los
personajes ni los escenarios, con 0 € y sin publicar nada.

## 1. Auditoría de la v1 (vídeos del 14/12, versión con la cámara corregida)

| Problema | Medida | Causa |
| --- | --- | --- |
| Imagen blanda | Nitidez 54–106 (laplaciano) | Render a 720×1280 escalado a 1080×1920 con lanczos |
| Bloques de compresión | Bordes en rejilla de 8 px ×1,27–1,38 | x264 «veryfast», CRF 21, tope de 6 Mbps (salía a 1,9–2,9 Mbps) |
| Colores desplazados | Sin etiqueta de color | FFmpeg convertía RGB→YUV con la matriz BT.601 por defecto; YouTube asume BT.709 |
| Noches demasiado oscuras | Brillo 37–49 · 13–27 % de píxeles casi negros | Exposición baja, viñeta 0,6–0,9 |
| Ruido que ensucia | Grano animado | El grano en movimiento gasta bits y se convierte en bloques |
| Texturas y caras blandas | 256 px | Tamaño de textura |
| Movimiento | 30 fps | Configuración |

## 2. Decisión: volver a renderizar, no reescalar con IA

Los vídeos salen de nuestro propio motor 3D, así que se pueden **volver a renderizar a la resolución y fotogramas
finales**: así cada píxel y cada fotograma es real, no inventado. Un reescalador con IA (Krea, Topaz…) parte de un
vídeo ya blando, puede inventar detalles (caras, dedos, texturas) y cambiaría el aspecto de los personajes, que es
justo lo que no se quiere. Además:

- Krea gasta unidades de cómputo (la cuenta tiene 182: 100 compradas y 82 gratuitas) y su plan gratuito **no da
  licencia comercial**. Usarlo exigiría la autorización expresa de Aleksei y un plan con licencia comercial.
- El reescalado de Flux en Krea solo admite vídeos de hasta 20 s; los Shorts duran 35–60 s.
- Desde GitHub Actions no hay acceso a Krea sin una clave de API de pago.

**Regla del sistema:** todo lo que sale del motor propio se regenera a 1080×1920 y 60 fps. Krea queda desactivado.
Solo tendría sentido para material que no se pueda regenerar (ahora mismo no hay ninguno).

## 3. Qué se ha cambiado

**Render (motor propio, mismo estilo de bloques):**
- 1080×1920 nativo (antes 720×1280 escalado) y 60 fps reales (la animación es procedural, no se interpolan fotogramas).
- MSAA 4× a resolución completa; mapa de sombras de 2048 (antes 1024).
- Texturas de 512 px (antes 256); caras dibujadas en vectorial a 512 px.
- Materiales nuevos para los personajes: plástico casi liso (piel y zapatos), pelo con mechones suaves y vaquero
  fino. La tela usa una trama suave en lugar de ruido de píxel (no parpadea al moverse).
- Bisel: las aristas de cada bloque se oscurecen un poco y las siluetas se leen como piezas de juguete.
- Brillo especular suave (aspecto plástico), luz de relleno desde la cámara (las caras se leen de noche) y luz de
  contorno en los personajes (se separan del fondo).
- Etalonaje nuevo: exposición por momento del día, viñeta 0,25–0,5, nitidez fina, contraste ligero, sin grano y
  tramado fijo de 1/255 contra el bandeado en los degradados oscuros.

**Exportación para Shorts:**
- H.264 High 4.2, `-preset slow -tune animation -crf 14`, GOP de 2 s, 2 B-frames, máx. 30 Mbps.
- Conversión de color precisa a BT.709 limitado (`accurate_rnd`, `full_chroma_int`) y etiquetas BT.709 en el archivo.
- AAC 320 kbps a 48 kHz.

**QUALITY AUDITOR (bloquea la entrega si falla):**
- Formato: 1080×1920, 60 fps, H.264 4:2:0 y color BT.709 etiquetado.
- Calidad de imagen: el editor guarda ~7 fotogramas de referencia **sin pérdida** (ya con subtítulos) en la misma
  pasada; el auditor extrae esos mismos fotogramas del MP4 y exige SSIM ≥ 0,975, PSNR ≥ 36 dB, nitidez conservada
  ≥ 80 %, bloques ≤ 1,20 e imagen no borrosa (nitidez mediana ≥ 15).
- Sujeto en cuadro: en cada plano con cara, la cabeza del personaje en foco se proyecta con la cámara real y tiene
  que caer dentro de la imagen.
- Se registra el parpadeo (saltos de brillo sin corte, destello ni apagón) y se avisa si aparece.
- Se mantienen todas las puertas anteriores (duración, sonoridad, negros, congelados, planos tapados, duplicados).

## 4. Antes y después (RB-0007, mismos instantes)

| Medida | Antes (v1) | Después (v2) |
| --- | --- | --- |
| Resolución de render | 720×1280 escalado | 1080×1920 nativo |
| Fotogramas por segundo | 30 | 60 |
| Bitrate de vídeo | 1,9 Mbps | 4,8 Mbps |
| Tamaño (36 s) | 9,4 MB | 22,6 MB |
| Espacio de color | sin etiquetar (convertido como BT.601) | BT.709 |
| Nitidez media (laplaciano) | 149 | 258 (+73 %) |
| Bloques de compresión (1 = ninguno) | 1,28 | 0,99 |
| Píxeles casi negros | 4,2 % | 3,0 % |
| Pérdida por compresión (v2) | — | SSIM ≥ 0,9935 · PSNR ≥ 42,7 dB · nitidez conservada ≥ 94 % |
| Nota de la rúbrica | 91,4 | 91,4 (aprobado, 0 caras fuera de cuadro en 12 planos comprobados) |

Noches: en fotogramas de prueba de 5 escenarios nocturnos el brillo medio queda en 46–79, con el tono azul y la luz
de las lámparas intactos; la media de los vídeos nocturnos completos de la v1 era 37–49 (medidas distintas: la
comparación en vídeo completo sale con la entrega rehecha).

![Antes y después, 9 s](img/antes_despues_09.0.jpg)
![Antes y después, 21 s](img/antes_despues_21.0.jpg)

Con imagen de síntesis limpia, CRF 14 da ~5 Mbps y la pérdida medida ya es invisible (PSNR > 42 dB), así que el
bitrate por debajo de la cifra orientativa de YouTube para 1080p60 (12 Mbps) solo se avisa si además baja el SSIM.

## 5. Coste

- Tiempo de render en el contenedor de prueba (2 núcleos, sin GPU): ~11 min por Short de 36 s (antes ~2 min).
  En GitHub Actions (4 núcleos) los tres vídeos del día caben de sobra en el límite de 150 min. 0 €.

Herramienta para repetir la comparación: `python herramientas/comparar_versiones.py viejo.mp4 nuevo.mp4 carpeta/`.
