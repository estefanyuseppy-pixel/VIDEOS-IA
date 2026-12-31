# Zips enviados que Giuseppe todavía NO confirmó haber descargado

Regla (pedida por Giuseppe el 15 dic 2026): Claude no puede ver si un archivo se descargó.
Por eso cada zip queda aquí como "pendiente" hasta que Giuseppe escriba que ya lo bajó
(por ejemplo "descargado", "ya lo tengo" o "listo"). Mientras esté pendiente:
- al entregarlo (tarea de las 5:41 am) y a las 8:29 am (recordatorio), recordarle que lo descargue y reenviarlo;
- en la tarde (tarea programada de las 3:17 pm, Ecuador) preguntarle si ya lo descargó y reenviarlo;
- si el zip ya no está en el contenedor (se borra al reiniciarse), rehacerlo con
  `python3 scripts/empaquetar.py ...`; si faltan los videos, volver a exportarlos o avisarle.
Cuando confirme, pasar la línea a "Confirmados".

## Pendientes
Nota 18 dic: en el celular de Giuseppe los zips NO se descargan (botón Descargar no aparece).
Ahora se envían los videos SUELTOS (.mp4, display render), por tandas de un día/lote:
él escribe "listo" y se manda la siguiente tanda. Los videos sueltos tampoco bajan. NUEVO MÉTODO: página privada "Mis videos para descargar" https://claude.ai/artifact/9ux8MZw3MpSZykRS8nqR5r (slug 482dc227-ccc0-474b-baa9-ea56cde9d269, capacidad downloads; fuente en descargas/index.html, videos en descargas/videos/; subir videos con publish_files en partes <64 MB y añadir el día a DIAS). Orden: 18, 17, 15, 19, 20, 21 dic descargados. Desde 21 dic la página tiene las 3 tandas del 14 dic (último atraso). Los días nuevos se agregan a la página cada mañana.
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14.zip · `empaquetar.py 2026-12-14 lote1 orcas-regalos caracol-zombi brazos-trasplante` (orcas, caracol zombi, brazos) — quitado de la página el 26 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-14, se pueden volver a subir)
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14-lote2.zip · `empaquetar.py 2026-12-14 lote2 continentes mar-dentro-tierra xolo-mictlan` (continentes, mar, xolo) — quitado de la página el 26 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-14, se pueden volver a subir)
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14-lote3.zip · `empaquetar.py 2026-12-14 lote3 hormigas-tejedoras everest-limite delfin-rosado` (hormigas, Everest, delfín rosado) — quitado de la página el 26 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-14, se pueden volver a subir)

