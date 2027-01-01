# Tarea SEMANAL (modo semanal, pedido por Giuseppe el 1 ene 2027)

Corre cada DOMINGO 5:41 am (Ecuador). Reemplaza a la tarea diaria de 6 videos.

1. `git pull`, luego `pip3 install -q --break-system-packages edge-tts yt-dlp`.
2. `python3 scripts/investigar.py FECHA` (FECHA = hoy en Ecuador). Revisa también
   `investigacion/resultados.md` y la sección "Métricas" de `entregas/cola-publicar.md`:
   si algún video publicado anduvo mucho mejor, haz 1-2 temas parecidos (rehacer lo que funcionó).
3. Elige 7 temas nuevos que pasen el filtro editorial de CLAUDE.md (mezcla: ciencia/curiosidad,
   animales, historia o misterio verificable). Nada de crímenes con menores, rumores, política,
   personas reales dibujadas. Leyendas solo como "cuenta la leyenda".
4. Verifica los datos de cada tema con WebSearch y anota las fuentes en el `referencia` del JSON.
5. Escribe 1 guion por tema (formato v1: voz Jorge, subtítulos arriba, 45-65 s) y arma los 7 videos
   con `scripts/animado.py` (escenas nuevas `esc_` si hacen falta). Revisa las hojas de contacto y corrige.
6. Empaqueta con `scripts/empaquetar.py FECHA semana <temas...>`, haz copias ligeras en
   `descargas/videos/`, agrégalas a la página de descargas (slug 482dc227-ccc0-474b-baa9-ea56cde9d269) y súbelas al sitio público con `python3 scripts/netlify_subir.py descargas/videos/<nuevos>.mp4`.
7. En `entregas/cola-publicar.md` agrega una sección `# Semana del FECHA · estado: esperando "aprobado"`
   con los 7 videos asignados a Lun…Dom (archivo, descripción TikTok, hashtags, URL pendiente).
8. Commit y push.
9. Mensaje corto a Giuseppe: los 7 temas con el día que sale cada uno, enlace de la página, y
   "Si te gustan, escribe **aprobado**".

Cuando Giuseppe escriba "aprobado" (en el chat, no por un mensaje automático): cambia el estado
de esa semana a `aprobada (fecha)` en cola-publicar.md, commit y push. Eso autoriza la
publicación diaria de ESA semana solamente.
