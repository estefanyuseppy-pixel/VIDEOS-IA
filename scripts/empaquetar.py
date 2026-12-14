#!/usr/bin/env python3
"""Arma el zip del día para el celular.

Uso: python3 scripts/empaquetar.py AAAA-MM-DD [nombre-lote tema1 tema2 ...]
  (opcional: solo esos temas, en un zip videos-AAAA-MM-DD-<nombre-lote>.zip)
Busca proyectos/AAAA-MM-DD-*/video-*.json y sus videos ya exportados en
entregas/AAAA-MM-DD/<tema>-video-N.mp4 (+ -portada.png). Crea:
  entregas/AAAA-MM-DD/videos-AAAA-MM-DD.zip con:
    NN-<tema>-vN.mp4, NN-<tema>-vN-portada.png, guiones.txt, descripciones-tiktok.txt
"""
import sys
import zipfile
from pathlib import Path
import json

RAIZ = Path(__file__).resolve().parent.parent


def main():
    fecha = sys.argv[1]
    ent = RAIZ / "entregas" / fecha
    lote, temas = (sys.argv[2], set(sys.argv[3:])) if len(sys.argv) > 2 else (None, None)
    zpath = ent / (f"videos-{fecha}-{lote}.zip" if lote else f"videos-{fecha}.zip")
    guiones, descr, n, faltan = [], [], 0, []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as z:
        for carpeta in sorted((RAIZ / "proyectos").glob(f"{fecha}-*")):
            tema = carpeta.name[len(fecha) + 1:]
            if temas and tema not in temas:
                continue
            for js in sorted(carpeta.glob("video-*.json")):
                g = json.loads(js.read_text(encoding="utf-8"))
                mp4 = ent / f"{tema}-{js.stem}.mp4"
                if not mp4.exists():
                    faltan.append(mp4.name)
                    continue
                n += 1
                base = f"{n:02d}-{tema}-v{js.stem.split('-')[-1]}"
                z.write(mp4, base + ".mp4")
                por = mp4.with_name(mp4.stem + "-portada.png")
                if por.exists():
                    z.write(por, base + "-portada.png")
                guiones.append(f"{'=' * 50}\nVIDEO {n} — {g['titulo']}\nArchivo: {base}.mp4\n{'-' * 50}\n" +
                               "\n".join(g["guion"]) + "\n")
                descr.append(f"{'=' * 50}\nVIDEO {n} — {g['titulo']}\nArchivo: {base}.mp4 · Portada: {base}-portada.png\n"
                             f"{'-' * 50}\n{g.get('descripcion_tiktok', '')}\n{g.get('hashtags', '')}\n")
        aviso = "Al publicar: activa \"Contenido generado por IA\" y usa la portada de cada video.\n\n"
        z.writestr("guiones.txt", f"GUIONES — {fecha}\n\n" + "\n".join(guiones))
        z.writestr("descripciones-tiktok.txt", f"DESCRIPCIONES TIKTOK — {fecha}\n{aviso}" + "\n".join(descr))
    print(f"{n} videos en {zpath} ({zpath.stat().st_size / 1e6:.0f} MB)")
    if faltan:
        print("Faltan videos:", ", ".join(faltan))


if __name__ == "__main__":
    main()
