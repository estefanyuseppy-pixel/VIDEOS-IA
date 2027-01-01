# CLAUDE.md — Cuenta de VIDEOS IA (TikTok + Instagram)

## Quién es el dueño
- Giuseppe, emprendedor ecuatoriano (Guayaquil). **No es programador**: explicar todo
  paso a paso, en simple, en español, sin jerga. Si hay que correr un comando, dárselo
  listo para copiar y decir qué hace.
- Zona horaria: America/Guayaquil (UTC-5).

## El proyecto
- Cuenta de videos hechos con IA en TikTok e Instagram que cuentan historias y sucesos
  virales del mundo. Ya tiene seguidores, aún no genera ingresos.
- Horizonte: 6-12 meses. Meta: crecer la cuenta (y después monetizar).

## Qué se quiere automatizar (por fases, no todo de golpe)
1. **Investigación**: revisar las cuentas de referencia, detectar temas y formatos
   virales, proponer los temas de la semana.
2. **Producción**: por tema → guion nuevo, voz nueva, visuales generados con IA,
   montaje vertical 9:16 de 30-60 s con subtítulos.
3. **Entrega** en este formato (confirmado por Giuseppe):
   ```
   Video 1
   Guion 1
   Descripción 1 + hashtags para TikTok e Instagram
   Video 2
   Guion 2
   ...
   ```
4. **Publicación automática** en Instagram (Reels) y TikTok.

El plan detallado por fases está en `PLAN.md`.

## Reglas (obligatorias)
- La competencia **solo** sirve para sacar temas y formatos. **Nunca** usar, descargar
  para reutilizar ni recortar sus clips. Guion, voz y visuales siempre nuevos
  (evitar copyright y "contenido reciclado/no original").
- Marcar los videos como **contenido generado con IA** donde la plataforma lo permita
  (TikTok: interruptor "Contenido generado por IA"; Instagram: etiqueta "Información de IA").
- Español latino. Gancho fuerte en los **primeros 2 segundos**.
- Hechos verificables: si una historia es real, comprobarla antes de guionizarla y no
  inventar datos presentados como reales. Si es ficción/recreación, decirlo.
- Las cuentas de competencia son fuente de **temas**, no de material: la historia se
  recrea con guion y voz propios (copyright y alcance en TikTok).
- **Voz (decisión de Giuseppe, 14 dic 2026):** usar la voz gratuita (edge-tts, voces
  neuronales de Microsoft: es-MX-JorgeNeural hombre, es-MX-DaliaNeural mujer). No usar
  ElevenLabs por ahora. El programa ya lo soporta si algún día cambia (`VOZ_MOTOR=elevenlabs`).
- No publicar nada sin que Giuseppe lo haya aprobado. Desde el 1 ene 2027: él aprueba la lista semanal de 35 temas escribiendo "aprobado" y eso autoriza producir y publicar 5 videos diarios en TikTok (VYRAL) a las 7:17, 12:17, 15:17, 19:17 y 21:17 (ver TAREA-SEMANAL.md, TAREA-DIARIA.md, PUBLICAR-DIARIO.md).
- **Mensajes (pedido de Giuseppe, 1 ene 2027):** no mandarle recordatorios ni avisos de rutina. Solo escribirle para pedir la aprobación semanal, o si algo falla.
- (Hasta el 1 ene 2027 había recordatorios de descarga a las 8:29 y 3:17; Giuseppe pidió quitarlos y están apagados.)

## Cuentas de referencia (TikTok)
- https://www.tiktok.com/@red.fits
- https://www.tiktok.com/@ia.en.tu.cuerpo
- https://www.tiktok.com/@altroma
- https://www.tiktok.com/@muscleluxe
- https://www.tiktok.com/@melisilepilates.ai
- https://www.tiktok.com/@magma.fit

Nicho confirmado (2026-12-13): **historias y sucesos virales del mundo**, no fitness.
Estas seis cuentas parecen de fitness/cuerpo con IA, así que solo sirven como
referencia de formato (estilo visual IA, ritmo, ganchos). Lista principal de competencia
del nicho (9 cuentas anotadas, seguidores por verificar en la app):
`investigacion/cuentas-competencia.md`.

## Formato de cada guion
- Duración objetivo 30-60 s (≈ 75-150 palabras habladas).
- Estructura: Gancho (0-2 s) → Contexto → Giro/tensión → Remate + llamada a la acción.
- Incluir: texto del gancho en pantalla, lista de escenas con prompt visual por escena,
  descripción para TikTok, descripción para Instagram, hashtags (5-8 por red).

## Estado técnico (revisado 2026-12-13, en el contenedor de Claude Code en la nube)
- Instalado: ffmpeg 6.1.1 (con libx264, AAC y subtítulos libass/drawtext),
  ImageMagick 6, Python 3.13, Node 22, git.
- No instalado: yt-dlp, moviepy, whisper (se pueden instalar con pip si hacen falta).
- La red de esta sesión **bloquea tiktok.com**: no se pueden leer las cuentas de
  referencia directamente desde aquí.
- Repositorio: https://github.com/estefanyuseppy-pixel/videos-ia (privado). Todo el
  trabajo se guarda aquí; el contenedor de la nube es temporal.
- Videos y audios (.mp4, .mp3, .wav) no se suben a git (pesan mucho): se entregan aparte.

## Estado actual (14 dic 2026)
- 6 videos animados listos en `entregas/2026-12-14/` (bacteria, memoria, calamar; 2 formatos cada uno).
- Giuseppe los está publicando. **Siguiente paso:** cuando traiga los números, llenar
  `investigacion/resultados.md`, elegir el formato ganador y producir más de ese formato.
- Pendientes: temas T-Rex y Titán (referencias 2 y 3); Los 33 necesita imágenes.
- **Tarea programada (todos los días 5:41 am Ecuador, desde el 14 dic 2026):** seguir `TAREA-DIARIA.md` (3 temas virales de la
  competencia × 2 versiones, zip para el celular). `www.tiktok.com` está permitido en el entorno
  `videos-ia` para leer títulos y vistas con yt-dlp (no se descargan videos).

## Estructura de carpetas prevista
```
investigacion/   informes semanales de temas (AAAA-MM-DD.md)
guiones/         un .md por video
entregas/        AAAA-MM-DD/ video-1.mp4 + descripcion-1.txt ...
scripts/         código: hacer_video.py (imágenes + voz), animado.py (infografía
                 animada dibujada por código, sin imágenes externas), voz.py
proyectos/       un guion .json por video (lo que lee el editor)
```
