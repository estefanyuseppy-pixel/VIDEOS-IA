# Zips enviados que Giuseppe todavía NO confirmó haber descargado

Regla (pedida por Giuseppe el 15 dic 2026): Claude no puede ver si un archivo se descargó.
Por eso cada zip queda aquí como "pendiente" hasta que Giuseppe escriba que ya lo bajó
(por ejemplo "descargado", "ya lo tengo" o "listo"). Mientras esté pendiente:
- en cada respuesta y en cada tarea diaria, avisarle y volver a enviarlo con SendUserFile;
- si el zip ya no está en el contenedor (se borra al reiniciarse), rehacerlo con
  `python3 scripts/empaquetar.py ...`; si faltan los videos, volver a exportarlos o avisarle.
Cuando confirme, pasar la línea a "Confirmados".

## Pendientes
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14.zip · `empaquetar.py 2026-12-14 lote1 orcas-regalos caracol-zombi brazos-trasplante` (orcas, caracol zombi, brazos)
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14-lote2.zip · `empaquetar.py 2026-12-14 lote2 continentes mar-dentro-tierra xolo-mictlan` (continentes, mar, xolo)
- 2026-12-14 · entregas/2026-12-14/videos-2026-12-14-lote3.zip · `empaquetar.py 2026-12-14 lote3 hormigas-tejedoras everest-limite delfin-rosado` (hormigas, Everest, delfín rosado)

## Confirmados
