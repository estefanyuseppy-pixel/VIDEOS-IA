# Tarea SEMANAL: lista de temas (domingo 5:41 am Ecuador)

Desde el 1 ene 2027 Giuseppe quiere **5 videos diarios** publicados en buenas horas.
El domingo NO se hacen videos: se arma la lista de temas de la semana.

1. `git pull`, `pip3 install -q --break-system-packages edge-tts yt-dlp`.
2. `python3 scripts/investigar.py FECHA`; revisa la sección "Métricas" de `entregas/cola-publicar.md`
   y mete temas parecidos a los que mejor funcionaron.
3. Arma 35 temas (5 por día, lunes a domingo) que pasen el filtro editorial de CLAUDE.md,
   mezclando ciencia/curiosidad, animales, historia y misterio verificable. Sin repetir
   `investigacion/temas-usados.txt`.
4. Guárdalos en `investigacion/temas-semana-FECHA.md` con día, una línea de qué trata y fuente probable.
   Estado arriba: `estado: esperando "aprobado"`.
5. Commit y push. Mensaje corto a Giuseppe con la lista agrupada por día y:
   "Si te gustan, escribe **aprobado** (o dime cuáles cambio)".

Cuando Giuseppe escriba "aprobado" en el chat (no un mensaje automático): cambia el estado a
`aprobada (fecha)`, commit y push. Eso autoriza producir Y publicar los videos de esa semana.