- 2026-12-22 · entregas/2026-12-22/videos-2026-12-22-lote1.zip · `empaquetar.py 2026-12-22 lote1 cero-absoluto narval-diente pan-arroz` (cero absoluto, narval, pan o arroz) — quitado de la página el 29 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-22, se pueden volver a subir)
- 2026-12-23 · entregas/2026-12-23/videos-2026-12-23-lote1.zip · `empaquetar.py 2026-12-23 lote1 cangrejos-evolucion fuegos-azul ballena-carne` (cangrejos, fuegos azules, ballena) — quitado de la página el 30 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-23, se pueden volver a subir)
- 2026-12-24 · entregas/2026-12-24/videos-2026-12-24-lote1.zip · `empaquetar.py 2026-12-24 lote1 atun-nadar papel-doblar mineros-chile` (atún, papel doblado, los 33 mineros) — quitado de la página el 31 dic por falta de espacio (sin confirmar descarga; los originales siguen en entregas/2026-12-24, se pueden volver a subir)
- 2026-12-31 · entregas/2026-12-31/videos-2026-12-31-lote1.zip · `empaquetar.py 2026-12-31 lote1 cachalotes-parados libelula-cazadora bomba-aire` (cachalotes que duermen parados, la libélula cazadora, la bomba y el aire) — en la página de descargas (copias aligeradas); se volvió a subir el 31 dic porque no alcanzó a bajarlos
- 2026-12-31 · entregas/2026-12-31/videos-2026-12-31-lote2.zip · `empaquetar.py 2026-12-31 lote2 hormiga-sola diamante-martillo tele-encendida` (hormiga que se va sola, diamante y martillo, la tele encendida) — en la página de descargas (copias aligeradas); temas aprobados por Giuseppe el 31 dic
## Confirmados
- 2026-12-25 · entregas/2026-12-25/videos-2026-12-25-lote1.zip · `empaquetar.py 2026-12-25 lote1 calamar-volador rana-congelada amazonas-puentes` (calamar volador, rana congelada, Amazonas sin puentes) — descargado 31 dic (página de descargas)
- 2026-12-26 · entregas/2026-12-26/videos-2026-12-26-lote1.zip · `empaquetar.py 2026-12-26 lote1 hormiga-caida pinguino-pies ballena-gris` (hormiga que cae, pies del pingüino, ballena gris) — descargado 31 dic (página de descargas)
- 2026-12-27 · entregas/2026-12-27/videos-2026-12-27-lote1.zip · `empaquetar.py 2026-12-27 lote1 madera-derrite camaron-pistola salida-africa` (madera que no se derrite, camarón pistola, todos venimos de África) — descargado 31 dic (página de descargas)
- 2026-12-28 · entregas/2026-12-28/videos-2026-12-28-lote1.zip · `empaquetar.py 2026-12-28 lote1 pez-profundo tiburon-groenlandia cola-humana` (pez más profundo, tiburón de Groenlandia, la cola perdida) — descargado 31 dic (página de descargas)
- 2026-12-29 · entregas/2026-12-29/videos-2026-12-29-lote1.zip · `empaquetar.py 2026-12-29 lote1 ballena-azul-tamano pajaros-cables tiburon-blanco-nacer` (ballena azul, pájaros en los cables, nacimiento del tiburón blanco) — descargado 31 dic (página de descargas)
- 2026-12-30 · entregas/2026-12-30/videos-2026-12-30-lote1.zip · `empaquetar.py 2026-12-30 lote1 osos-pinguinos agua-fuego maiz-origen` (osos polares y pingüinos, el agua y el fuego, el origen del maíz) — descargado 31 dic (página de descargas)
- 2026-12-15 · entregas/2026-12-15/videos-2026-12-15-lote1.zip · `empaquetar.py 2026-12-15 lote1 trex-escapar titan-vivir hacerse-muerto` (T. rex, Titán, hacerse el muerto) — descargado 21 dic (página de descargas)
- 2026-12-19 · entregas/2026-12-19/videos-2026-12-19-lote1.zip · `empaquetar.py 2026-12-19 lote1 aguacate-hueso delfines-duermen pez-remo` (aguacate, delfines, pez remo) — descargado 21 dic (página de descargas)
- 2026-12-20 · entregas/2026-12-20/videos-2026-12-20-lote1.zip · `empaquetar.py 2026-12-20 lote1 mantis-golpe canas daga-meteorito` (camarón mantis, canas, daga de Tutankamón) — descargado 21 dic (página de descargas)
- 2026-12-21 · entregas/2026-12-21/videos-2026-12-21-lote1.zip · `empaquetar.py 2026-12-21 lote1 tiburon-blanco palomas-bebe cinco-humanos` (tiburón blanco, palomas bebé, cinco tipos de humanos) — descargado 21 dic (página de descargas)
- 2026-12-17 · entregas/2026-12-17/videos-2026-12-17-lote1.zip · `empaquetar.py 2026-12-17 lote1 orca-humanos kril cicada-3301` (orca, kril, Cicada 3301) — descargado 18 dic (página de descargas)
- 2026-12-18 · entregas/2026-12-18/videos-2026-12-18-lote1.zip · `empaquetar.py 2026-12-18 lote1 mamut-mastodonte flamencos-rosados bomba-luna` (mamut, flamencos, bomba en la Luna) — descargado 18 dic (página de descargas)
