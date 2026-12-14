# Plan por fases — Cuenta de VIDEOS IA

> Precios aproximados en USD/mes, según planes públicos conocidos. Pueden cambiar:
> confirmar en la página de cada servicio antes de pagar.

---

## FASE 1 — Investigación + guiones + descripciones  (semanas 1-3)

**Qué hace Claude**
- Cada semana: analiza los videos de referencia (temas, ganchos, duración, formato,
  vistas) y entrega `investigacion/AAAA-MM-DD.md` con 5-7 temas propuestos y por qué.
- Por cada tema aprobado: guion de 30-60 s, gancho de 2 s, lista de escenas con
  prompts para generar imágenes/video, descripción TikTok + descripción Instagram
  con hashtags.

**Qué necesito de ti**
| Qué | Para qué | Costo/mes |
|---|---|---|
| Tu plan de Claude actual | Hacer todo esto en la sesión | lo que ya pagas |
| Cuenta de GitHub (gratis) + crear un repositorio | Que CLAUDE.md, guiones y scripts se guarden entre sesiones | $0 |
| Datos de la competencia (elige una) | | |
| · Opción A: tú me pegas 10-20 enlaces/capturas de los videos más vistos de cada cuenta | Manual, sin costo | $0 |
| · Opción B: cuenta Apify (lector de perfiles TikTok) + permitir su dominio en la red | Automático | $0-49 (hay crédito gratis mensual) |

**Lo que haces tú a mano mientras tanto**
- Eliges los temas de la lista.
- Generas voz, imágenes y editas como ya lo haces, usando mis guiones.
- Publicas a mano y marcas "contenido IA" en cada app.

---

## FASE 2 — Edición automática  (semanas 4-8)

**Qué hace Claude (con scripts que yo escribo)**
1. Guion → **voz** (API de voz).
2. Escenas → **imágenes o clips** generados con IA.
3. **Montaje con ffmpeg** (ya instalado): 1080×1920, 30-60 s, movimiento suave sobre
   imágenes, música libre de derechos opcional.
4. **Subtítulos automáticos** grandes, estilo TikTok (Whisper, gratis, se instala con pip).
5. Entrega en `entregas/AAAA-MM-DD/`: `video-1.mp4` + `descripcion-1.txt`, etc.

**Qué necesito de ti**
| Herramienta | Para qué | Costo/mes aprox. |
|---|---|---|
| Voz gratuita edge-tts (elegida) · ElevenLabs opcional a futuro | Voz en español latino | $0 (ElevenLabs: $5-22) |
| Imágenes IA: OpenAI o fal.ai/Replicate (clave API) | 6-10 imágenes por video | $5-15 para ~30 videos |
| Opcional — clips de video IA (Kling, Runway, Veo, Luma) | Movimiento real, más "premium" | $15-100 según volumen |
| Música: biblioteca libre de derechos (o el audio de la app al publicar) | Fondo | $0 |
| Permitir en la red de la sesión los dominios de esas APIs | Que los scripts las llamen | $0 |

Las claves se guardan en la configuración segura del entorno, **nunca** pegadas en el chat.

**Costo total Fase 2:** ~$10-40/mes con imágenes; ~$40-140/mes con clips de video IA.

**Lo que haces tú a mano mientras tanto**
- Revisas cada video antes de publicar (5 min por video).
- Sigues publicando a mano y marcando "contenido IA".

---

## FASE 3 — Publicación automática  (semanas 9-12+)

**Opción recomendada al inicio: un programador de publicaciones con API**
| Herramienta | Qué hace | Costo/mes aprox. |
|---|---|---|
| Metricool, Buffer o Upload-Post | Publica en TikTok + Instagram desde un solo lugar | $0-25 |

**Opción directa (más trabajo, gratis)**
| Qué | Requisitos | Costo |
|---|---|---|
| Instagram Graph API | Cuenta Instagram Profesional + Página de Facebook vinculada + app en Meta for Developers | $0 |
| TikTok Content Posting API | App en TikTok for Developers. **Hasta que TikTok aprueba la app, solo publica en privado** | $0 |

**Necesito de ti:** acceso a esas cuentas y aprobar las conexiones (el inicio de sesión lo
haces tú; yo nunca necesito tu contraseña).

**Marca de IA:** en Fase 3 verifico si cada API permite marcar "contenido IA". Si una no
lo permite, el video se deja programado como borrador y tú activas el interruptor en la app.

**Lo que haces tú:** aprobar la tanda semanal (o dar luz verde para publicar sin revisión).

---

## Resumen de costos
| Fase | Mínimo | Cómodo |
|---|---|---|
| 1 | $0 extra | ~$49 (Apify) |
| 2 | ~$10 | ~$40-140 |
| 3 | $0 | ~$25 |
