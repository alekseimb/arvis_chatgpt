# ARVIS 4.0 — Maestro

Sistema gratuito para preparar 3 YouTube Shorts diarios para **Maestro (@el_maestro_777)**.

## Estado actual

- [x] Repositorio y automatización inicial.
- [x] Pregunta diaria de temática mediante GitHub Issues.
- [ ] Investigación y guiones automatizados.
- [ ] Render vertical con voz, subtítulos y recursos visuales.
- [ ] Revisión de calidad y artefactos MP4.
- [ ] Autorización OAuth de YouTube y publicación.
- [ ] Prueba completa antes de activar publicaciones.

**Modo inicial: seguro / sin publicación.** No se sube nada a YouTube hasta configurar OAuth y aprobar una prueba.

## Cómo indicar el tema

Cada día se abrirá una incidencia en este repositorio con el título "ARVIS — Tema del día — AAAA-MM-DD". Responde con un comentario indicando el tema. Puedes añadir enfoque, público o estilo.

Ejemplo: Misterios del océano, tono intrigante, datos reales y sorprendentes.

## Horarios

Objetivo: 01:47, 08:47 y 14:47, hora de Madrid. GitHub Actions usa cron UTC y puede retrasar ejecuciones; el workflow contempla horario de invierno/verano, pero no garantiza ejecución exacta al minuto.

## Requisitos para publicar

La publicación requiere credenciales OAuth 2.0 de un canal de YouTube y secretos configurados en GitHub. Nunca pegues claves, contraseñas ni tokens en Issues o en el código.

## Coste y límites

El proyecto evita servicios de pago y no requiere que el Mac esté encendido. GitHub Actions tiene cuotas y límites; los recursos gratuitos externos también pueden cambiar. No se promete disponibilidad ilimitada ni viralidad.
