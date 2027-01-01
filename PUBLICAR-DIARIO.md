# Publicación diaria (modo semanal)

Corre todos los días a las 6:47 pm (Ecuador).

1. `git pull`. Abre `entregas/cola-publicar.md` y busca la semana con estado `aprobada`.
   Si no hay semana aprobada, no publiques nada: solo una línea a Giuseppe recordándole que
   escriba "aprobado" si le gustan los videos de la semana.
2. Toma el video asignado a HOY. Si ya está marcado `publicado`, no hagas nada.
3. URL pública: si el sitio de Netlify existe (clave en Network secrets para api.netlify.com),
   sube el mp4 con `python3 scripts/netlify_subir.py <mp4>` (sitio video-viral-ia-giuseppe) y anota la URL directa. Si Netlify no responde / no hay clave, NO publiques:
   avísale en 2 líneas que hoy toca el video X, que lo baje de la página y lo suba él
   (con "Contenido generado por IA" activado), y que falta la clave de Netlify para hacerlo solo.
4. Con URL lista: publica con Windsor `tiktok_organic_create_video_post` en la cuenta VYRAL,
   caption = descripción + hashtags, `is_ai_generated: true`.
5. Marca el video como `publicado (fecha, id)` en cola-publicar.md. Si falla, anota el error
   y díselo a Giuseppe en simple.
6. Si hay videos publicados hace 2+ días, lee sus vistas con Windsor (tiktok_organic, get_data)
   y anótalas en la sección "Métricas" de cola-publicar.md (sirve para rehacer lo que funciona).
7. Commit y push. Mensaje a Giuseppe de 1-2 líneas: qué se publicó hoy.
