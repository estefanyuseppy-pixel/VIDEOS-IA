#!/usr/bin/env python3
"""Arma un video vertical 9:16 a partir de proyectos/<carpeta>/guion.json.

Uso:  python3 scripts/hacer_video.py proyectos/2026-12-13-video-3 entregas/2026-12-13/video-3.mp4

Pasos:
 1. Voz: cada frase del guion se convierte en audio (edge-tts) y se guardan los
    tiempos de cada palabra para los subtítulos.
 2. Visuales: por cada escena usa imagenes/escena-N.(png|jpg|jpeg|webp) si existe;
    si no, crea una tarjeta provisional con el prompt de la escena.
 3. Montaje con ffmpeg: zoom suave por escena, subtítulos grandes palabra a palabra,
    gancho en pantalla los primeros segundos y aviso de recreación con IA.
"""
import asyncio
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import os

import certifi

# En la nube de Claude Code el tráfico pasa por un proxy con su propio certificado.
_CA_PROXY = "/root/.ccr/ca-bundle.crt"
if os.path.exists(_CA_PROXY):
    certifi.where = lambda: _CA_PROXY

import edge_tts  # noqa: E402
import edge_tts.communicate  # noqa: E402

edge_tts.communicate.certifi = certifi
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")

ANCHO, ALTO, FPS = 1080, 1920, 30
PAUSA = 0.18          # silencio entre frases (segundos)
COLA = 0.8            # segundos extra al final
PALABRAS_POR_SUB = 3  # palabras por subtítulo


def correr(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"Error en: {' '.join(map(str, cmd))[:300]}\n{r.stderr[-1500:]}")
    return r.stdout


def duracion(archivo):
    return float(correr(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                         "-of", "csv=p=0", str(archivo)]).strip())


async def voz_frase(texto, voz, velocidad, salida):
    com = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary", proxy=PROXY)
    palabras = []
    with open(salida, "wb") as f:
        async for trozo in com.stream():
            if trozo["type"] == "audio":
                f.write(trozo["data"])
            elif trozo["type"] == "WordBoundary":
                ini = trozo["offset"] / 1e7
                palabras.append({"texto": trozo["text"], "ini": ini,
                                 "fin": ini + trozo["duration"] / 1e7})
    return palabras


def tiempo_ass(s):
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def texto_ass(t):
    return t.replace("{", "(").replace("}", ")").replace("\n", "\\N")


def hacer_subtitulos(palabras, gancho, aviso, total, salida):
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ANCHO}
PlayResY: {ALTO}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,2,80,80,560,1
Style: Gancho,Inter,96,&H0000E5FF,&H0000E5FF,&H00000000,&HB4000000,-1,0,0,0,100,100,0,0,3,18,0,8,60,60,250,1
Style: Aviso,Inter,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,3,8,0,2,60,60,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = [f"Dialogue: 1,{tiempo_ass(0)},{tiempo_ass(2.6)},Gancho,,0,0,0,,{{\\fad(0,250)}}{texto_ass(gancho)}",
          f"Dialogue: 1,{tiempo_ass(0)},{tiempo_ass(3.5)},Aviso,,0,0,0,,{texto_ass(aviso)}"]
    # agrupar palabras: máximo N por subtítulo, cortar en signos de puntuación
    grupos, actual = [], []
    for p in palabras:
        actual.append(p)
        if len(actual) >= PALABRAS_POR_SUB or p.get("corte"):
            grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    for i, g in enumerate(grupos):
        ini = g[0]["ini"]
        fin = grupos[i + 1][0]["ini"] if i + 1 < len(grupos) else min(g[-1]["fin"] + 0.4, total)
        fin = min(fin, g[-1]["fin"] + 0.6)
        txt = " ".join(p["texto"] for p in g).upper()
        ev.append(f"Dialogue: 0,{tiempo_ass(ini)},{tiempo_ass(fin)},Sub,,0,0,0,,"
                  f"{{\\fscx85\\fscy85\\t(0,90,\\fscx100\\fscy100)}}{texto_ass(txt)}")
    Path(salida).write_text(cab + "\n".join(ev) + "\n", encoding="utf-8")


