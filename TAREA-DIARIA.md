# Tarea diaria — producción automática (todos los días 5:41 am, hora de Ecuador, desde el 14 dic 2026)

Objetivo: cuando Giuseppe despierte, tener en el chat un ZIP con 3 temas nuevos × 2 versiones
(6 videos), portadas, guiones y descripciones cortas para TikTok.

## Pasos
0. **Zips pendientes**: leer `entregas/pendientes.md`. Si hay zips que Giuseppe no confirmó haber
   descargado, avisarle al inicio del mensaje y volver a enviarlos (SendUserFile, status proactive).
1. **Preparar**: `cd` al repo `videos-ia` (si no está, clonarlo con add_repo), `git pull`,
   e instalar herramientas: `pip3 install -q --break-system-packages edge-tts yt-dlp`.
   FECHA = fecha de hoy en Ecuador (AAAA-MM-DD).
2. **Investigar**: `python3 scripts/investigar.py FECHA` → `investigacion/virales-FECHA.md`.
   Si TikTok no responde, usar búsqueda web de temas virales y decirlo en el resumen.
3. **Elegir 3 temas** de la lista (los de más vistas y "x mediana" alta), mezclando:
   2 de ciencia/curiosidades y 1 de historia real o misterio. Aplicar el filtro editorial (abajo).
   Anotar en `investigacion/temas-usados.txt` el id de cada video de origen.
4. **Verificar los datos** de cada tema con búsqueda web (2 fuentes serias como mínimo). Si algo
   no se puede comprobar, no se dice como hecho. Si es leyenda, se dice "cuenta la leyenda".
5. **Escribir 2 guiones por tema** en `proyectos/FECHA-<tema>/video-1.json` (réplica mejorada:
   infografía, subtítulos arriba, voz Jorge, 50-70 s) y `video-2.json` (versión alternativa:
   otro formato, como reto, "3 datos", pelea o cuenta regresiva; subtítulos al centro, voz Dalia,
   40-55 s). Copiar la estructura de `proyectos/2026-12-14-calamar-colosal/`. Cada JSON debe llevar
   `titulo`, `guion`, `escenas`, `descripcion_tiktok`, `hashtags` (4-6) y `portada`
   (`linea1`, `linea2`, `escena`, `args`, `etiqueta`).
   - El guion es SIEMPRE nuevo. Del video de origen solo se toma el tema. No se copian frases,
     comparaciones ni el orden de sus datos.
   - Gancho en los primeros 2 s y pregunta o llamada a comentar al final.
6. **Escenas**: reutilizar las de `scripts/animado.py`. Si un tema necesita dibujos nuevos,
   agregar funciones `esc_<nombre>` en el mismo estilo plano.
7. **Exportar**: `python3 scripts/animado.py proyectos/FECHA-<tema>/video-N.json entregas/FECHA/<tema>-video-N.mp4`
   (máximo 2 a la vez).
8. **Revisar a ojo**: hacer una hoja de miniaturas de cada video (ffmpeg tile), mirarla y corregir
   textos encimados, dibujos cortados y subtítulos tapados. Volver a exportar lo que haga falta.
9. **Empaquetar**: `python3 scripts/empaquetar.py FECHA lote1 <tema1> <tema2> <tema3>` →
   `entregas/FECHA/videos-FECHA-lote1.zip` (solo los temas de hoy).
10. **Entregar (desde 18 dic)**: en el celular de Giuseppe los zips y los .mp4 sueltos NO se descargan.
   Se entrega en la página privada "Mis videos para descargar" (https://claude.ai/artifact/9ux8MZw3MpSZykRS8nqR5r,
   slug 482dc227-ccc0-474b-baa9-ea56cde9d269): copiar los .mp4 a descargas/videos/, añadir el día arriba en
   DIAS de descargas/index.html y subirlos con publish_files (partes < 64 MB; la página guarda máx. 256 MB:
   quitar con remove los días ya confirmados en pendientes.md). El zip se arma igual, como respaldo.
   Antes (referencia): enviar el zip con SendUserFile (status proactive, display attach). Escribir un
    resumen corto en español simple: los 6 videos (tema y formato) y cualquier problema.
    Anotar el zip en `entregas/pendientes.md` y pedirle que responda "descargado" cuando lo baje.
11. **Guardar**: commit y push al repo (los .mp4/.zip no se suben, están en .gitignore).

## Filtro editorial (obligatorio)
- NO: crímenes con víctimas menores de edad, violencia gráfica, víctimas que "narran" su muerte,
  rumores sobre famosos o personas privadas, desinformación, política partidista.
- Crímenes reales: solo casos muy cubiertos por medios serios, contados con respeto y sin
  morbo, sin dibujar a personas reales reconocibles.
- Paranormal o "basado en hechos reales" sin pruebas: se presenta como leyenda.
- No publicar nada: Giuseppe revisa y publica a mano.

## Si algo falla
Entregar lo que esté listo (aunque sean menos videos) y explicar qué faltó y por qué.
Nunca inventar datos ni dar un video por listo si no se exportó.

## Paso extra: cola para publicar en TikTok (desde 31 dic)
- Agrega los 6 videos del día a `entregas/cola-publicar.md` (descripción TikTok, hashtags, estado "esperando sí").
- Cuando exista el sitio de Netlify (clave guardada en Network secrets para api.netlify.com), sube los mp4 y anota la URL pública de cada uno.
- En el resumen del día, pídele a Giuseppe un solo "sí" por video. NO publiques nada en TikTok sin ese sí.

## Cambio pedido por Giuseppe (31 dic): aprobar temas antes de producir
- Después de investigar, NO produzcas los videos de inmediato: mándale a Giuseppe la lista de
  temas candidatos (ya filtrados) con una línea de qué trata cada uno y sus vistas.
- Espera su aprobación ("apruebo X, Y, Z") y recién entonces verifica datos, escribe guiones,
  renderiza, empaqueta y sube a la página.


## MODO 5 DIARIOS (desde 1 ene 2027, reemplaza lo de arriba)
Cada día 5:41 am (Ecuador), solo si la semana en `investigacion/temas-semana-*.md` está `aprobada`:
1. Toma los 5 temas de HOY. Verifica datos con WebSearch (si un dato no se confirma, cambia el
   tema por otro de la lista o recórtalo; nunca inventes).
2. Un guion por tema (formato v1: voz Jorge o Dalia alternando, subtítulos arriba, 40-60 s, gancho en 2 s).
3. Renderiza con `scripts/animado.py`, revisa hojas de contacto y corrige.
4. Copias ligeras en `descargas/videos/`, súbelas al sitio público con
   `python3 scripts/netlify_subir.py descargas/videos/<los 5>.mp4` y agrégalas a la página de descargas.
5. En `entregas/cola-publicar.md` agrega una sección `# FECHA` con los 5 videos asignados a los
   horarios 7:17, 12:17, 15:17, 19:17 y 21:17 (archivo, URL, descripción TikTok + hashtags),
   estado `aprobado (semana FECHA)`.
6. Actualiza temas-usados.txt, commit y push. Mensaje de 2 líneas a Giuseppe con los 5 temas de hoy.
Si la semana no está aprobada, no produzcas nada: una línea recordando que escriba "aprobado".
