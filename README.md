# ARVIS ROBLOX 4.0

Sistema autónomo que prepara cada día **3 Shorts de historias originales** (terror, misterio, traiciones, secretos y
giros inesperados), en español, verticales 9:16 y de 35–60 s. Coste: 0 €. **No publica nada:** deja los vídeos en un
borrador privado de *Releases* para que Aleksei los revise y los suba a mano.

## Cómo funciona (sin trabajo manual)

| Paso | Agente | Módulo |
| --- | --- | --- |
| Elige 3 historias distintas (género, sitio y reparto) y sin repetir | STORY DIRECTOR | `historias.elegir` |
| Banco de historias originales con gancho, giro y final; validador | SCREENWRITER | `datos/historias/`, `historias.validar` |
| 7 personajes propios y 9 escenarios hechos por código, texturas y caras | VISUAL DESIGNER | `personajes`, `escenarios`, `texturas` |
| 12 tipos de plano, cámara que no atraviesa paredes ni muebles | ROBLOX CAMERA | `camara`, `director` |
| Voces por personaje, música y efectos propios, subtítulos, montaje FFmpeg | VIDEO EDITOR | `voz`, `audio`, `subtitulos`, `editor` |
| Controles medidos y nota de 7 criterios (mínimo 85) | QUALITY AUDITOR | `calidad` |
| Paquete diario con título, descripción y franja; aviso | YOUTUBE MANAGER | `entrega`, flujo de GitHub Actions |

Todo se renderiza en 3D por software (OpenGL de Mesa, sin GPU) con un motor propio de piezas: estética de juego de
bloques **sin usar Roblox, sus avatares ni su logotipo**. Por eso los títulos y descripciones no mencionan Roblox.

Imagen (v1.2, 13/12/2026): render nativo **1080×1920 a 60 fps** (sin reescalar), antialiasing MSAA 4×, texturas de
512 px, sombras de 2048, bisel en las aristas, luz de relleno y de contorno, H.264 CRF 12 «slow» con color BT.709
etiquetado. Antes de entregar, el QUALITY AUDITOR compara el MP4 con fotogramas renderizados sin pérdida (SSIM, PSNR,
nitidez, bloques) y comprueba que la cara del personaje en foco está dentro del encuadre. Detalle y comparación
antes/después en [`docs/MEJORAS_VISUALES.md`](docs/MEJORAS_VISUALES.md).

Estilo v1.3: el de las animaciones de juegos de bloques (cielo azul con nubes, pueblo de colores con banderines,
personajes de plástico con la cabeza redondeada y subtítulos de una palabra), con personajes y escenarios propios.

## Cada día

El flujo `.github/workflows/produccion-diaria.yml` se lanza a las 20:11, 23:37 y 04:23 (Madrid). La primera ejecución
que llega prepara la entrega del día siguiente; las demás ven que ya existe y terminan. Al acabar:

- Releases → borrador **«Entrega AAAA-MM-DD»**: `1200_RB-NNNN.mp4`, `1700_…`, `2100_…`, sus portadas y `entrega.md`
  con título, descripción y nota de cada vídeo. Los borradores solo los ve quien tiene acceso de escritura.
- Comentario en la incidencia «ARVIS ROBLOX · avisos de entregas» (te llega como notificación de GitHub).
- `datos/estado.json` guarda qué historias se usaron, sus notas y los errores.

Si una historia no llega a 85 o falla un control, no se entrega y entra la siguiente.

## Órdenes útiles

```bash
python -m arvis_roblox.produccion validar          # revisa el banco de historias
python -m arvis_roblox.produccion estado           # historias libres y días de reserva
python -m arvis_roblox.produccion historia RB-0001 # monta un vídeo suelto y lo puntúa
python -m arvis_roblox.produccion historia RB-0001 --previa   # hoja con un fotograma por plano (segundos)
python -m arvis_roblox.produccion dia --fecha 2026-12-14
python -m pytest -q tests
python herramientas/comparar_versiones.py viejo.mp4 nuevo.mp4 comparacion/   # antes/después lado a lado
```

## Añadir historias

Formato en [`docs/FORMATO_HISTORIA.md`](docs/FORMATO_HISTORIA.md). Cada historia es un JSON en `datos/historias/`.
Pide a ARVIS en el chat del Proyecto: «escribe 21 historias nuevas para ROBLOX»; las valida y las sube.

## Licencias de lo que aparece en los vídeos

- Personajes, escenarios, texturas, caras, animación, música y efectos: creados por código en este repositorio.
- Voces: Kokoro-82M (Apache-2.0), en local. Tipografía: Lilita One (SIL Open Font License 1.1).
- Sin vídeo generado de pago ni recursos de terceros. Krea no se usa (ni para generar ni para reescalar): su plan
  gratuito no da licencia comercial y reescalar con IA gastaría créditos y puede inventar detalles; como los vídeos
  salen de nuestro motor, se vuelven a renderizar a la resolución final, que es mejor. Ver `docs/MEJORAS_VISUALES.md`.

## Requisitos (los instala el flujo)

Python 3.12, FFmpeg con libass y rubberband, Mesa (EGL), libcairo2 y `pip install -r requirements.txt`.
En un Mac funciona igual (OpenGL de macOS); Kokoro y la tipografía se descargan de GitHub la primera vez.