def tarjeta_provisional(n, prompt, salida):
    lineas = "\n".join(textwrap.wrap(prompt, 28))
    correr(["convert", "-size", f"{ANCHO}x{ALTO}", "gradient:#22303f-#07090d",
            "-font", "DejaVu-Sans-Bold", "-fill", "#5b6b7d", "-pointsize", "44",
            "-gravity", "north", "-annotate", "+0+420", f"ESCENA {n}",
            "-font", "DejaVu-Sans", "-fill", "#8fa1b5", "-pointsize", "46",
            "-gravity", "center", "-annotate", "+0-200", lineas,
            "-fill", "#4a5868", "-pointsize", "34", "-gravity", "south",
            "-annotate", "+0+300", "(imagen IA pendiente)", str(salida)])


def clip_escena(imagen, seg, i, salida):
    frames = max(1, round(seg * FPS))
    if i % 2 == 0:   # acercar
        z = "min(1+0.10*on/{f},1.10)".format(f=frames)
    else:            # alejar
        z = "max(1.10-0.10*on/{f},1.0)".format(f=frames)
    vf = (f"scale={ANCHO*2}:{ALTO*2}:force_original_aspect_ratio=increase,"
          f"crop={ANCHO*2}:{ALTO*2},"
          f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={ANCHO}x{ALTO}:fps={FPS},"
          "format=yuv420p")
    correr(["ffmpeg", "-y", "-v", "error", "-i", str(imagen), "-vf", vf,
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "18", str(salida)])


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    carpeta, salida = Path(sys.argv[1]), Path(sys.argv[2])
    g = json.loads((carpeta / "guion.json").read_text(encoding="utf-8"))
    tmp = carpeta / "_temp"
    tmp.mkdir(exist_ok=True)

    # 1. Voz, frase por frase
    print("1/4 Generando voz…")
    inicios, palabras, entradas, filtros = [], [], [], []
    t = 0.0
    for i, frase in enumerate(g["guion"]):
        mp3 = tmp / f"frase-{i}.mp3"
        pals = asyncio.run(voz_frase(frase, g["voz"], g.get("velocidad", "+0%"), mp3))
        d = duracion(mp3)
        inicios.append(t)
        cursor = 0
        for j, p in enumerate(pals):
            k = frase.find(p["texto"], cursor)
            if k >= 0:
                cursor = k + len(p["texto"])
            sig = frase[cursor:cursor + 2].strip()[:1]
            corte = j == len(pals) - 1 or sig in ",.:;?!…\"¿"
            palabras.append({**p, "ini": p["ini"] + t, "fin": p["fin"] + t, "corte": corte})
        entradas += ["-i", str(mp3)]
        filtros.append(f"[{i}:a]aresample=44100,apad=pad_dur={PAUSA}[a{i}]")
        t += d + PAUSA
    total = t + COLA
    n = len(g["guion"])
    voz = tmp / "voz.m4a"
    correr(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex",
            ";".join(filtros) + ";" + "".join(f"[a{i}]" for i in range(n)) +
            f"concat=n={n}:v=0:a=1,apad=pad_dur={COLA},loudnorm=I=-14:TP=-1.5[out]",
            "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(voz)])

    # 2. Subtítulos
    print("2/4 Creando subtítulos…")
    subs = tmp / "subs.ass"
    hacer_subtitulos(palabras, g["gancho_pantalla"], g["aviso_ia"], total, subs)

    # 3. Escenas
    print("3/4 Armando escenas…")
    escenas = g["escenas"]
    lista = tmp / "lista.txt"
    with open(lista, "w") as L:
        for k, esc in enumerate(escenas):
            ini = 0.0 if k == 0 else inicios[esc["frases"][0]]
            fin = inicios[escenas[k + 1]["frases"][0]] if k + 1 < len(escenas) else total
            img = next((p for ext in ("png", "jpg", "jpeg", "webp")
                        if (p := carpeta / "imagenes" / f"escena-{k+1}.{ext}").exists()), None)
            if img is None:
                img = tmp / f"provisional-{k+1}.png"
                tarjeta_provisional(k + 1, esc["prompt"], img)
                print(f"   escena {k+1}: sin imagen, uso tarjeta provisional")
            else:
                print(f"   escena {k+1}: {img.name}")
            clip = tmp / f"escena-{k+1}.mp4"
            clip_escena(img, fin - ini, k, clip)
            L.write(f"file '{clip.resolve()}'\n")

    # 4. Montaje final
    print("4/4 Montaje final…")
    salida.parent.mkdir(parents=True, exist_ok=True)
    correr(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
            "-i", str(voz), "-vf", f"ass={subs},fade=t=in:d=0.3,fade=t=out:st={total-0.5:.2f}:d=0.5",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(salida)])
    print(f"Listo: {salida}  ({duracion(salida):.1f} s)")


if __name__ == "__main__":
    main()
