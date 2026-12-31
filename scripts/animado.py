#!/usr/bin/env python3
"""Video explicativo animado (infografía 2D) a partir de un guion JSON.

Uso: python3 scripts/animado.py proyectos/<carpeta>/<guion>.json <salida.mp4>

Todo se dibuja con código (sin clips de terceros): fondos con textura de puntos,
personajes simples, contadores, cuadrículas y textos animados. Luego se mezcla
voz + música + efectos de sonido generados aquí mismo.
"""
import json
import math
import random
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import voz  # noqa: E402

W, H, FPS = 1080, 1920, 30
SR = 44100
FUENTE = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FUENTE_MED = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


@lru_cache(maxsize=256)
def fuente(tam, media=False):
    return ImageFont.truetype(FUENTE_MED if media else FUENTE, max(8, int(tam)))


def hx(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


# ---------------------------------------------------------------- animación
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = clamp(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def pop(t, ini, d=0.35):
    return ease_back((t - ini) / d) if t > ini else 0.0


def lerp(a, b, x):
    return a + (b - a) * x


# ---------------------------------------------------------------- fondos
@lru_cache(maxsize=16)
def fondo(c1, c2, puntos=True):
    a, b = np.array(hx(c1)[:3], float), np.array(hx(c2)[:3], float)
    y = np.linspace(0, 1, H)[:, None, None]
    arr = (a * (1 - y) + b * y).repeat(W, axis=1)
    if puntos:  # textura de semitono, más densa abajo
        yy, xx = np.mgrid[0:H, 0:W]
        celda = 14
        cx, cy = (xx % celda) - celda / 2, (yy % celda) - celda / 2
        rad = 1.2 + 2.6 * (yy / H)
        mask = (cx ** 2 + cy ** 2) < rad ** 2
        arr[mask] = arr[mask] * 0.82
    return Image.fromarray(arr.astype(np.uint8), "RGB")


# ---------------------------------------------------------------- dibujos
def texto_centrado(d, x, y, txt, tam, color, media=False, borde=0, color_borde="#000000", ancho_max=960):
    f = fuente(tam, media)
    while d.textlength(txt, font=f) > ancho_max and f.size > 20:
        f = fuente(f.size - 6, media)
    d.text((x, y), txt, font=f, fill=hx(color), anchor="mm",
           stroke_width=borde, stroke_fill=hx(color_borde))


def bacteria(d, cx, cy, s, t, color="#7ed957", fase=0.0, boca=False):
    if s <= 0.02:
        return
    bob = math.sin(t * 6 + fase) * 6 * s
    cy = cy + bob
    w, h = 170 * s, 92 * s
    for i in range(7):  # cilios
        ang = math.pi + (i - 3) * 0.22
        x0 = cx - w / 2 + 6 * s
        y0 = cy + (i - 3) * 11 * s
        ondula = math.sin(t * 12 + i + fase) * 10 * s
        d.line([(x0, y0), (x0 - 38 * s + ondula, y0 + math.sin(ang) * 8 * s)],
               fill=hx("#1b1b1b"), width=max(2, int(5 * s)))
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=h / 2,
                        fill=hx(color), outline=hx("#1b1b1b"), width=max(2, int(6 * s)))
    for k in range(5):  # manchas
        px = cx - w * 0.25 + k * w * 0.13
        py = cy + (8 if k % 2 else -14) * s
        d.ellipse([px - 6 * s, py - 6 * s, px + 6 * s, py + 6 * s], fill=hx("#000000", 40))
    parpadeo = 0.15 if (int(t * 10 + fase * 3) % 37 == 0) else 1.0
    for ex in (0.18, 0.36):
        x = cx + w * ex
        r = 16 * s
        d.ellipse([x - r, cy - 18 * s - r * parpadeo, x + r, cy - 18 * s + r * parpadeo],
                  fill=hx("#ffffff"), outline=hx("#1b1b1b"), width=max(1, int(3 * s)))
        d.ellipse([x - 7 * s + 3 * s, cy - 18 * s - 7 * s * parpadeo, x + 7 * s + 3 * s,
                   cy - 18 * s + 7 * s * parpadeo], fill=hx("#1b1b1b"))
    if boca:
        abre = (math.sin(t * 14 + fase) + 1) / 2
        x, y = cx + w * 0.3, cy + 16 * s
        d.ellipse([x - 16 * s, y - 6 * s - 10 * s * abre, x + 16 * s, y + 6 * s + 10 * s * abre],
                  fill=hx("#3a0d0d"), outline=hx("#1b1b1b"), width=max(1, int(3 * s)))


def botella(d, cx, cy, s, comida=0.0, color="#5aa9ff"):
    if s <= 0.02:
        return
    w, h = 230 * s, 520 * s
    top = cy - h / 2
    d.rounded_rectangle([cx - 34 * s, top - 70 * s, cx + 34 * s, top - 30 * s], 8 * s, fill=hx("#e8e8e8"),
                        outline=hx("#1b1b1b"), width=max(2, int(5 * s)))
    d.rectangle([cx - 44 * s, top - 34 * s, cx + 44 * s, top + 10 * s], fill=hx(color, 200),
                outline=hx("#1b1b1b"), width=max(2, int(5 * s)))
    d.rounded_rectangle([cx - w / 2, top, cx + w / 2, cy + h / 2], 60 * s, fill=hx(color, 170),
                        outline=hx("#1b1b1b"), width=max(2, int(6 * s)))
    d.rectangle([cx - w / 2 + 4 * s, cy - 40 * s, cx + w / 2 - 4 * s, cy + 50 * s], fill=hx("#ffffff", 220))
    d.line([(cx - w / 2 + 40 * s, top + 40 * s), (cx - w / 2 + 40 * s, cy - 60 * s)],
           fill=hx("#ffffff", 150), width=max(2, int(12 * s)))
    if comida > 0:  # mordidas
        rnd = random.Random(7)
        for _ in range(int(comida * 16)):
            x = cx + rnd.uniform(-w / 2, w / 2)
            y = rnd.uniform(top, cy + h / 2)
            r = rnd.uniform(18, 40) * s
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#111111"))


def cuadricula(d, cx, cy, n, cols, llenos, tam, t0, t, color_on, color_off="#3b4360", hueco=8):
    filas = math.ceil(n / cols)
    ancho = cols * tam + (cols - 1) * hueco
    alto = filas * tam + (filas - 1) * hueco
    x0, y0 = cx - ancho / 2, cy - alto / 2
    for i in range(n):
        f, c = divmod(i, cols)
        x, y = x0 + c * (tam + hueco), y0 + f * (tam + hueco)
        aparece = clamp((t - t0 - i * 0.004) / 0.2)
        if aparece <= 0:
            continue
        r = tam / 2 * aparece
        on = i < llenos and t > t0 + 0.8 + i * 0.04
        col = color_on if on else color_off
        d.ellipse([x + tam / 2 - r, y + tam / 2 - r, x + tam / 2 + r, y + tam / 2 + r], fill=hx(col))


def etiqueta(d, x, y, txt, s=1.0, fondo_c="#f2efe6", texto_c="#111111", tam=44, sub=None):
    if s <= 0.02:
        return
    f = fuente(tam * s)
    bw = d.textlength(txt, font=f) + 50 * s
    bh = (tam + 34) * s + (30 * s if sub else 0)
    d.rectangle([x - bw / 2 + 8 * s, y - bh / 2 + 8 * s, x + bw / 2 + 8 * s, y + bh / 2 + 8 * s], fill=hx("#000000", 120))
    d.rectangle([x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2], fill=hx(fondo_c), outline=hx("#1b1b1b"), width=3)
    d.text((x, y - (14 * s if sub else 0)), txt, font=f, fill=hx(texto_c), anchor="mm")
    if sub:
        d.text((x, y + 24 * s), sub, font=fuente(24 * s, True), fill=hx("#555555"), anchor="mm")


def tijeras(d, cx, cy, s, abre, color="#c8f53b"):
    for sgn in (1, -1):
        ang = sgn * (0.08 + 0.45 * abre)
        L = 170 * s
        x2, y2 = cx + math.cos(ang) * L, cy + math.sin(ang) * L
        d.line([(cx, cy), (x2, y2)], fill=hx(color), width=int(16 * s))
        xh, yh = cx - math.cos(-ang) * 70 * s, cy - math.sin(-ang) * 70 * s
        d.line([(cx, cy), (xh, yh)], fill=hx(color), width=int(12 * s))
        d.ellipse([xh - 26 * s, yh - 26 * s, xh + 26 * s, yh + 26 * s], outline=hx(color), width=int(10 * s))
    d.ellipse([cx - 10 * s, cy - 10 * s, cx + 10 * s, cy + 10 * s], fill=hx("#1b1b1b"))


def cadena(d, x0, y, n, r, t, corte_t, color="#5aa9ff"):
    for i in range(n):
        sep = 0
        if t > corte_t:
            sep = ease_out((t - corte_t) / 0.6) * (i - n / 2) * 14
        x = x0 + i * (2 * r + 4) + sep
        dy = math.sin(t * 3 + i * 0.6) * 4
        d.ellipse([x - r, y - r + dy, x + r, y + r + dy], fill=hx(color), outline=hx("#1b1b1b"), width=3)
        if i < n - 1 and t <= corte_t:
            d.line([(x + r, y + dy), (x + r + 4, y)], fill=hx("#1b1b1b"), width=4)


def fabrica(d, cx, base, s):
    d.rectangle([cx - 300 * s, base - 260 * s, cx + 300 * s, base], fill=hx("#d8d2c4"), outline=hx("#1b1b1b"), width=5)
    for i in range(4):
        x = cx - 300 * s + i * 150 * s
        d.polygon([(x, base - 260 * s), (x + 150 * s, base - 260 * s), (x + 150 * s, base - 340 * s)],
                  fill=hx("#bfb6a3"), outline=hx("#1b1b1b"))
    d.rectangle([cx + 180 * s, base - 520 * s, cx + 240 * s, base - 260 * s], fill=hx("#9c9284"), outline=hx("#1b1b1b"), width=5)
    for i in range(5):
        x = cx - 250 * s + i * 100 * s
        d.rectangle([x, base - 180 * s, x + 60 * s, base - 120 * s], fill=hx("#ffd65a"), outline=hx("#1b1b1b"), width=3)


def globo(d, cx, cy, r, t):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#2b6fff"), outline=hx("#1b1b1b"), width=6)
    rnd = random.Random(3)
    for _ in range(6):
        ax = rnd.uniform(-0.6, 0.6) * r + math.sin(t * 0.5) * 30
        ay = rnd.uniform(-0.6, 0.6) * r
        pts = []
        for k in range(9):
            a = k / 9 * 2 * math.pi
            rr = rnd.uniform(0.12, 0.25) * r
            pts.append((cx + ax + math.cos(a) * rr, cy + ay + math.sin(a) * rr))
        d.polygon(pts, fill=hx("#6fd36b"))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=hx("#1b1b1b"), width=6)


def barra(d, cx, y, ancho, prog, color, etiqueta_txt):
    d.rounded_rectangle([cx - ancho / 2, y - 30, cx + ancho / 2, y + 30], 30, fill=hx("#2a2f45"), outline=hx("#1b1b1b"), width=4)
    if prog > 0.01:
        d.rounded_rectangle([cx - ancho / 2 + 6, y - 24, cx - ancho / 2 + 6 + (ancho - 12) * prog, y + 24], 24, fill=hx(color))
    d.text((cx, y + 80), etiqueta_txt, font=fuente(40, True), fill=hx("#e8e8e8"), anchor="mm")


def burbuja(d, cx, cy, s, txt, color="#ffffff"):
    if s <= 0.02:
        return
    w, h = 520 * s, 200 * s
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 50 * s, fill=hx(color), outline=hx("#1b1b1b"), width=6)
    d.polygon([(cx - 120 * s, cy + h / 2 - 4), (cx - 180 * s, cy + h / 2 + 70 * s), (cx - 40 * s, cy + h / 2 - 4)],
              fill=hx(color), outline=hx("#1b1b1b"))
    d.rectangle([cx - 118 * s, cy + h / 2 - 8, cx - 44 * s, cy + h / 2 + 2], fill=hx(color))
    d.text((cx, cy), txt, font=fuente(64 * s), fill=hx("#111111"), anchor="mm")


# ---------------------------------------------------------------- escenas
def esc_botella_bacterias(d, t, dur, P, a):
    botella(d, W / 2, 1150, pop(t, 0.05), comida=clamp((t - 0.6) / max(dur - 0.6, 0.1)) * a.get("comer", 1))
    rnd = random.Random(5)
    for i in range(a.get("n", 7)):
        ang = rnd.uniform(0, 2 * math.pi)
        rad = rnd.uniform(220, 330)
        x = W / 2 + math.cos(ang + t * 0.4) * rad
        y = 1150 + math.sin(ang + t * 0.4) * rad * 1.1
        bacteria(d, x, y, 0.75 * pop(t, 0.3 + i * 0.12), t, P["bacteria"], fase=i, boca=True)


def esc_contador(d, t, dur, P, a):
    k = ease_out((t - 0.2) / max(0.4, min(1.6, dur * 0.6)))
    val = a["desde"] + (a["hasta"] - a["desde"]) * k
    txt = a.get("prefijo", "") + f"{int(round(val)):,}".replace(",", ".") + a.get("sufijo", "")
    s = pop(t, 0.05)
    if a.get("lluvia"):
        rnd = random.Random(11)
        for i in range(26):
            x = rnd.uniform(80, W - 80)
            v = rnd.uniform(500, 900)
            y = ((t * v + rnd.uniform(0, 1600)) % 1900) - 100
            botella(d, x, y + 300, 0.18, color=P["plastico"])
    texto_centrado(d, W / 2, 900, txt, 210 * max(s, 0.01), P["dato"], borde=10, color_borde="#0b0b0b")
    texto_centrado(d, W / 2, 1050, a["unidad"], 46 * max(s, 0.01), "#ffffff", media=True, borde=5, color_borde="#0b0b0b")
    if a.get("balanza"):
        cx, cy = W / 2, 1420
        incl = math.sin(clamp(t / 1.2) * math.pi / 2) * 0.12
        d.line([(cx, cy), (cx, cy + 260)], fill=hx("#bfbfbf"), width=14)
        x1, y1 = cx - 300, cy + math.sin(-incl) * -300
        x2, y2 = cx + 300, cy + math.sin(incl) * -300
        d.line([(x1, y1), (x2, y2)], fill=hx("#bfbfbf"), width=12)
        for x, y in ((x1, y1), (x2, y2)):
            d.line([(x, y), (x - 80, y + 120)], fill=hx("#9a9a9a"), width=4)
            d.line([(x, y), (x + 80, y + 120)], fill=hx("#9a9a9a"), width=4)
            d.chord([x - 110, y + 70, x + 110, y + 170], 0, 180, fill=hx("#9a9a9a"))
        for j in range(5):
            botella(d, x2 - 60 + j * 30, y2 + 60 - j * 8, 0.12, color=P["plastico"])
        texto_centrado(d, x1, y1 + 50, "?", 90, "#ffffff")


def esc_cuadricula(d, t, dur, P, a):
    cuadricula(d, W / 2, 1150, a["n"], a["cols"], a["llenos"], a.get("tam", 62), 0.1, t, P["dato"])
    if t > 0.9:
        texto_centrado(d, W / 2, 1150 + a.get("y_texto", 470), a["texto"], 58 * pop(t, 0.9), P["dato"])


def esc_lugar(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    fabrica(d, W / 2, 1450, s if s > 0 else 0.001)
    for i in range(10):
        x = W / 2 - 330 + i * 70
        botella(d, x, 1520 + math.sin(i) * 10, 0.14 * pop(t, 0.4 + i * 0.05), color=P["plastico"])
    etiqueta(d, W / 2, 820, a["lugar"], pop(t, 0.5), sub=a.get("sub"))


def esc_muestras(d, t, dur, P, a):
    n, cols = a["n"], a.get("cols", 18)
    k = ease_out((t - 0.1) / max(0.5, dur * 0.7))
    visibles = int(n * k)
    filas = math.ceil(n / cols)
    tam, hueco = a.get("tam", 38), 8
    x0 = W / 2 - (cols * tam + (cols - 1) * hueco) / 2
    y0 = 1150 - (filas * (tam + 14) + (filas - 1) * hueco) / 2
    for i in range(visibles):
        f, c = divmod(i, cols)
        x, y = x0 + c * (tam + hueco), y0 + f * (tam + 14 + hueco)
        d.rectangle([x, y + 10, x + tam, y + tam + 14], fill=hx("#5b4a3a"), outline=hx("#1b1b1b"), width=2)
        d.rectangle([x - 2, y, x + tam + 2, y + 12], fill=hx("#9aa0b8"), outline=hx("#1b1b1b"), width=2)
    if visibles >= n and a.get("resaltar") is not None:
        i = a["resaltar"]
        f, c = divmod(i, cols)
        x, y = x0 + c * (tam + hueco), y0 + f * (tam + 14 + hueco)
        pul = 1 + 0.1 * math.sin(t * 10)
        r = 40 * pul
        d.rectangle([x + tam / 2 - r, y + 24 - r, x + tam / 2 + r, y + 24 + r], outline=hx(P["dato"]), width=6)
    etiqueta(d, W / 2, 560, f"{visibles} MUESTRAS", pop(t, 0.1), fondo_c="#111522", texto_c=P["dato"], tam=46)


def esc_revelar(d, t, dur, P, a):
    s = pop(t, 0.1, 0.6)
    r = 360 * s
    if r > 5:
        d.ellipse([W / 2 - r, 1100 - r, W / 2 + r, 1100 + r], fill=hx("#ffffff", 30), outline=hx(P["dato"]), width=8)
    bacteria(d, W / 2 - 20, 1100, 2.0 * s, t, P["bacteria"], boca=True)
    etiqueta(d, W / 2, a.get("y_etiqueta", 1560), a["nombre"], pop(t, 0.8), sub=a.get("sub"), tam=50)


def esc_tijeras(d, t, dur, P, a):
    corte = a.get("corte", 1.0)
    cadena(d, 140, 1250, 13, 30, t, corte, P["plastico"])
    abre = abs(math.sin(t * 5)) if t < corte + 0.3 else 0.5
    tijeras(d, W / 2 - 40 + math.sin(t) * 40, 1120, pop(t, 0.1), abre, P["dato"])
    if a.get("come"):
        bacteria(d, lerp(-150, W / 2 + 120, ease_out((t - corte - 0.4) / 1.2)), 1480, 1.0, t, P["bacteria"], boca=True)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 760, a["etiqueta"], pop(t, 0.3), tam=40)


def esc_tiempo(d, t, dur, P, a):
    prog = ease_out((t - 0.3) / max(0.3, dur * a.get("vel", 0.8)))
    texto_centrado(d, W / 2, 900, a["grande"], 170 * max(pop(t, 0.05), 0.01), a.get("color", P["dato"]))
    barra(d, W / 2, 1200, 780, prog * a.get("hasta", 1.0), a.get("color", P["dato"]), a["etiqueta"])
    if a.get("bacteria"):
        bacteria(d, W / 2 - 390 + 780 * prog * a.get("hasta", 1.0), 1340, 0.6, t, P["bacteria"], boca=True)


def esc_globo(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    globo(d, W / 2, 1120, 330 * max(s, 0.01), t)
    rnd = random.Random(9)
    for i in range(a.get("n", 6)):
        ang = i / 6 * 2 * math.pi + t * 0.5
        bacteria(d, W / 2 + math.cos(ang) * 420, 1120 + math.sin(ang) * 420, 0.55 * pop(t, 0.6 + i * 0.1), t,
                 P["bacteria"], fase=rnd.random() * 6)


def esc_cta(d, t, dur, P, a):
    burbuja(d, W / 2, 1050, pop(t, 0.1), a["texto"])
    if a.get("personaje") == "calamar":
        calamar(d, W / 2 + 250, 1250, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "orca":
        orca(d, W / 2 + 80, 1420, 0.6 * pop(t, 0.4), t, mira=-1, presa="pez")
    elif a.get("personaje") == "caracol":
        caracol(d, W / 2 + 120, 1420, 0.8 * pop(t, 0.4), t)
    elif a.get("personaje") == "xolo":
        xolo(d, W / 2 + 60, 1480, 0.6 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "mesosaurio":
        mesosaurio(d, W / 2 + 100, 1450, 1.2 * pop(t, 0.4), t)
    elif a.get("personaje") == "gota":
        r = 90 * pop(t, 0.4)
        if r > 2:
            d.ellipse([W / 2 + 200 - r, 1450 - r, W / 2 + 200 + r, 1450 + r], fill=hx("#7fd3ff"), outline=hx("#111111"), width=5)
    elif a.get("personaje") == "hormiga":
        hormiga(d, W / 2 + 180, 1450, 1.4 * pop(t, 0.4), t, larva=True)
    elif a.get("personaje") == "montana":
        montana(d, W / 2 + 150, 1650, 420 * pop(t, 0.4), 520, "#8a7a6a")
    elif a.get("personaje") == "delfin":
        delfin(d, W / 2 + 60, 1450, 0.8 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "trex":
        trex(d, W / 2 + 40, 1650, 0.8 * pop(t, 0.4), t, mira=-1, paso=False, boca=0.5 + 0.5 * math.sin(t * 3))
    elif a.get("personaje") == "titan":
        luna_titan(d, W / 2 + 220, 1450, 150 * pop(t, 0.4))
    elif a.get("personaje") == "zarigueya":
        zarigueya(d, W / 2 + 60, 1450, 1.1 * pop(t, 0.4), t, muerta=1.0, mira=-1)
    elif a.get("personaje") == "krill":
        krill(d, W / 2 + 120, 1450, 1.4 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "cigarra":
        cigarra(d, W / 2 + 200, 1380, 0.9 * pop(t, 0.4))
    elif a.get("personaje") == "mantis":
        mantis(d, W / 2 + 60, 1600, 0.6 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "cana":
        cabeza_pelo(d, W / 2 + 140, 1560, 0.8 * pop(t, 0.4), 0.6, t)
    elif a.get("personaje") == "daga":
        daga(d, W / 2 + 150, 1620, 0.8 * pop(t, 0.4))
    elif a.get("personaje") == "aguacate":
        aguacate(d, W / 2 + 160, 1600, 0.8 * pop(t, 0.4), t)
    elif a.get("personaje") == "delfin_gris":
        delfin(d, W / 2 + 120, 1620, 0.7 * pop(t, 0.4), t, mira=-1, color="#8fa6bd")
    elif a.get("personaje") == "pez_remo":
        pez_remo(d, 200, 1450, 760 * pop(t, 0.4), t, 0.6)
    elif a.get("personaje") == "mamut":
        proboscideo(d, W / 2 + 120, 1650, 0.7 * pop(t, 0.4), t, "mamut", mira=-1)
    elif a.get("personaje") == "flamenco":
        flamenco(d, W / 2 + 120, 1800, 0.6 * pop(t, 0.4), t, pata_arriba=True)
    elif a.get("personaje") == "luna":
        luna(d, W / 2 + 200, 1450, 150 * pop(t, 0.4))
    elif a.get("personaje") == "tiburon":
        tiburon(d, W / 2 + 150, 1500, 0.55 * pop(t, 0.4), t)
    elif a.get("personaje") == "paloma":
        paloma(d, W / 2 + 200, 1400, 0.8 * pop(t, 0.4), t, mira=-1, picotea=True)
    elif a.get("personaje") == "neandertal":
        humano(d, W / 2 + 300, 1520, 0.95 * pop(t, 0.4), "neandertal")
    elif a.get("personaje") == "narval":
        narval(d, W / 2 - 60, 1420, 0.5 * pop(t, 0.4), t)
    elif a.get("personaje") == "copo":
        r = 90 * pop(t, 0.4)
        for k in range(3):
            ang = k * math.pi / 3
            d.line([(W / 2 + 200 - math.cos(ang) * r, 1420 - math.sin(ang) * r), (W / 2 + 200 + math.cos(ang) * r, 1420 + math.sin(ang) * r)], fill=hx("#dff3ff"), width=10)
    elif a.get("personaje") == "pan_arroz":
        pan(d, W / 2 - 60, 1420, 0.55 * pop(t, 0.4))
        plato_arroz(d, W / 2 + 230, 1420, 0.55 * pop(t, 0.5))
    elif a.get("personaje") == "cangrejo":
        crustaceo(d, W / 2 + 200, 1450, 0.6 * pop(t, 0.4), t, forma=1.0)
    elif a.get("personaje") == "cohete":
        estallido(d, W / 2 + 200, 1420, 160 * pop(t, 0.4), "#3d7bff", (t * 0.6) % 1)
    elif a.get("personaje") == "ballena":
        ballena_azul(d, W / 2 + 60, 1450, 0.45 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "atun":
        atun(d, W / 2 + 150, 1460, 0.55 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "papel":
        d.rectangle([W / 2 + 120, 1360, W / 2 + 340, 1520], fill=hx("#f6f3ea"), outline=hx("#111111"), width=4)
        d.polygon([(W / 2 + 120, 1360), (W / 2 + 230, 1440), (W / 2 + 340, 1360)], outline=hx("#9a9a9a"))
    elif a.get("personaje") == "minero":
        figura(d, W / 2 + 230, 1520, 0.9 * pop(t, 0.4), brazos=1.0, color="#ff8a1a")
        d.chord([W / 2 + 180, 1240, W / 2 + 280, 1330], 180, 360, fill=hx("#ffd23d"), outline=hx("#111111"))
    elif a.get("personaje") == "calamar":
        calamar(d, W / 2 + 180, 1460, 0.6 * pop(t, 0.4), t, ang=math.pi - 0.4, abierto=0.8)
    elif a.get("personaje") == "rana":
        rana(d, W / 2 + 200, 1450, 0.8 * pop(t, 0.4), t, salta=True)
    elif a.get("personaje") == "bote":
        x, y = W / 2 + 200, 1460
        d.polygon([(x - 120, y - 20), (x + 120, y - 20), (x + 80, y + 30), (x - 80, y + 30)], fill=hx("#f2efe6"), outline=hx("#111111"))
        d.rectangle([x - 40, y - 75, x + 40, y - 20], fill=hx("#3f6bff"), outline=hx("#111111"))
    elif a.get("personaje") == "hormiga":
        hormiga(d, W / 2 + 200, 1450, 0.7 * pop(t, 0.4), t)
    elif a.get("personaje") == "pinguino":
        pinguino(d, W / 2 + 220, 1560, 0.6 * pop(t, 0.4), t)
    elif a.get("personaje") == "ballena_gris":
        ballena_azul(d, W / 2 + 60, 1450, 0.45 * pop(t, 0.4), t, mira=-1, color="#7b8794", manchas=True)
    elif a.get("personaje") == "tronco":
        tronco(d, W / 2 + 120, 1460, 0.5 * pop(t, 0.4))
    elif a.get("personaje") == "camaron":
        camaron(d, W / 2 + 60, 1460, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "pez_caracol":
        pez_caracol(d, W / 2 + 120, 1450, 0.6 * pop(t, 0.4), t)
    elif a.get("personaje") == "tiburon_g":
        tiburon(d, W / 2 + 80, 1460, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "mono":
        mono(d, W / 2 + 200, 1600, 0.55 * pop(t, 0.4), t)
    elif a.get("personaje") == "ballena_az":
        ballena_azul(d, W / 2 + 60, 1450, 0.45 * pop(t, 0.4), t, mira=-1)
    elif a.get("personaje") == "pajaro":
        pajaro(d, W / 2 + 160, 1450, 0.7 * pop(t, 0.4), t)
    elif a.get("personaje") == "tiburon_b":
        tiburon_blanco(d, W / 2 + 120, 1460, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "oso_polar":
        oso_polar(d, W / 2 + 120, 1600, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "gota":
        d.polygon([(W / 2 + 200, 1300), (W / 2 + 130, 1450), (W / 2 + 270, 1450)], fill=hx("#3fa9ff"))
        d.ellipse([W / 2 + 125, 1380, W / 2 + 275, 1530], fill=hx("#3fa9ff"), outline=hx("#111111"), width=4)
    elif a.get("personaje") == "mazorca":
        mazorca(d, W / 2 + 200, 1430, 0.5 * pop(t, 0.4))
    elif a.get("personaje") == "cachalote_v":
        cachalote_vertical(d, W / 2 + 220, 1430, 0.35 * pop(t, 0.4), t)
    elif a.get("personaje") == "libelula":
        libelula(d, W / 2 + 200, 1450, 0.45 * pop(t, 0.4), t)
    elif a.get("personaje") == "hormiga_sola":
        hormiga(d, W / 2 + 200, 1450, 0.7 * pop(t, 0.4), t, ang=0.0)
    elif a.get("personaje") == "diamante":
        diamante(d, W / 2 + 200, 1420, 0.6 * pop(t, 0.4))
    elif a.get("personaje") == "tele":
        televisor(d, W / 2 + 200, 1420, 0.5 * pop(t, 0.4), t)
    elif a.get("personaje") == "persona":
        figura(d, W / 2 + 230, 1560, 1.3 * pop(t, 0.4), brazos=1.0, abrazo=0.5 + 0.5 * math.sin(t * 3))
    else:
        bacteria(d, W / 2 + 230, 1380, 1.1 * pop(t, 0.4), t, P["bacteria"], boca=True)


def esc_numero(d, t, dur, P, a):
    s = pop(t, 0.0, 0.4)
    texto_centrado(d, W / 2, 960, a["n"], 520 * max(s, 0.01), a.get("color", P["dato"]), borde=12, color_borde="#111111")
    if a.get("sub"):
        etiqueta(d, W / 2, a.get("y_sub", 1330), a["sub"], pop(t, 0.35), tam=50)


# ---------------------------------------------------------------- escenas: memoria
def persona(d, cx, base, s, color="#3f6bff", piel="#e9b88a", toga=False):
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    d.rectangle([cx - 26 * s, base - 90 * s, cx - 6 * s, base], fill=hx("#2b2b2b"), outline=hx("#111111"), width=lw)
    d.rectangle([cx + 6 * s, base - 90 * s, cx + 26 * s, base], fill=hx("#2b2b2b"), outline=hx("#111111"), width=lw)
    if toga:
        d.polygon([(cx - 60 * s, base - 40 * s), (cx + 60 * s, base - 40 * s), (cx + 44 * s, base - 230 * s),
                   (cx - 44 * s, base - 230 * s)], fill=hx(color), outline=hx("#111111"))
    else:
        d.rounded_rectangle([cx - 50 * s, base - 230 * s, cx + 50 * s, base - 80 * s], 26 * s, fill=hx(color),
                            outline=hx("#111111"), width=lw)
    d.ellipse([cx - 46 * s, base - 330 * s, cx + 46 * s, base - 238 * s], fill=hx(piel), outline=hx("#111111"), width=lw)
    for ex in (-16, 16):
        d.ellipse([cx + (ex - 6) * s, base - 296 * s, cx + (ex + 6) * s, base - 282 * s], fill=hx("#111111"))


def esc_templo(d, t, dur, P, a):
    cae = a.get("cae", 1.2)
    cx, base = W / 2, 1500
    sacude = math.sin(t * 60) * 10 if cae - 0.4 < t < cae + 0.5 else 0
    caida = ease_out((t - cae) / 0.5) if t > cae else 0
    # invitados en la mesa
    d.rectangle([cx - 300, base - 120, cx + 300, base - 90], fill=hx("#8a5a2b"), outline=hx("#111111"), width=4)
    for i in range(5):
        persona(d, cx - 240 + i * 120, base, 0.55, color=["#ff4a3d", "#3f6bff", "#c8f53b", "#ffb02e", "#b06bff"][i], toga=True)
    # columnas y techo
    for i in range(6):
        x = cx - 380 + i * 152 + sacude
        alto = 600 - caida * (120 + 80 * (i % 3))
        d.rectangle([x - 28, base - alto, x + 28, base], fill=hx("#e9e3d3"), outline=hx("#111111"), width=4)
    ty = base - 600 + caida * 520 + sacude
    d.polygon([(cx - 440 + sacude, ty), (cx + 440 + sacude, ty), (cx + sacude, ty - 180)], fill=hx("#d8cfb8"), outline=hx("#111111"))
    d.rectangle([cx - 440 + sacude, ty, cx + 440 + sacude, ty + 50], fill=hx("#cfc4a8"), outline=hx("#111111"), width=4)
    if caida > 0:  # polvo
        rnd = random.Random(2)
        for _ in range(40):
            x = cx + rnd.uniform(-480, 480)
            y = base - rnd.uniform(0, 200) - caida * 60
            r = rnd.uniform(20, 60) * caida
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#cfc4a8", int(160 * (1 - 0.5 * caida))))
    # Simónides afuera
    xs = lerp(cx - 330, 120, ease_out(t / max(cae, 0.3)))
    persona(d, xs, base + 60, 0.7, color="#ffffff", toga=True)
    if a.get("leyenda"):
        etiqueta(d, cx, 600, a["leyenda"], pop(t, 0.2), tam=40)


def esc_mesa(d, t, dur, P, a):
    cx, cy = W / 2, 1150
    d.rounded_rectangle([cx - 160, cy - 330, cx + 160, cy + 330], 40, fill=hx("#8a5a2b"), outline=hx("#111111"), width=6)
    asientos = [(-250, -220), (-250, 0), (-250, 220), (250, -220), (250, 0), (250, 220)]
    colores = ["#ff4a3d", "#3f6bff", "#c8f53b", "#ffb02e", "#b06bff", "#2ee6c5"]
    for i, (dx, dy) in enumerate(asientos):
        on = t > 0.4 + i * (max(dur - 0.8, 1) / 6)
        r = 70
        d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=hx(colores[i] if on else "#3b4360"),
                  outline=hx("#111111"), width=5)
        if on:
            texto_centrado(d, cx + dx, cy + dy, str(i + 1), 64 * pop(t, 0.4 + i * (max(dur - 0.8, 1) / 6), 0.25) + 1, "#111111")
    etiqueta(d, cx, 620, a.get("texto", "RECORDABA CADA LUGAR"), pop(t, 0.2), tam=42)


def esc_casa(d, t, dur, P, a):
    """Plano de una casa; los objetos aparecen en cada cuarto."""
    cuartos = [("PUERTA", 140, 1500, 400, 1700), ("SALA", 140, 1060, 620, 1480), ("COCINA", 640, 1060, 940, 1480),
               ("BAÑO", 640, 720, 940, 1040), ("CUARTO", 140, 720, 620, 1040)]
    dy = a.get("dy", 0)
    cuartos = [(nom, x0, y0 + dy, x1, y1 + dy) for nom, x0, y0, x1, y1 in cuartos]
    for nom, x0, y0, x1, y1 in cuartos:
        d.rectangle([x0, y0, x1, y1], fill=hx("#ffffff", 20), outline=hx("#e8e8e8"), width=8)
        d.text((x0 + 20, y0 + 16), nom, font=fuente(30, True), fill=hx("#9aa3c0"))
    items = a.get("items", [])
    mostrar = a.get("mostrar", len(items))
    nuevo = a.get("nuevo", None)
    puntos = []
    for i, it in enumerate(items[:mostrar]):
        nom, x0, y0, x1, y1 = cuartos[i]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 20
        puntos.append((cx, cy))
        if nuevo is None:
            s = pop(t, 0.3 + i * max(dur - 0.6, 0.5) / max(len(items), 1))
        else:
            s = pop(t, 0.15) if i == nuevo else 1.0
        if s > 0.02:
            etiqueta(d, cx, cy, it, s, fondo_c=P["dato"], tam=46)
    for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):  # recorrido
        d.line([(x0, y0 + 60), (x1, y1 + 60)], fill=hx(P["rojo"], 160), width=6)


def esc_mapa(d, t, dur, P, a):
    rnd = random.Random(4)
    k = ease_out((t - 0.1) / max(0.5, dur * 0.7))
    lineas = 140
    for i in range(int(lineas * k)):
        x0, y0 = rnd.uniform(0, W), rnd.uniform(560, 1800)
        ang = rnd.uniform(0, math.pi)
        L = rnd.uniform(150, 600)
        d.line([(x0, y0), (x0 + math.cos(ang) * L, y0 + math.sin(ang) * L)], fill=hx(P["dato"], 170), width=4)
    d.line([(0, 1300), (W, 1150)], fill=hx("#2b6fff"), width=34)  # río
    # taxi
    x = lerp(-200, W + 200, (t / max(dur, 0.1)))
    y = 1500
    d.rounded_rectangle([x - 130, y - 70, x + 130, y + 10], 20, fill=hx("#111111"), outline=hx("#ffffff"), width=4)
    d.rounded_rectangle([x - 80, y - 120, x + 70, y - 66], 14, fill=hx("#111111"), outline=hx("#ffffff"), width=4)
    d.rectangle([x - 30, y - 150, x + 30, y - 122], fill=hx("#ffd65a"))
    d.text((x, y - 136), "TAXI", font=fuente(20), fill=hx("#111111"), anchor="mm")
    for wx in (-80, 80):
        d.ellipse([x + wx - 32, y - 10, x + wx + 32, y + 54], fill=hx("#333333"), outline=hx("#ffffff"), width=4)
    val = int(a.get("hasta", 25000) * k)
    etiqueta(d, W / 2, 560, f"{val:,}".replace(",", ".") + " CALLES", pop(t, 0.05), fondo_c="#111522", texto_c=P["dato"], tam=60)


def cerebro(d, cx, cy, s, hipo=1.0, color="#ff8fa3", c_hipo="#c8f53b"):
    if s <= 0.02:
        return
    rnd = random.Random(8)
    for _ in range(14):
        ox, oy = rnd.uniform(-150, 150) * s, rnd.uniform(-80, 80) * s
        rx, ry = rnd.uniform(70, 110) * s, rnd.uniform(60, 90) * s
        d.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=hx(color), outline=hx("#111111"), width=max(2, int(5 * s)))
    for _ in range(14):
        ox, oy = rnd.uniform(-150, 150) * s, rnd.uniform(-80, 80) * s
        d.arc([cx + ox - 50 * s, cy + oy - 30 * s, cx + ox + 50 * s, cy + oy + 30 * s], 200, 340, fill=hx("#b0485e"), width=max(2, int(4 * s)))
    r = 38 * s * hipo
    d.ellipse([cx + 20 * s - r * 1.4, cy + 40 * s - r, cx + 20 * s + r * 1.4, cy + 40 * s + r], fill=hx(c_hipo), outline=hx("#111111"), width=max(2, int(4 * s)))


def esc_cerebros(d, t, dur, P, a):
    crece = ease_out((t - 0.8) / 1.2)
    for x, nom, h in ((W / 2 - 250, a.get("izq", "OTRAS PERSONAS"), 1.0), (W / 2 + 250, a.get("der", "TAXISTAS"), 1.0 + 0.45 * crece)):
        cerebro(d, x, 1150, 0.95 * pop(t, 0.1), h, c_hipo=P["dato"])
        if t > 0.3:
            texto_centrado(d, x, 1400, nom, 40 * pop(t, 0.3), "#ffffff", media=True)
    etiqueta(d, W / 2, 680, "HIPOCAMPO", pop(t, 0.6), fondo_c=P["dato"], tam=46)


def esc_barras(d, t, dur, P, a):
    filas = a["filas"]  # [[texto, valor, color]]
    maximo = a["maximo"]
    for i, (txt, val, col) in enumerate(filas):
        y = 1000 + i * 260
        k = ease_out((t - 0.3 - i * 0.9) / 1.0)
        d.text((150, y - 70), txt, font=fuente(40, True), fill=hx("#e8e8e8"))
        d.rounded_rectangle([150, y - 20, 930, y + 50], 30, fill=hx("#2a2f45"), outline=hx("#111111"), width=4)
        if k > 0.01:
            d.rounded_rectangle([156, y - 14, 156 + 768 * val / maximo * k, y + 44], 26, fill=hx(P.get(col, col)))
            d.text((150 + 768 * val / maximo * k + 20, y + 15), f"{int(val * k)}", font=fuente(56), fill=hx(P.get(col, col)), anchor="lm")
    if a.get("titulo"):
        etiqueta(d, W / 2, 700, a["titulo"], pop(t, 0.1), tam=42)


def esc_lista(d, t, dur, P, a):
    items = a["items"]
    for i, it in enumerate(items):
        y = 760 + i * 170
        if a.get("ocultar"):
            s = pop(t, 0.2 + i * 0.15)
            etiqueta(d, W / 2, y, "  ?  ", s, fondo_c="#ffffff", tam=70)
        else:
            s = pop(t, a.get("t0", 0.1) + i * a.get("paso", 0.55))
            etiqueta(d, W / 2, y, it, s, fondo_c=P["dato"], tam=70)
    if a.get("reloj"):
        k = clamp(t / max(dur, 0.1))
        cx, cy, r = W / 2, 640, 70
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=hx("#ffffff"), width=8)
        d.pieslice([cx - r + 12, cy - r + 12, cx + r - 12, cy + r - 12], -90, -90 + 360 * k, fill=hx(P["rojo"]))


# ---------------------------------------------------------------- escenas: océano profundo
def particulas(d, t, n=60, color="#9fc3ff"):
    rnd = random.Random(21)
    for _ in range(n):
        x = (rnd.uniform(0, W) + t * rnd.uniform(-8, 8)) % W
        y = (rnd.uniform(0, H) - t * rnd.uniform(10, 40)) % H
        r = rnd.uniform(2, 6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx(color, int(rnd.uniform(40, 140))))


def calamar(d, cx, cy, s, t, color="#e8463a", ojo=1.0):
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    for i in range(10):  # brazos y tentáculos (abajo)
        largo = (520 if i in (4, 5) else 330) * s
        x0 = cx + (i - 4.5) * 16 * s
        pts = []
        for k in range(13):
            f = k / 12
            pts.append((x0 + (i - 4.5) * 14 * s * f + math.sin(t * 3 + i + f * 5) * 26 * s * f,
                        cy + 120 * s + largo * f))
        d.line(pts, fill=hx(color), width=max(3, int((22 - 10 * (i in (4, 5))) * s)), joint="curve")
    d.ellipse([cx - 95 * s, cy - 420 * s, cx + 95 * s, cy + 40 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    d.polygon([(cx - 90 * s, cy - 330 * s), (cx - 190 * s, cy - 300 * s), (cx - 60 * s, cy - 420 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(cx + 90 * s, cy - 330 * s), (cx + 190 * s, cy - 300 * s), (cx + 60 * s, cy - 420 * s)], fill=hx(color), outline=hx("#111111"))
    d.ellipse([cx - 110 * s, cy - 30 * s, cx + 110 * s, cy + 150 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    rnd = random.Random(1)
    for _ in range(18):
        x, y = cx + rnd.uniform(-70, 70) * s, cy + rnd.uniform(-380, 20) * s
        d.ellipse([x - 7 * s, y - 7 * s, x + 7 * s, y + 7 * s], fill=hx("#ffffff", 90))
    r = 52 * s * ojo
    ex, ey = cx + 30 * s, cy + 60 * s
    d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=hx("#f4f1e6"), outline=hx("#111111"), width=lw)
    d.ellipse([ex - r * 0.65, ey - r * 0.65, ex + r * 0.65, ey + r * 0.65], fill=hx("#d69a2d"))
    d.ellipse([ex - r * 0.32, ey - r * 0.32, ex + r * 0.32, ey + r * 0.32], fill=hx("#111111"))


def cachalote(d, cx, cy, s, t, mira=1, color="#4a5f9e"):
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 2.5) * 20 * s
    cabeza = [(cx + m * 330 * s, cy - 120 * s), (cx + m * 360 * s, cy + 90 * s), (cx - m * 40 * s, cy + 120 * s),
              (cx - m * 60 * s, cy - 130 * s)]
    cuerpo = [(cx - m * 60 * s, cy - 130 * s), (cx - m * 40 * s, cy + 120 * s), (cx - m * 380 * s, cy + 40 * s + ond),
              (cx - m * 400 * s, cy - 10 * s + ond)]
    cola = [(cx - m * 390 * s, cy + 15 * s + ond), (cx - m * 520 * s, cy - 80 * s + ond * 2), (cx - m * 470 * s, cy + 20 * s + ond),
            (cx - m * 520 * s, cy + 110 * s + ond * 2)]
    for pol in (cuerpo, cola, cabeza):
        d.polygon(pol, fill=hx(color), outline=hx("#111111"))
    d.line([(cx + m * 40 * s, cy + 100 * s), (cx + m * 300 * s, cy + 92 * s)], fill=hx("#20294a"), width=max(2, int(8 * s)))
    ex, ey = cx + m * 40 * s, cy + 40 * s
    d.ellipse([ex - 12 * s, ey - 12 * s, ex + 12 * s, ey + 12 * s], fill=hx("#ffffff"), outline=hx("#111111"))
    d.ellipse([ex - 5 * s, ey - 5 * s, ex + 5 * s, ey + 5 * s], fill=hx("#111111"))
    rnd = random.Random(6)
    for _ in range(8):  # cicatrices
        x = cx + m * rnd.uniform(0, 300) * s
        y = cy + rnd.uniform(-90, 60) * s
        d.arc([x - 22 * s, y - 22 * s, x + 22 * s, y + 22 * s], 0, 300, fill=hx("#c9d1ea"), width=max(1, int(4 * s)))


def medidor(d, prof):
    d.rounded_rectangle([60, 1650, 400, 1760], 18, fill=hx("#000000", 150), outline=hx("#9fc3ff"), width=3)
    d.text((80, 1668), "PROFUNDIDAD", font=fuente(22, True), fill=hx("#9fc3ff"))
    d.text((80, 1700), f"{int(prof):,} m".replace(",", "."), font=fuente(46), fill=hx("#ffffff"))


def esc_abismo(d, t, dur, P, a):
    particulas(d, t)
    prof = lerp(a.get("desde", 0), a.get("hasta", 2000), ease_out(t / max(dur, 0.1)))
    medidor(d, prof)
    if a.get("silueta"):
        al = int(90 * clamp((t - 0.8) / 1.5))
        rr = 300 + 20 * math.sin(t * 2)
        d.ellipse([W / 2 - rr, 1100 - rr * 1.6, W / 2 + rr, 1100 + rr * 1.6], fill=hx("#000000", al))
        ex = W / 2 + 40
        d.ellipse([ex - 40, 1180 - 40, ex + 40, 1180 + 40], fill=hx("#d69a2d", min(255, al * 3)))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 620, a["etiqueta"], pop(t, 0.3), tam=44)


def esc_calamar(d, t, dur, P, a):
    particulas(d, t, 40)
    calamar(d, W / 2, 1020 + math.sin(t * 1.5) * 20, a.get("s", 1.0) * pop(t, 0.05, 0.6), t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1720, a["etiqueta"], pop(t, 0.6), sub=a.get("sub"), tam=46)
    if a.get("medida"):
        k = ease_out((t - 0.5) / 1.0)
        x = 170
        d.line([(x, 560), (x, 560 + 1100 * k)], fill=hx(P["dato"]), width=6)
        for y in (560, 560 + 1100 * k):
            d.line([(x - 24, y), (x + 24, y)], fill=hx(P["dato"]), width=6)
        if k > 0.95:
            texto_centrado(d, x + 10, 1120, a["medida"], 54, P["dato"], borde=6, color_borde="#111111")


def esc_estomago(d, t, dur, P, a):
    particulas(d, t, 30)
    cachalote(d, W / 2 + 40, 1050, 0.9 * pop(t, 0.05, 0.5), t, mira=-1)
    r = 160 * pop(t, 0.7, 0.4)
    if r > 3:  # lupa sobre el estómago
        cx, cy = W / 2 + 110, 1080
        r = r * 0.8
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#3a1c22"), outline=hx(P["dato"]), width=8)
        for i in range(2):
            pts = [(cx - r * 0.6 + k * r * 0.12, cy - 30 + i * 60 + math.sin(t * 3 + k) * 12) for k in range(11)]
            d.line(pts, fill=hx("#e8463a"), width=max(3, int(r / 10)), joint="curve")
    etiqueta(d, W / 2, 1600, a.get("texto", "1925 · DENTRO DE UN CACHALOTE"), pop(t, 1.0), tam=40)


def esc_ojo(d, t, dur, P, a):
    k = pop(t, 0.1, 0.5)
    r = 270 * k
    cx, cy = W / 2 - 170, 1150
    if r > 3:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#f4f1e6"), outline=hx("#111111"), width=8)
        d.ellipse([cx - r * 0.65, cy - r * 0.65, cx + r * 0.65, cy + r * 0.65], fill=hx("#d69a2d"))
        d.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3], fill=hx("#111111"))
    s = pop(t, 0.8, 0.4)
    if s > 0.02:  # cabeza humana a escala (~20 cm de alto vs 27 cm)
        hx_, hy = W / 2 + 290, 1150
        hr = 200 * s
        d.ellipse([hx_ - hr * 0.75, hy - hr, hx_ + hr * 0.75, hy + hr], fill=hx("#e9b88a"), outline=hx("#111111"), width=6)
        for ex in (-0.3, 0.3):
            d.ellipse([hx_ + ex * hr - 12, hy - hr * 0.15 - 12, hx_ + ex * hr + 12, hy - hr * 0.15 + 12], fill=hx("#111111"))
        d.arc([hx_ - hr * 0.3, hy + hr * 0.1, hx_ + hr * 0.3, hy + hr * 0.5], 20, 160, fill=hx("#111111"), width=6)
        texto_centrado(d, hx_, hy + hr + 70, "TU CABEZA", 40, "#ffffff", media=True)
    texto_centrado(d, cx, cy + 340, "27 cm", 70 * max(k, 0.01), P["dato"], borde=6, color_borde="#111111")


def esc_ganchos(d, t, dur, P, a):
    particulas(d, t, 30)
    pts = [(80 + k * 90, 1150 + math.sin(t * 2 + k * 0.6) * 60) for k in range(12)]
    d.line(pts, fill=hx("#e8463a"), width=70, joint="curve")
    for i, (x, y) in enumerate(pts[2:11]):
        s = pop(t, 0.3 + i * 0.12, 0.3)
        if s <= 0.02:
            continue
        ang = t * 4 + i
        r = 34 * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#f2d7c4"), outline=hx("#111111"), width=4)
        x2, y2 = x + math.cos(ang) * r * 1.5, y + math.sin(ang) * r * 1.5
        d.line([(x, y), (x2, y2)], fill=hx("#111111"), width=8)
        d.arc([x2 - 16 * s, y2 - 16 * s, x2 + 16 * s, y2 + 16 * s], math.degrees(ang), math.degrees(ang) + 200, fill=hx("#111111"), width=7)
    etiqueta(d, W / 2, 760, a.get("texto", "GANCHOS QUE GIRAN"), pop(t, 0.2), fondo_c=P["dato"], tam=46)


def esc_cazador(d, t, dur, P, a):
    particulas(d, t)
    x = lerp(W + 500, W / 2 + 60, ease_out(t / max(dur * 0.8, 0.5)))
    cachalote(d, x, 950, 0.8, t, mira=-1)
    calamar(d, lerp(W / 2 - 200, 180, ease_out((t - 0.5) / max(dur, 0.5))), 1350, 0.55, t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 620, a["etiqueta"], pop(t, 0.3), tam=44)


def esc_rov(d, t, dur, P, a):
    particulas(d, t, 50)
    x, y = W / 2 - 200 + math.sin(t) * 30, 820
    d.polygon([(x + 120, y + 20), (W + 100, y - 200), (W + 100, y + 520)], fill=hx("#fff4b8", 50))
    d.rounded_rectangle([x - 160, y - 100, x + 120, y + 100], 20, fill=hx("#ffd23f"), outline=hx("#111111"), width=6)
    d.rectangle([x - 140, y + 100, x + 100, y + 130], fill=hx("#666666"), outline=hx("#111111"), width=4)
    d.ellipse([x + 80, y - 30, x + 150, y + 40], fill=hx("#fffbe0"), outline=hx("#111111"), width=5)
    for px in (x - 120, x + 60):
        d.rectangle([px, y - 140, px + 40, y - 100], fill=hx("#444444"), outline=hx("#111111"), width=3)
    calamar(d, W / 2 + 320, 1020 + math.sin(t * 2) * 20, 0.38 * pop(t, 0.8, 0.5), t)
    if t > 0.4 and int(t * 2) % 2 == 0:
        d.ellipse([60, 560, 100, 600], fill=hx("#ff3030"))
        d.text((120, 580), "REC", font=fuente(40), fill=hx("#ffffff"), anchor="lm")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1600, a["etiqueta"], pop(t, 0.5), sub=a.get("sub"), tam=46)


def esc_peso(d, t, dur, P, a):
    particulas(d, t, 20)
    cx, cy = W / 2, 1250
    d.polygon([(cx - 60, cy + 380), (cx + 60, cy + 380), (cx, cy)], fill=hx("#bfbfbf"), outline=hx("#111111"))
    incl = math.sin(t * 3) * 0.05 * max(0, 1 - t / 2)
    x1, y1 = cx - 340, cy - math.sin(incl) * 340
    x2, y2 = cx + 340, cy + math.sin(incl) * 340
    d.line([(x1, y1), (x2, y2)], fill=hx("#d9d9d9"), width=16)
    for x, y in ((x1, y1), (x2, y2)):
        d.chord([x - 150, y + 60, x + 150, y + 170], 0, 180, fill=hx("#9a9a9a"), outline=hx("#111111"))
        d.line([(x, y), (x - 130, y + 115)], fill=hx("#9a9a9a"), width=4)
        d.line([(x, y), (x + 130, y + 115)], fill=hx("#9a9a9a"), width=4)
    calamar(d, x1, y1 - 230, 0.42 * pop(t, 0.1), t)
    etiqueta(d, x2, y2 - 10, a.get("derecha", "CABALLO"), pop(t, 0.5), tam=44, sub=a.get("sub_der"))
    texto_centrado(d, cx, 700, a.get("grande", "495 kg"), 150 * max(pop(t, 0.2), 0.01), P["dato"], borde=10, color_borde="#111111")


def esc_vs(d, t, dur, P, a):
    particulas(d, t, 30)
    s1, s2 = pop(t, 0.05, 0.4), pop(t, 0.35, 0.4)
    cachalote(d, lerp(-300, 330, ease_out(t / 0.6)), 900, 0.6 * max(s1, 0.01), t, mira=1)
    calamar(d, lerp(W + 300, W - 280, ease_out((t - 0.3) / 0.6)), 1150, 0.45 * max(s2, 0.01), t)
    texto_centrado(d, W / 2, 1450, "VS", 260 * max(pop(t, 0.7, 0.3), 0.01), P["rojo"], borde=14, color_borde="#111111")


def esc_ficha(d, t, dur, P, a):
    particulas(d, t, 30)
    if a["quien"] == "cachalote":
        cachalote(d, W / 2 + 80, 820, 0.75 * pop(t, 0.05), t, mira=-1)
    else:
        calamar(d, W / 2, 800, 0.5 * pop(t, 0.05), t)
    d.rounded_rectangle([110, 1180, W - 110, 1180 + 110 * len(a["datos"]) + 40], 30, fill=hx("#000000", 150), outline=hx(P["dato"]), width=4)
    for i, (k, v) in enumerate(a["datos"]):
        s = pop(t, 0.4 + i * a.get("paso", 0.9), 0.3)
        if s <= 0.02:
            continue
        y = 1250 + i * 110
        d.text((160, y), k, font=fuente(38, True), fill=hx("#9fc3ff"), anchor="lm")
        d.text((W - 160, y), v, font=fuente(48 * max(s, 0.3)), fill=hx(P["dato"]), anchor="rm")


# ---------------------------------------------------------------- escenas: orcas
def orca(d, cx, cy, s, t, mira=1, presa=None):
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 2.6) * 18 * s
    lw = max(2, int(5 * s))
    cuerpo = []
    for k in range(25):
        f = k / 24
        x = cx + m * lerp(300, -330, f) * s
        grosor = (115 * math.sin(math.pi * min(1, f * 1.15 + 0.08))) * s
        cuerpo.append((x, cy - grosor + ond * f))
    for k in range(24, -1, -1):
        f = k / 24
        x = cx + m * lerp(300, -330, f) * s
        grosor = (95 * math.sin(math.pi * min(1, f * 1.15 + 0.08))) * s
        cuerpo.append((x, cy + grosor + ond * f))
    d.polygon(cuerpo, fill=hx("#14161c"), outline=hx("#000000"))
    # vientre blanco
    vientre = [(cx + m * 280 * s, cy + 20 * s), (cx + m * 120 * s, cy + 80 * s), (cx - m * 120 * s, cy + 70 * s),
               (cx - m * 40 * s, cy + 30 * s), (cx + m * 200 * s, cy + 10 * s)]
    d.polygon(vientre, fill=hx("#f4f4f0"))
    # parche del ojo
    d.ellipse([cx + m * 150 * s - 45 * s, cy - 55 * s, cx + m * 150 * s + 45 * s, cy - 25 * s], fill=hx("#f4f4f0"))
    d.ellipse([cx + m * 205 * s - 9 * s, cy - 20 * s, cx + m * 205 * s + 9 * s, cy - 2 * s], fill=hx("#000000"))
    # aleta dorsal
    d.polygon([(cx + m * 20 * s, cy - 105 * s), (cx - m * 30 * s, cy - 330 * s), (cx - m * 110 * s, cy - 95 * s)],
              fill=hx("#14161c"), outline=hx("#000000"))
    # aleta pectoral
    d.polygon([(cx + m * 120 * s, cy + 60 * s), (cx + m * 40 * s, cy + 190 * s + ond), (cx + m * 30 * s, cy + 70 * s)],
              fill=hx("#14161c"))
    # cola
    xc, yc = cx - m * 330 * s, cy + ond
    d.polygon([(xc, yc), (xc - m * 120 * s, yc - 90 * s), (xc - m * 70 * s, yc), (xc - m * 120 * s, yc + 90 * s)],
              fill=hx("#14161c"), outline=hx("#000000"))
    # silla gris
    d.chord([cx - 120 * s, cy - 120 * s, cx + 40 * s, cy - 60 * s], 180, 360, fill=hx("#6d7280"))
    if presa:
        icono(d, presa, cx + m * 330 * s, cy + 40 * s, 0.55 * s, t)


def bote(d, cx, cy, s, t, gente=2):
    sube = math.sin(t * 2) * 8 * s
    cy += sube
    d.polygon([(cx - 260 * s, cy - 40 * s), (cx + 260 * s, cy - 40 * s), (cx + 190 * s, cy + 60 * s), (cx - 200 * s, cy + 60 * s)],
              fill=hx("#f2efe6"), outline=hx("#111111"))
    d.rectangle([cx - 260 * s, cy - 52 * s, cx + 260 * s, cy - 36 * s], fill=hx("#ff6a3d"), outline=hx("#111111"))
    for i in range(gente):
        x = cx - 90 * s + i * 150 * s
        d.rounded_rectangle([x - 34 * s, cy - 150 * s, x + 34 * s, cy - 50 * s], 18 * s, fill=hx("#ffcf3f"), outline=hx("#111111"), width=3)
        d.ellipse([x - 28 * s, cy - 210 * s, x + 28 * s, cy - 154 * s], fill=hx("#e9b88a"), outline=hx("#111111"), width=3)


def agua(d, y, t, color="#1f6fb5", alfa=170):
    pts = [(0, H)]
    for k in range(0, 41):
        x = k / 40 * W
        pts.append((x, y + math.sin(t * 2 + k * 0.6) * 12))
    pts.append((W, H))
    d.polygon(pts, fill=hx(color, alfa))
    d.line(pts[1:-1], fill=hx("#bfe3ff"), width=6)


def icono(d, tipo, cx, cy, s, t):
    """Dibujitos simples de presas/regalos."""
    if s <= 0.02:
        return
    lw = max(2, int(4 * s))
    if tipo == "pez":
        d.ellipse([cx - 90 * s, cy - 40 * s, cx + 90 * s, cy + 40 * s], fill=hx("#9fc3ff"), outline=hx("#111111"), width=lw)
        d.polygon([(cx - 80 * s, cy), (cx - 150 * s, cy - 50 * s), (cx - 150 * s, cy + 50 * s)], fill=hx("#9fc3ff"), outline=hx("#111111"))
        d.ellipse([cx + 45 * s, cy - 15 * s, cx + 63 * s, cy + 3 * s], fill=hx("#111111"))
    elif tipo == "foca":
        d.ellipse([cx - 140 * s, cy - 50 * s, cx + 100 * s, cy + 60 * s], fill=hx("#8a8f99"), outline=hx("#111111"), width=lw)
        d.ellipse([cx + 50 * s, cy - 90 * s, cx + 160 * s, cy + 10 * s], fill=hx("#8a8f99"), outline=hx("#111111"), width=lw)
        d.ellipse([cx + 110 * s, cy - 60 * s, cx + 126 * s, cy - 44 * s], fill=hx("#111111"))
        d.polygon([(cx - 130 * s, cy), (cx - 200 * s, cy - 40 * s), (cx - 200 * s, cy + 50 * s)], fill=hx("#8a8f99"), outline=hx("#111111"))
    elif tipo == "ave":
        d.ellipse([cx - 90 * s, cy - 45 * s, cx + 70 * s, cy + 55 * s], fill=hx("#2b2b2b"), outline=hx("#111111"), width=lw)
        d.ellipse([cx + 30 * s, cy - 100 * s, cx + 110 * s, cy - 20 * s], fill=hx("#2b2b2b"), outline=hx("#111111"), width=lw)
        d.chord([cx - 70 * s, cy - 20 * s, cx + 60 * s, cy + 60 * s], 0, 180, fill=hx("#ffffff"))
        d.polygon([(cx + 105 * s, cy - 70 * s), (cx + 160 * s, cy - 55 * s), (cx + 105 * s, cy - 45 * s)], fill=hx("#ffb02e"))
        d.ellipse([cx + 70 * s, cy - 75 * s, cx + 84 * s, cy - 61 * s], fill=hx("#ffffff"))
    elif tipo == "tortuga":
        for ax, ay in ((-90, -50), (90, -50), (-90, 60), (90, 60)):
            d.ellipse([cx + ax * s - 35 * s, cy + ay * s - 22 * s, cx + ax * s + 35 * s, cy + ay * s + 22 * s], fill=hx("#7bc47f"), outline=hx("#111111"), width=lw)
        d.ellipse([cx + 100 * s, cy - 30 * s, cx + 170 * s, cy + 30 * s], fill=hx("#7bc47f"), outline=hx("#111111"), width=lw)
        d.ellipse([cx - 120 * s, cy - 80 * s, cx + 120 * s, cy + 80 * s], fill=hx("#3f8f4f"), outline=hx("#111111"), width=lw)
        for k in range(5):
            a = k / 5 * 2 * math.pi
            d.regular_polygon((cx + math.cos(a) * 55 * s, cy + math.sin(a) * 35 * s, 26 * s), 6, fill=hx("#2e6b3a"))
    elif tipo == "medusa":
        for k in range(6):
            x0 = cx - 70 * s + k * 28 * s
            pts = [(x0 + math.sin(t * 4 + k + f * 6) * 14 * s, cy + f * 170 * s) for f in [i / 10 for i in range(11)]]
            d.line(pts, fill=hx("#f6a6ff"), width=max(2, int(6 * s)))
        d.chord([cx - 110 * s, cy - 110 * s, cx + 110 * s, cy + 50 * s], 180, 360, fill=hx("#f6a6ff", 220), outline=hx("#111111"))
    elif tipo == "alga":
        pts = [(cx + math.sin(t * 3 + f * 6) * 30 * s, cy + 130 * s - f * 260 * s) for f in [i / 12 for i in range(13)]]
        d.line(pts, fill=hx("#6fbf3a"), width=max(4, int(30 * s)), joint="curve")
        for i, (x, y) in enumerate(pts[2::2]):
            sg = 1 if i % 2 else -1
            d.ellipse([x + sg * 10 * s - 30 * s, y - 14 * s, x + sg * 10 * s + 30 * s, y + 14 * s], fill=hx("#8fd65a"))


def esc_regalo(d, t, dur, P, a):
    particulas(d, t, 25, "#ffffff")
    agua(d, 1180, t)
    bote(d, W / 2 + 230, 1150, 1.0, t, a.get("gente", 2))
    sube = ease_out((t - 0.2) / 1.0)
    orca(d, W / 2 - 120, lerp(1700, 1330, sube), 0.85, t, mira=1, presa=a.get("presa", "pez"))
    agua(d, 1180, t, "#1f6fb5", 90)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 680, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46)
    if a.get("pregunta"):
        burbuja(d, W / 2 + 200, 800, 0.6 * pop(t, 0.6), a["pregunta"])


def esc_regalos(d, t, dur, P, a):
    particulas(d, t, 30)
    orca(d, W / 2, 1180, 0.7 * pop(t, 0.05), t, mira=1)
    items = a["items"]  # [[icono, texto]]
    for i, (ic, txt) in enumerate(items):
        ang = -math.pi / 2 + i / len(items) * 2 * math.pi
        x, y = W / 2 + math.cos(ang) * 360, 1180 + math.sin(ang) * 420
        s = pop(t, 0.3 + i * a.get("paso", 0.45))
        if s > 0.02:
            icono(d, ic, x, y - 30, 0.55 * s, t)
            texto_centrado(d, x, y + 70, txt, 40 * s, "#ffffff", borde=5, color_borde="#111111")


def esc_espera(d, t, dur, P, a):
    particulas(d, t, 40)
    orca(d, W / 2 - 160, 1150, 0.8, t, mira=1)
    sube = math.sin(t * 2) * 15
    icono(d, a.get("presa", "pez"), W / 2 + 300, 1200 + sube, 0.7, t)
    n = int(t * 2.5) % 4
    texto_centrado(d, W / 2 + 120, 850, "." * n + " " * (3 - n), 140, "#ffffff")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1520, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46)


def esc_familia(d, t, dur, P, a):
    particulas(d, t, 40)
    for i, (x, y, s) in enumerate(((W / 2 - 150, 880, 0.55), (W / 2 + 180, 1140, 0.7), (W / 2 - 200, 1400, 0.45))):
        orca(d, x + math.sin(t + i) * 30, y, s * pop(t, 0.1 + i * 0.2), t + i, mira=1 if i != 1 else -1)
    k = (t * 0.6) % 1
    icono(d, "pez", lerp(W / 2 - 40, W / 2 + 20, k), lerp(950, 1300, k), 0.35, t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1680, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44)


def esc_peligro(d, t, dur, P, a):
    particulas(d, t, 30)
    orca(d, W / 2, 1300, 0.85, t, mira=-1, presa=a.get("presa"))
    s = pop(t, 0.3, 0.4)
    if s > 0.02:
        cx, cy, r = W / 2, 820, 170 * s
        d.regular_polygon((cx, cy, r), 3, fill=hx(P["rojo"]), outline=hx("#111111"))
        texto_centrado(d, cx, cy + 25 * s, "!", 170 * s, "#ffffff")
    etiqueta(d, W / 2, 1650, a.get("etiqueta", "NO LO ACEPTES"), pop(t, 0.6), fondo_c=P["rojo"], texto_c="#ffffff", tam=50)


def esc_ranking(d, t, dur, P, a):
    particulas(d, t, 30)
    s = pop(t, 0.0, 0.4)
    texto_centrado(d, W / 2, 700, f"#{a['n']}", 230 * max(s, 0.01), P["dato"], borde=12, color_borde="#111111")
    icono(d, a["icono"], W / 2, 1120, 1.5 * pop(t, 0.25, 0.4), t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1420, a["etiqueta"], pop(t, 0.45), tam=54)


# ---------------------------------------------------------------- escenas: caracol zombi
def caracol(d, cx, cy, s, t, infectado=True, sin_ojo=False, mira=1):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(5 * s))
    # cuerpo
    d.rounded_rectangle([cx - 260 * s, cy + 40 * s, cx + 230 * s, cy + 120 * s], 40 * s, fill=hx("#d9c7a3"), outline=hx("#111111"), width=lw)
    # concha (espiral)
    sx, sy = cx - m * 60 * s, cy - 40 * s
    d.ellipse([sx - 170 * s, sy - 160 * s, sx + 170 * s, sy + 150 * s], fill=hx("#b9773a"), outline=hx("#111111"), width=lw)
    for k in range(1, 4):
        r = 160 * s * (1 - k * 0.24)
        d.arc([sx - r + k * 10 * s, sy - r, sx + r + k * 10 * s, sy + r], 0, 300, fill=hx("#7a4a1f"), width=max(2, int(8 * s)))
    # tentáculos (ojos)
    hx0 = cx + m * 200 * s
    for j, dx in enumerate((-20, 40)):
        base = (hx0 + m * dx * s * 0.3, cy + 50 * s)
        tip = (hx0 + m * (dx + 40) * s, cy - 170 * s + math.sin(t * 3 + j) * 8 * s)
        if infectado and j == 1 and not sin_ojo:
            # tentáculo hinchado con bandas que laten
            pul = 1 + 0.18 * math.sin(t * 2 * math.pi * 1.3)
            ancho = 46 * s * pul
            d.line([base, tip], fill=hx("#9be564"), width=int(ancho * 2))
            for b in range(5):
                f = (b / 5 + t * 0.6) % 1
                x = lerp(base[0], tip[0], f)
                y = lerp(base[1], tip[1], f)
                d.ellipse([x - ancho, y - 14 * s, x + ancho, y + 14 * s], fill=hx("#2f7d32"))
            d.ellipse([tip[0] - ancho, tip[1] - ancho, tip[0] + ancho, tip[1] + ancho], fill=hx("#9be564"), outline=hx("#111111"), width=lw)
        elif j == 1 and sin_ojo:
            tip = (lerp(base[0], tip[0], 0.35), lerp(base[1], tip[1], 0.35))
            d.line([base, tip], fill=hx("#d9c7a3"), width=int(18 * s))
        else:
            d.line([base, tip], fill=hx("#d9c7a3"), width=int(16 * s))
            d.ellipse([tip[0] - 14 * s, tip[1] - 14 * s, tip[0] + 14 * s, tip[1] + 14 * s], fill=hx("#2b2b2b"))


def pajaro(d, cx, cy, s, t, mira=1, aleteo=True):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    al = math.sin(t * 14) * 60 * s if aleteo else 0
    d.ellipse([cx - 110 * s, cy - 60 * s, cx + 90 * s, cy + 60 * s], fill=hx("#4a7bd1"), outline=hx("#111111"), width=lw)
    d.polygon([(cx - m * 100 * s, cy), (cx - m * 190 * s, cy - 40 * s), (cx - m * 190 * s, cy + 40 * s)], fill=hx("#2f5aa8"), outline=hx("#111111"))
    d.polygon([(cx - 40 * s, cy - 20 * s), (cx + 40 * s, cy - 20 * s), (cx - 10 * s, cy - 110 * s - al)], fill=hx("#2f5aa8"), outline=hx("#111111"))
    hx1 = cx + m * 90 * s
    d.ellipse([hx1 - 50 * s, cy - 90 * s, hx1 + 50 * s, cy + 10 * s], fill=hx("#4a7bd1"), outline=hx("#111111"), width=lw)
    d.polygon([(hx1 + m * 40 * s, cy - 50 * s), (hx1 + m * 110 * s, cy - 35 * s), (hx1 + m * 40 * s, cy - 20 * s)], fill=hx("#ffb02e"), outline=hx("#111111"))
    d.ellipse([hx1 + m * 10 * s - 9 * s, cy - 58 * s, hx1 + m * 10 * s + 9 * s, cy - 40 * s], fill=hx("#111111"))


def huevos(d, cx, cy, s, t, n=9, color="#f5e6a8"):
    rnd = random.Random(4)
    for i in range(n):
        x, y = cx + rnd.uniform(-70, 70) * s, cy + rnd.uniform(-30, 30) * s
        r = 13 * s
        d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=hx(color), outline=hx("#111111"), width=2)


def caca(d, cx, cy, s):
    d.ellipse([cx - 110 * s, cy - 40 * s, cx + 110 * s, cy + 40 * s], fill=hx("#f2f2ee"), outline=hx("#111111"), width=3)
    d.ellipse([cx - 50 * s, cy - 30 * s, cx + 40 * s, cy + 10 * s], fill=hx("#5a4e3a"))


def suelo(d, y, color="#2e5e2a"):
    d.rectangle([0, y, W, H], fill=hx(color))
    for i in range(30):
        x = i * 38 + 10
        d.line([(x, y), (x + 8, y - 30 - (i * 7) % 25)], fill=hx("#4f9a3f"), width=6)


def esc_caracol(d, t, dur, P, a):
    suelo(d, 1450)
    caracol(d, W / 2, 1270, 1.25 * pop(t, 0.05, 0.5), t, infectado=a.get("infectado", True), sin_ojo=a.get("sin_ojo", False))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1640, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))
    if a.get("pregunta"):
        texto_centrado(d, W / 2, 700, a["pregunta"], 120 * max(pop(t, 0.2), 0.01), P["dato"], borde=10, color_borde="#111111")


def esc_tentaculo(d, t, dur, P, a):
    cx, y0, y1 = W / 2, a.get("y0", 1650), 650
    pul = 1 + 0.15 * math.sin(t * 2 * math.pi * 1.3)
    ancho = 170 * pul
    d.rounded_rectangle([cx - ancho, y1, cx + ancho, y0], int(ancho), fill=hx("#9be564"), outline=hx("#111111"), width=8)
    for b in range(7):
        f = (b / 7 + t * 0.35) % 1
        y = lerp(y0 - 60, y1 + 60, f)
        d.ellipse([cx - ancho + 10, y - 38, cx + ancho - 10, y + 38], fill=hx("#2f7d32"))
    d.ellipse([cx - 40, y1 + 30, cx + 40, y1 + 110], fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 560, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46)


def esc_comer(d, t, dur, P, a):
    suelo(d, 1450)
    caca(d, W / 2 + 230, 1420, 1.1)
    huevos(d, W / 2 + 230, 1405, 0.9, t, 7)
    x = lerp(-200, W / 2 - 60, ease_out(t / max(dur * 0.6, 0.5)))
    caracol(d, x, 1300, 0.9, t, infectado=a.get("infectado", False))
    if a.get("pajaro"):
        y = lerp(500, 820, ease_out(t / 1.0))
        pajaro(d, W / 2 + 200, y, 0.9, t, mira=-1)
        k = clamp((t - 0.8) / 0.8)
        if k > 0:
            caca(d, W / 2 + 230, lerp(880, 1420, k ** 2), 0.8 * (1 - 0.2 * k))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 650, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44)


def esc_subir(d, t, dur, P, a):
    k = ease_out(t / max(dur * 0.9, 0.5))
    d.ellipse([W - 330, 520, W - 130, 720], fill=hx("#ffd84a"))
    for i in range(10):
        ang = i / 10 * 2 * math.pi + t * 0.3
        d.line([(W - 230 + math.cos(ang) * 120, 620 + math.sin(ang) * 120), (W - 230 + math.cos(ang) * 170, 620 + math.sin(ang) * 170)],
               fill=hx("#ffd84a"), width=8)
    d.rectangle([W / 2 - 30, 700, W / 2 + 30, 1750], fill=hx("#4f9a3f"), outline=hx("#111111"), width=4)
    d.ellipse([W / 2 - 10, 640, W / 2 + 190, 740], fill=hx("#6fbf3a"), outline=hx("#111111"), width=4)
    suelo(d, 1720)
    caracol(d, W / 2 + 40, lerp(1600, 800, k), 0.6, t, infectado=True)
    if a.get("pajaro") and t > 1.0:
        pajaro(d, lerp(-200, 200, ease_out((t - 1.0) / 1.0)), 1100, 0.8, t, mira=1)
    if a.get("etiqueta"):
        etiqueta(d, W / 2 - 200, 1500, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=40)


def esc_ataque(d, t, dur, P, a):
    suelo(d, 1450)
    golpe = a.get("golpe", 1.0)
    caracol(d, W / 2 - 120, 1300, 1.0, t, infectado=True, sin_ojo=t > golpe)
    if t < golpe:
        x, y = lerp(W + 200, W / 2 + 160, ease_out(t / golpe)), lerp(500, 1000, ease_out(t / golpe))
    else:
        k = ease_out((t - golpe) / 1.0)
        x, y = lerp(W / 2 + 160, W + 300, k), lerp(1000, 450, k)
    pajaro(d, x, y, 1.0, t, mira=-1)
    if t > golpe:
        d.line([(x - 110, y - 30), (x - 110, y + 60)], fill=hx("#9be564"), width=40)
        texto_centrado(d, W / 2, 700, "¡ÑAM!", 150 * max(pop(t, golpe, 0.3), 0.01), P["rojo"], borde=10, color_borde="#111111")


def esc_ciclo(d, t, dur, P, a):
    cx, cy, r = W / 2, a.get("cy", 1130), 400
    nodos = [("pajaro", "PÁJARO"), ("caca", "HUEVOS EN LA CACA"), ("caracol", "CARACOL")]
    k = ease_out((t - 0.2) / max(dur * 0.7, 0.6))
    d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * k, fill=hx(P["dato"]), width=14)
    for i, (tipo, txt) in enumerate(nodos):
        ang = -math.pi / 2 + i / 3 * 2 * math.pi
        x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        s = pop(t, 0.1 + i * a.get("paso", 0.6))
        if s <= 0.02:
            continue
        d.ellipse([x - 150 * s, y - 150 * s, x + 150 * s, y + 150 * s], fill=hx("#ffffff", 40), outline=hx("#ffffff"), width=5)
        if tipo == "pajaro":
            pajaro(d, x, y + 10, 0.6 * s, t)
        elif tipo == "caca":
            caca(d, x, y, 0.7 * s)
            huevos(d, x, y - 5, 0.55 * s, t, 6)
        else:
            caracol(d, x + 20, y - 20, 0.4 * s, t)
        texto_centrado(d, x, y + 190 * s, txt, 38 * s, "#ffffff", borde=5, color_borde="#111111", ancho_max=min(440, 2 * (W - x) - 60, 2 * x - 60))
    if a.get("gusano"):
        ang = -math.pi / 2 + (t * 0.8 % 1) * 2 * math.pi
        x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=hx(P["rojo"]), outline=hx("#111111"), width=4)


def esc_crece(d, t, dur, P, a):
    suelo(d, 1450)
    caracol(d, W / 2, 1270, 1.2, t, infectado=False)
    k = ease_out((t - 0.3) / max(dur * 0.8, 0.5))
    # el tentáculo vuelve a crecer: dibujar flecha de crecimiento
    x, y = W / 2 + 270, 1320
    d.line([(x, y - 30), (x + 40, y - 30 - 260 * k)], fill=hx("#d9c7a3"), width=18)
    texto_centrado(d, W / 2 + 330, 1000 - 200 * k, "+", 120 * max(pop(t, 0.3), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 660, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44)


# ---------------------------------------------------------------- escenas: trasplante de brazos
def figura(d, cx, base, s, brazos=0.0, color="#3f6bff", brillo=False, abrazo=0.0):
    """Persona genérica (no representa a nadie real). brazos 0..1 = aparecen."""
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    if brazos > 0.01:
        for sg in (-1, 1):
            hombro = (cx + sg * 60 * s, base - 210 * s)
            codo = (cx + sg * lerp(85, 120, abrazo) * s, base - lerp(130, 190, abrazo) * s)
            mano = (cx + sg * lerp(95, 40, abrazo) * s, base - lerp(55, 175, abrazo) * s)
            col = hx(P_BRILLO if brillo else "#e9b88a", int(255 * brazos))
            d.line([hombro, codo, mano], fill=col, width=int(30 * s), joint="curve")
            d.ellipse([mano[0] - 18 * s, mano[1] - 18 * s, mano[0] + 18 * s, mano[1] + 18 * s], fill=col)
    persona(d, cx, base, s, color)
    if brazos < 0.99 and not brillo:
        for sg in (-1, 1):  # muñones
            d.ellipse([cx + sg * 58 * s - 16 * s, base - 225 * s, cx + sg * 58 * s + 16 * s, base - 190 * s], fill=hx(color), outline=hx("#111111"), width=lw)


P_BRILLO = "#c8f53b"


def esc_brazos(d, t, dur, P, a):
    ap = clamp((t - a.get("aparecen", 99)) / 0.8)
    figura(d, W / 2, 1520, 2.4 * pop(t, 0.05, 0.5), brazos=ap, brillo=0 < ap < 1)
    if ap >= 1:
        figura(d, W / 2, 1520, 2.4, brazos=1.0)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1660, a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", "#f2efe6"), tam=46, sub=a.get("sub"))
    if a.get("arriba"):
        etiqueta(d, W / 2, 620, a["arriba"], pop(t, 0.3), fondo_c=P["dato"], tam=46)


def esc_rayo(d, t, dur, P, a):
    # poste y cables
    for x in (220, 860):
        d.rectangle([x - 18, 620, x + 18, 1650], fill=hx("#8a6a4a"), outline=hx("#111111"), width=4)
        d.rectangle([x - 110, 660, x + 110, 690], fill=hx("#8a6a4a"), outline=hx("#111111"), width=4)
    for dy in (0, 40):
        pts = [(220 + 110 * (-1) ** i, 660 + dy) for i in range(1)]
        d.line([(110, 665 + dy), (W - 110, 665 + dy)], fill=hx("#222222"), width=5)
    persona(d, W / 2, 1650, 1.2, "#ff8a3d")
    if t > a.get("chispa", 0.8):
        rnd = random.Random(int(t * 12))
        x, y = W / 2, 680
        pts = [(x, y)]
        for _ in range(6):
            x += rnd.uniform(-60, 60)
            y += 110
            pts.append((x, y))
        d.line(pts, fill=hx("#fff36b"), width=14)
        d.line(pts, fill=hx("#ffffff"), width=5)
        if int(t * 12) % 2 == 0:
            d.rectangle([0, 0, W, H], fill=hx("#ffffff", 40))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1760, a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=44)


def esc_quirofano(d, t, dur, P, a):
    oy = a.get("dy", 0)
    # lámpara
    d.ellipse([W / 2 - 220, (560 + oy), W / 2 + 220, (700 + oy)], fill=hx("#e6e6e6"), outline=hx("#111111"), width=5)
    d.polygon([(W / 2 - 200, (650 + oy)), (W / 2 + 200, (650 + oy)), (W / 2 + 380, (1350 + oy)), (W / 2 - 380, (1350 + oy))], fill=hx("#fff6c8", 35))
    d.rounded_rectangle([140, (1260 + oy), W - 140, (1340 + oy)], 20, fill=hx("#9fd3c7"), outline=hx("#111111"), width=5)
    d.rectangle([W / 2 - 20, (1340 + oy), W / 2 + 20, (1560 + oy)], fill=hx("#8a8f99"), outline=hx("#111111"), width=4)
    # equipo médico
    for i in range(5):
        x = 190 + i * 175
        persona(d, x, (1260 + oy) - (0 if i % 2 else 20), 0.7 * pop(t, 0.1 + i * 0.1), "#2fa38f")
    k = ease_out((t - 0.2) / max(dur * 0.7, 0.6))
    horas = int(round(a.get("horas", 15) * k))
    d.rounded_rectangle([110, (1420 + oy), 470, (1600 + oy)], 24, fill=hx("#000000", 160), outline=hx(P["dato"]), width=4)
    d.text((290, (1460 + oy)), "HORAS", font=fuente(30, True), fill=hx("#9fc3ff"), anchor="mm")
    d.text((290, (1535 + oy)), f"{horas}", font=fuente(90), fill=hx(P["dato"]), anchor="mm")
    d.rounded_rectangle([W - 470, (1420 + oy), W - 110, (1600 + oy)], 24, fill=hx("#000000", 160), outline=hx(P["dato"]), width=4)
    d.text((W - 290, (1460 + oy)), "ESPECIALISTAS", font=fuente(30, True), fill=hx("#9fc3ff"), anchor="mm")
    d.text((W - 290, (1535 + oy)), f"≈{int(round(a.get('equipo', 50) * k))}", font=fuente(90), fill=hx(P["dato"]), anchor="mm")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, (1720 + oy), a["etiqueta"], pop(t, 0.4), tam=40)


def esc_nervio(d, t, dur, P, a):
    k = ease_out((t - 0.2) / max(dur * 0.9, 0.6))
    y = 1150
    d.rounded_rectangle([120, y - 70, W - 120, y + 70], 70, fill=hx("#e9b88a"), outline=hx("#111111"), width=6)
    x1 = lerp(160, W - 160, k)
    pts = [(lerp(160, x1, f / 30), y + math.sin(f * 0.9 + t * 3) * 14) for f in range(31)]
    d.line(pts, fill=hx(P["dato"]), width=14)
    d.ellipse([x1 - 20, y - 20, x1 + 20, y + 20], fill=hx(P["dato"]), outline=hx("#111111"), width=4)
    texto_centrado(d, W / 2, 800, a.get("grande", "≈ 1 mm"), 150 * max(pop(t, 0.1), 0.01), P["dato"], borde=10, color_borde="#111111")
    texto_centrado(d, W / 2, 920, a.get("sub", "POR DÍA"), 56 * max(pop(t, 0.2), 0.01), "#ffffff", media=True, borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1420, a["etiqueta"], pop(t, 0.5), tam=42)


def esc_pastillas(d, t, dur, P, a):
    rnd = random.Random(8)
    for i in range(14):
        s = pop(t, 0.1 + i * 0.06)
        if s <= 0.02:
            continue
        x, y = rnd.uniform(160, W - 160), rnd.uniform(750, 1400)
        ang = rnd.uniform(0, math.pi)
        dx, dy = math.cos(ang) * 60 * s, math.sin(ang) * 60 * s
        d.line([(x - dx, y - dy), (x, y)], fill=hx("#ffffff"), width=int(50 * s))
        d.line([(x, y), (x + dx, y + dy)], fill=hx(P["rojo"]), width=int(50 * s))
    etiqueta(d, W / 2, 1560, a.get("etiqueta", "DE POR VIDA"), pop(t, 0.6), fondo_c=P["dato"], tam=54)


def esc_logros(d, t, dur, P, a):
    figura(d, 250, 1500, 1.3, brazos=1.0, abrazo=0.5 + 0.5 * math.sin(t * 3))
    for i, txt in enumerate(a["items"]):
        s = pop(t, 0.2 + i * a.get("paso", 0.8))
        if s <= 0.02:
            continue
        y = 800 + i * 230
        d.rounded_rectangle([450, y - 75, 1010, y + 75], 30, fill=hx(P["dato"]), outline=hx("#111111"), width=5)
        texto_centrado(d, 730, y, "✓ " + txt if False else txt, 50 * s, "#111111", ancho_max=520)
        d.ellipse([420, y - 34, 488, y + 34], fill=hx("#ffffff"), outline=hx("#111111"), width=4)
        d.line([(436, y), (452, y + 18), (474, y - 18)], fill=hx("#1b9e3e"), width=8)


def esc_fecha(d, t, dur, P, a):
    s = pop(t, 0.0, 0.4)
    texto_centrado(d, W / 2, 720, a["anio"], 260 * max(s, 0.01), P["dato"], borde=14, color_borde="#111111")
    if a.get("figura") is not None:
        figura(d, W / 2, a.get("base", 1450), 1.5 * pop(t, 0.2), brazos=a["figura"])
    if a.get("texto"):
        etiqueta(d, W / 2, a.get("y_texto", 1540), a["texto"], pop(t, 0.4), tam=46)


# ---------------------------------------------------------------- escenas: continentes
SUDAMERICA = [(0.15, 0), (0.5, 0.02), (0.75, 0.18), (1.0, 0.3), (0.95, 0.45), (0.7, 0.65), (0.55, 0.9), (0.4, 1.2),
              (0.3, 1.45), (0.22, 1.4), (0.25, 1.1), (0.2, 0.8), (0.05, 0.55), (0, 0.3), (0.05, 0.12)]
AFRICA = [(0.25, 0), (0.6, 0), (0.8, 0.1), (1.0, 0.35), (1.05, 0.45), (0.9, 0.6), (0.85, 0.9), (0.7, 1.15), (0.55, 1.25),
          (0.45, 1.1), (0.4, 0.8), (0.33, 0.58), (0.12, 0.55), (0, 0.42), (0.05, 0.15)]


def continente(d, forma, x0, y0, esc, color, borde="#111111"):
    pts = [(x0 + px * esc, y0 + py * esc) for px, py in forma]
    d.polygon(pts, fill=hx(color), outline=hx(borde))
    d.line(pts + [pts[0]], fill=hx(borde), width=5)


def mesosaurio(d, cx, cy, s, t, color="#ff9f43"):
    if s <= 0.02:
        return
    ond = math.sin(t * 5) * 8 * s
    d.line([(cx - 120 * s, cy + ond), (cx - 40 * s, cy - ond), (cx + 60 * s, cy), (cx + 130 * s, cy - 6 * s)],
           fill=hx(color), width=int(30 * s), joint="curve")
    d.ellipse([cx + 110 * s, cy - 20 * s, cx + 170 * s, cy + 12 * s], fill=hx(color))
    d.ellipse([cx + 140 * s, cy - 14 * s, cx + 150 * s, cy - 4 * s], fill=hx("#111111"))
    for lx in (-40, 40):
        d.line([(cx + lx * s, cy + 10 * s), (cx + lx * s - 12 * s, cy + 40 * s)], fill=hx(color), width=int(10 * s))


def esc_continentes(d, t, dur, P, a):
    # junta: 1 = encajados (Pangea), 0 = separados (hoy). anima de 'desde' a 'hasta'
    k = ease_out((t - 0.3) / max(dur * 0.7, 0.6))
    j = lerp(a.get("desde", 0.0), a.get("hasta", 0.0), k)
    esc = a.get("esc", 320)
    cy = a.get("cy", 900)
    sep = lerp(260, 0, j)
    xs = W / 2 - esc * 1.0 - 8 - sep / 2
    xa = W / 2 - esc * 0.22 + sep / 2
    if j < 0.98:
        d.rectangle([0, cy - 120, W, cy + esc * 1.6 + 80], fill=hx("#1f6fb5", 90))
    continente(d, SUDAMERICA, xs, cy + esc * 0.2, esc, a.get("c1", "#7bc47f"))
    continente(d, AFRICA, xa, cy, esc, a.get("c2", "#e0b15a"))
    if a.get("fosiles"):
        s = pop(t, 0.6)
        mesosaurio(d, xs + esc * 0.55, cy + esc * 0.2 + esc * 0.75, 0.8 * s, t)
        mesosaurio(d, xa + esc * 0.62, cy + esc * 0.95, 0.8 * s, t)
    if a.get("flechas") and j < 0.5:
        for sg, x in ((-1, xs + esc * 0.3), (1, xa + esc * 0.8)):
            y = cy - 60
            d.line([(x, y), (x + sg * 120, y)], fill=hx(P["dato"]), width=12)
            d.polygon([(x + sg * 150, y), (x + sg * 115, y - 25), (x + sg * 115, y + 25)], fill=hx(P["dato"]))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1680), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_regla(d, t, dur, P, a):
    k = ease_out((t - 0.3) / max(dur * 0.7, 0.6))
    x0, y = 140, 1150
    d.rectangle([x0, y - 60, W - 140, y + 60], fill=hx("#f2d27a"), outline=hx("#111111"), width=5)
    for i in range(0, 41):
        x = x0 + i * (W - 280) / 40
        L = 45 if i % 10 == 0 else (30 if i % 5 == 0 else 18)
        d.line([(x, y - 60), (x, y - 60 + L)], fill=hx("#111111"), width=3)
    xf = x0 + (W - 280) * a.get("valor", 0.625) * k
    d.rectangle([x0, y + 75, xf, y + 105], fill=hx(P["dato"]))
    texto_centrado(d, W / 2, 820, a.get("grande", "≈ 2,5 cm"), 150 * max(pop(t, 0.1), 0.01), P["dato"], borde=10, color_borde="#111111")
    texto_centrado(d, W / 2, 950, a.get("sub", "CADA AÑO"), 56 * max(pop(t, 0.2), 0.01), "#ffffff", media=True, borde=5, color_borde="#111111")
    if a.get("mano"):  # uña
        cx, cy = W / 2, 1480
        d.rounded_rectangle([cx - 70, cy - 40, cx + 70, cy + 200], 60, fill=hx("#e9b88a"), outline=hx("#111111"), width=5)
        d.rounded_rectangle([cx - 48, cy - 20, cx + 48, cy + 70], 30, fill=hx("#ffe4e1"), outline=hx("#111111"), width=4)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1720, a["etiqueta"], pop(t, 0.5), tam=42)


def esc_cientifico(d, t, dur, P, a):
    persona(d, W / 2 - 180, 1500, 1.7 * pop(t, 0.05), "#5a6b8c")
    burbuja(d, W / 2 + 160, 880, 0.8 * pop(t, 0.4), a.get("dice", "¡SE MUEVEN!"))
    if a.get("risas"):
        for i, (x, y) in enumerate(((180, 700), (880, 1250), (230, 1050), (860, 1500))):
            texto_centrado(d, x, y, "JA JA", 60 * max(pop(t, 0.8 + i * 0.25), 0.01), P["rojo"], borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1680, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: agua dentro de la Tierra
def esc_tierra_corte(d, t, dur, P, a):
    cx, cy, R = W / 2, a.get("cy", 1150), 430
    capas = [(1.0, "#3a8f4a"), (0.93, "#c2552d"), (0.55, "#e8a33a"), (0.3, "#ffd84a")]
    for f, c in capas:
        r = R * f * pop(t, 0.05, 0.5)
        if r > 2:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx(c), outline=hx("#111111"), width=4)
    if t > 0.4:
        d.arc([cx - R - 12, cy - R - 12, cx + R + 12, cy + R + 12], 210, 330, fill=hx("#2b6fff"), width=26)
    if a.get("etiquetas") and t > 0.6:
        for txt, y in (("OCÉANO Y CORTEZA", cy - R - 60), ("MANTO", cy - R * 0.72), ("NÚCLEO", cy)):
            texto_centrado(d, cx, y, txt, 38, "#ffffff", borde=5, color_borde="#111111")
    if a.get("gotas"):
        for i in range(8):
            f = (t * 0.5 + i / 8) % 1
            ang = math.radians(250 + i * 5)
            r = lerp(R, R * 0.6, f)
            x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=hx("#7fd3ff"), outline=hx("#111111"), width=2)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44)


def esc_subduccion(d, t, dur, P, a):
    mar, y0 = 900, 980
    d.rectangle([0, mar, W, y0], fill=hx("#2b6fff"))
    d.polygon([(0, y0), (560, y0), (900, 1700), (0, 1700)], fill=hx("#6b4a3a"), outline=hx("#111111"))  # placa que se hunde
    d.polygon([(560, y0), (W, 820), (W, 1700), (900, 1700)], fill=hx("#8a6a4a"), outline=hx("#111111"))  # placa continental
    d.polygon([(780, 860), (860, 700), (940, 840)], fill=hx("#5a4a3a"), outline=hx("#111111"))  # volcán
    k = ease_out(t / max(dur * 0.6, 0.5))
    for i in range(10):  # agua que baja con la placa
        f = (t * 0.25 + i / 10) % 1
        x, y = lerp(150, 820, f), lerp(y0 + 20, 1620, f ** 1.4)
        d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=hx("#7fd3ff", 220), outline=hx("#111111"), width=2)
    if a.get("vapor"):
        for i in range(6):
            f = (t * 0.6 + i / 6) % 1
            x, y = 860 + math.sin(f * 8 + i) * 30, lerp(690, 520, f)
            r = 20 + 30 * f
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#ffffff", int(160 * (1 - f))))
        d.line([(820, 1500), (860, 760)], fill=hx(P["rojo"]), width=10)
    texto_centrado(d, 280, 1100, "PLACA", 40 * max(k, 0.01), "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1760), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44)


def esc_roca(d, t, dur, P, a):
    cx, cy = W / 2, 1150
    rnd = random.Random(2)
    pts = [(cx + math.cos(i / 10 * 2 * math.pi) * rnd.uniform(260, 330), cy + math.sin(i / 10 * 2 * math.pi) * rnd.uniform(200, 260)) for i in range(10)]
    d.polygon(pts, fill=hx("#3f6b4f"), outline=hx("#111111"))
    d.line(pts + [pts[0]], fill=hx("#111111"), width=6)
    k = clamp((t - 0.3) / max(dur * 0.7, 0.6))
    for i in range(18):
        x, y = cx + rnd.uniform(-220, 220), cy + rnd.uniform(-160, 160)
        s = clamp(k * 18 - i)
        if s > 0:
            r = 18 * s
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#7fd3ff"), outline=hx("#111111"), width=2)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1520, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_oceanos(d, t, dur, P, a):
    for i, (x, txt) in enumerate(((W / 2 - 230, a.get("izq", "OCÉANOS")), (W / 2 + 230, a.get("der", "MANTO")))):
        s = pop(t, 0.2 + i * 0.5)
        r = 190 * s
        if r > 2:
            d.ellipse([x - r, 1100 - r, x + r, 1100 + r], fill=hx("#2b6fff" if i == 0 else "#c2552d"), outline=hx("#111111"), width=6)
            for k in range(3):
                yy = 1100 - 40 + k * 40
                d.arc([x - r * 0.6, yy - 20, x + r * 0.6, yy + 20], 0, 180, fill=hx("#7fd3ff"), width=6)
            texto_centrado(d, x, 1360, txt, 48 * s, "#ffffff", borde=5, color_borde="#111111")
    texto_centrado(d, W / 2, 1100, a.get("signo", "≈"), 140 * max(pop(t, 0.9), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 750, a["etiqueta"], pop(t, 0.3), tam=44)


# ---------------------------------------------------------------- escenas: xoloitzcuintle
def xolo(d, cx, cy, s, t, mira=1, color="#4a4a52"):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(5 * s))
    paso = math.sin(t * 6) * 14 * s
    for lx, ph in ((-110, 1), (-70, -1), (90, -1), (130, 1)):
        x = cx + m * lx * s
        d.line([(x, cy + 40 * s), (x + ph * paso * 0.5, cy + 190 * s)], fill=hx(color), width=int(26 * s))
    d.line([(cx - m * 150 * s, cy - 10 * s), (cx - m * 230 * s, cy - 90 * s + paso)], fill=hx(color), width=int(14 * s))  # cola
    d.rounded_rectangle([cx - 170 * s, cy - 70 * s, cx + 170 * s, cy + 70 * s], 60 * s, fill=hx(color), outline=hx("#111111"), width=lw)
    d.line([(cx + m * 130 * s, cy - 40 * s), (cx + m * 190 * s, cy - 150 * s)], fill=hx(color), width=int(60 * s))  # cuello
    hxx, hy = cx + m * 215 * s, cy - 190 * s
    d.ellipse([hxx - 70 * s, hy - 55 * s, hxx + 70 * s, hy + 55 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    d.polygon([(hxx + m * 50 * s, hy - 10 * s), (hxx + m * 140 * s, hy + 20 * s), (hxx + m * 50 * s, hy + 45 * s)], fill=hx(color), outline=hx("#111111"))
    for ex in (-40, 25):  # orejas grandes
        d.polygon([(hxx + m * ex * s - 25 * s, hy - 40 * s), (hxx + m * ex * s + 25 * s, hy - 40 * s), (hxx + m * ex * s, hy - 150 * s)],
                  fill=hx(color), outline=hx("#111111"))
    d.ellipse([hxx + m * 25 * s - 10 * s, hy - 20 * s, hxx + m * 25 * s + 10 * s, hy], fill=hx("#ffd84a"))
    d.ellipse([hxx + m * 135 * s - 9 * s, hy + 12 * s, hxx + m * 135 * s + 9 * s, hy + 30 * s], fill=hx("#111111"))


def alma(d, cx, cy, s, t, alfa=200):
    if s <= 0.02:
        return
    fl = math.sin(t * 3) * 12 * s
    d.ellipse([cx - 60 * s, cy - 150 * s + fl, cx + 60 * s, cy - 30 * s + fl], fill=hx("#e8f4ff", alfa))
    d.polygon([(cx - 60 * s, cy - 90 * s + fl), (cx + 60 * s, cy - 90 * s + fl), (cx + 40 * s, cy + 60 * s + fl),
               (cx, cy + 30 * s + fl), (cx - 40 * s, cy + 60 * s + fl)], fill=hx("#e8f4ff", alfa))
    for ex in (-22, 22):
        d.ellipse([cx + ex * s - 9 * s, cy - 105 * s + fl, cx + ex * s + 9 * s, cy - 85 * s + fl], fill=hx("#1b1b2b"))


def rio(d, y, t, h=240, color="#2b5fa8"):
    d.rectangle([0, y, W, y + h], fill=hx(color))
    for i in range(8):
        x = ((t * 80 + i * 160) % (W + 200)) - 100
        d.arc([x - 60, y + 40 + (i % 3) * 60, x + 60, y + 80 + (i % 3) * 60], 200, 340, fill=hx("#9fc3ff"), width=5)


def esc_cruce(d, t, dur, P, a):
    rio(d, 1200, t)
    d.rectangle([0, 1440, W, H], fill=hx("#3a2a1f"))
    k = ease_out((t - 0.3) / max(dur * 0.8, 0.6))
    x = lerp(-150, W - 260, k) if a.get("cruza", True) else W / 2 - 100
    xolo(d, x, 1260, 0.75, t, color=a.get("color", "#b0603a"))
    if a.get("alma", True):
        alma(d, x + 40, 1060, 0.8, t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_niveles(d, t, dur, P, a):
    n = a.get("n", 9)
    for i in range(n):
        s = pop(t, 0.1 + i * a.get("paso", 0.15))
        if s <= 0.02:
            continue
        y = 640 + i * 105
        w = (820 - i * 50) * s
        d.rounded_rectangle([W / 2 - w / 2, y, W / 2 + w / 2, y + 85], 20, fill=hx(P["dato"] if i == n - 1 else "#3b2a5a"), outline=hx("#111111"), width=4)
        texto_centrado(d, W / 2, y + 43, f"NIVEL {i + 1}" if i < n - 1 else a.get("ultimo", "MICTLÁN"), 40 * s, "#ffffff" if i < n - 1 else "#111111")
    if a.get("alma"):
        k = clamp(t / max(dur, 0.1))
        alma(d, W / 2 + 330, 680 + k * 850, 0.5, t)


def esc_perros(d, t, dur, P, a):
    datos = [("#f2f2ee", "BLANCO", "NO"), ("#1b1b1b", "NEGRO", "NO"), ("#b0603a", "BERMEJO", "SÍ")]
    for i, (c, nom, res) in enumerate(datos):
        s = pop(t, 0.2 + i * a.get("paso", 0.8))
        if s <= 0.02:
            continue
        y = 760 + i * 330
        xolo(d, W / 2 - 160, y + 90, 0.45 * s, t + i, color=c if c != "#1b1b1b" else "#2a2a2a")
        texto_centrado(d, W / 2 + 230, y + 20, nom, 52 * s, "#ffffff", borde=5, color_borde="#111111")
        texto_centrado(d, W / 2 + 230, y + 95, res, 80 * s, P["dato"] if res == "SÍ" else P["rojo"], borde=6, color_borde="#111111")


def cempasuchil(d, cx, cy, s):
    for i in range(10):
        ang = i / 10 * 2 * math.pi
        x, y = cx + math.cos(ang) * 22 * s, cy + math.sin(ang) * 22 * s
        d.ellipse([x - 20 * s, y - 20 * s, x + 20 * s, y + 20 * s], fill=hx("#ff9f1a"), outline=hx("#b35900"))
    d.ellipse([cx - 18 * s, cy - 18 * s, cx + 18 * s, cy + 18 * s], fill=hx("#ffcf3f"))


def esc_altar(d, t, dur, P, a):
    d.rectangle([140, 1300, W - 140, 1360], fill=hx("#7a3e9d"), outline=hx("#111111"), width=4)
    d.rectangle([220, 1100, W - 220, 1300], fill=hx("#9b59b6"), outline=hx("#111111"), width=4)
    for i in range(7):
        cempasuchil(d, 200 + i * 113, 1330, 0.9 * pop(t, 0.1 + i * 0.08))
    for x in (300, W - 300):
        d.rectangle([x - 18, 980, x + 18, 1100], fill=hx("#f2efe6"), outline=hx("#111111"), width=3)
        fl = math.sin(t * 9 + x) * 6
        d.ellipse([x - 16, 935 + fl, x + 16, 985], fill=hx("#ffcf3f"))
    xolo(d, W / 2 - 60, 1520, 0.6 * pop(t, 0.4), t, color="#4a4a52")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 760, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46)


def esc_entierro(d, t, dur, P, a):
    d.rectangle([0, 900, W, H], fill=hx("#5a3e2b"))
    for i in range(20):
        rnd = random.Random(i)
        x, y = rnd.uniform(0, W), rnd.uniform(930, 1800)
        d.ellipse([x - 8, y - 5, x + 8, y + 5], fill=hx("#3e2a1c"))
    k = ease_out((t - 0.3) / 1.2)
    d.rounded_rectangle([200, 1150, W - 200, 1550], 40, fill=hx("#3e2a1c", int(255 * k)), outline=hx("#f2efe6", int(255 * k)), width=5)
    xolo(d, W / 2 - 40, 1360, 0.6 * k, t * 0, color="#b0603a")
    if a.get("lupa"):
        x, y = W / 2 + 260, 1000
        d.ellipse([x - 90, y - 90, x + 90, y + 90], outline=hx("#ffffff"), width=14)
        d.line([(x + 60, y + 60), (x + 160, y + 160)], fill=hx("#ffffff"), width=20)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 720, a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: hormigas tejedoras
def hormiga(d, cx, cy, s, t, ang=0.0, color="#d9822b", larva=False):
    if s <= 0.02:
        return
    ca, sa = math.cos(ang), math.sin(ang)
    P_ = lambda x, y: (cx + (x * ca - y * sa) * s, cy + (x * sa + y * ca) * s)
    lw = max(2, int(4 * s))
    for k, lx in enumerate((-10, 8, 26)):  # patas
        mv = math.sin(t * 12 + k) * 8
        for sg in (-1, 1):
            d.line([P_(lx, 0), P_(lx - 18 + mv, sg * 45), P_(lx - 26 + mv, sg * 62)], fill=hx("#3a2410"), width=lw)
    for x, r in ((-55, 30), (5, 20), (52, 24)):  # abdomen, tórax, cabeza
        x0, y0 = P_(x, 0)
        d.ellipse([x0 - r * s, y0 - r * 0.8 * s, x0 + r * s, y0 + r * 0.8 * s], fill=hx(color), outline=hx("#3a2410"), width=lw)
    for sg in (-1, 1):
        d.line([P_(70, sg * 8), P_(100, sg * 30)], fill=hx("#3a2410"), width=lw)
    if larva:
        x0, y0 = P_(98, 0)
        d.ellipse([x0 - 28 * s, y0 - 16 * s, x0 + 28 * s, y0 + 16 * s], fill=hx("#f6f1e1"), outline=hx("#3a2410"), width=lw)


def hoja(d, cx, cy, s, ang=0.0, color="#4f9a3f"):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for k in range(21):
        f = k / 20
        x = lerp(-1, 1, f) * 230 * s
        y = math.sin(math.pi * f) * 110 * s
        pts.append((x, y))
    for k in range(20, -1, -1):
        f = k / 20
        pts.append((lerp(-1, 1, f) * 230 * s, -math.sin(math.pi * f) * 110 * s))
    pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    d.polygon(pts, fill=hx(color), outline=hx("#1f4a1a"))
    d.line([(cx - 220 * s * ca, cy - 220 * s * sa), (cx + 220 * s * ca, cy + 220 * s * sa)], fill=hx("#2e6b2a"), width=max(2, int(5 * s)))


def esc_hojas(d, t, dur, P, a):
    k = ease_out((t - 0.3) / max(dur * 0.8, 0.6)) if a.get("juntar") else a.get("k", 0.0)
    gap = lerp(260, 40, k)
    hoja(d, W / 2, 1150 - gap / 2 - 110, 1.4, 0)
    hoja(d, W / 2, 1150 + gap / 2 + 110, 1.4, 0, "#5aab48")
    if a.get("cadena"):
        for i in range(4):
            x = W / 2 - 300 + i * 200
            hormiga(d, x, 1150, 0.95, t + i, ang=math.pi / 2)
    if a.get("seda"):
        for i in range(int(8 * k) + 1):
            x = W / 2 - 280 + i * 70
            d.line([(x, 1150 - gap / 2 - 5), (x + 30, 1150 + gap / 2 + 5)], fill=hx("#ffffff", 220), width=4)
        hormiga(d, W / 2 - 300 + 560 * (t * 0.3 % 1), 1150, 0.6, t, ang=0, larva=True)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1680), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_larva(d, t, dur, P, a):
    hormiga(d, W / 2 - 120, 1150, 2.2 * pop(t, 0.05), t, ang=0, larva=True)
    k = clamp((t - 0.6) / 1.5)
    x0, y0 = W / 2 - 120 + 98 * 2.2 + 60, 1150
    for i in range(3):
        pts = [(x0 + f * 300 * k, y0 + math.sin(f * 9 + t * 4 + i) * 20 + (i - 1) * 18) for f in [j / 20 for j in range(21)]]
        d.line(pts, fill=hx("#ffffff", 230), width=5)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, 1520, a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_nido(d, t, dur, P, a):
    d.rectangle([W / 2 - 30, 1250, W / 2 + 30, 1800], fill=hx("#6b4a2a"), outline=hx("#111111"), width=4)
    s = pop(t, 0.1, 0.6)
    for i in range(14):
        ang = i / 14 * 2 * math.pi
        hoja(d, W / 2 + math.cos(ang) * 150 * s, 1050 + math.sin(ang) * 120 * s, 0.55 * max(s, 0.01), ang + 0.4, "#4f9a3f" if i % 2 else "#5aab48")
    rnd = random.Random(3)
    for i in range(int(a.get("n", 10))):
        ang = rnd.uniform(0, 2 * math.pi) + t * 0.6
        hormiga(d, W / 2 + math.cos(ang) * 300, 1050 + math.sin(ang) * 240, 0.35, t + i, ang=ang + math.pi / 2)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1640), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_naranjo(d, t, dur, P, a):
    d.rectangle([W / 2 - 40, 1250, W / 2 + 40, 1750], fill=hx("#6b4a2a"), outline=hx("#111111"), width=4)
    d.ellipse([W / 2 - 360, 720, W / 2 + 360, 1330], fill=hx("#2e7d32"), outline=hx("#111111"), width=5)
    rnd = random.Random(7)
    for i in range(12):
        x, y = rnd.uniform(W / 2 - 280, W / 2 + 280), rnd.uniform(800, 1250)
        r = 34 * pop(t, 0.2 + i * 0.05)
        if r > 2:
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#ff9f1a"), outline=hx("#b35900"), width=3)
    for i in range(6):
        f = (t * 0.25 + i / 6) % 1
        hormiga(d, W / 2, lerp(1720, 1280, f), 0.3, t + i, ang=-math.pi / 2)
    if a.get("plaga"):
        k = clamp((t - 0.8) / 1.5)
        for i in range(5):
            x, y = W / 2 - 250 + i * 120, 900 + (i % 2) * 200
            d.ellipse([x - 22, y - 14, x + 22, y + 14], fill=hx("#9acd32", int(255 * (1 - k))), outline=hx("#111111", int(255 * (1 - k))))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: montañas
def montana(d, cx, base, alto, ancho, color="#7a6a5a", nieve=True):
    d.polygon([(cx - ancho / 2, base), (cx, base - alto), (cx + ancho / 2, base)], fill=hx(color), outline=hx("#111111"))
    if nieve and alto > 60:
        f = 0.25
        d.polygon([(cx - ancho / 2 * f, base - alto * (1 - f)), (cx, base - alto), (cx + ancho / 2 * f, base - alto * (1 - f)),
                   (cx + ancho * 0.05, base - alto * (1 - f) + 30), (cx - ancho * 0.05, base - alto * (1 - f) + 20)], fill=hx("#f4f6fb"))


def esc_everest(d, t, dur, P, a):
    k = ease_out((t - 0.2) / max(dur * 0.6, 0.6))
    base = a.get("base", 1650)
    montana(d, W / 2 - 300, base, 380 * k, 600, "#6a5c4f")
    montana(d, W / 2 + 330, base, 440 * k, 620, "#6a5c4f")
    montana(d, W / 2, base, a.get("alto", 820) * k, 760, "#8a7a6a")
    if a.get("regla", True):
        x = 120
        d.line([(x, base), (x, base - a.get("alto", 820) * k)], fill=hx(P["dato"]), width=8)
        d.text((x + 20, base - a.get("alto", 820) * k), f"{int(8849 * ease_out((t - 0.2) / 0.9)):,} m".replace(",", "."), font=fuente(54), fill=hx(P["dato"]), anchor="lm",
               stroke_width=5, stroke_fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_hundir(d, t, dur, P, a):
    k = ease_out((t - 0.3) / max(dur * 0.7, 0.6))
    manto = 1250
    d.rectangle([0, manto, W, H], fill=hx("#c2552d"))
    for i in range(6):
        y = manto + 80 + i * 90
        d.arc([100 + (i % 2) * 200, y - 30, 500 + (i % 2) * 200, y + 30], 0, 180, fill=hx("#e07a4a"), width=6)
    hund = 160 * k
    d.polygon([(W / 2 - 330, manto - 40 + hund * 0.3), (W / 2 + 330, manto - 40 + hund * 0.3), (W / 2 + 250, manto + 120 + hund), (W / 2 - 250, manto + 120 + hund)],
              fill=hx("#6a5c4f"), outline=hx("#111111"))  # raíz de la corteza
    montana(d, W / 2, manto - 40 + hund * 0.3, 560, 660, "#8a7a6a")
    for sg in (-1, 1):
        x = W / 2 + sg * 420
        d.line([(x, 800), (x, 1050)], fill=hx(P["dato"]), width=12)
        d.polygon([(x - 28, 1040), (x + 28, 1040), (x, 1090)], fill=hx(P["dato"]))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_erosion(d, t, dur, P, a):
    k = clamp((t - 0.2) / max(dur, 0.5))
    montana(d, W / 2, 1600, lerp(760, 620, k), 820, "#8a7a6a")
    rnd = random.Random(5)
    for i in range(40):
        x = rnd.uniform(80, W - 80)
        y = (rnd.uniform(500, 1600) + t * 700) % 1100 + 500
        d.line([(x, y), (x - 8, y + 34)], fill=hx("#9fc3ff", 200), width=4)
    for i in range(6):
        f = (t * 0.4 + i / 6) % 1
        x = lerp(W / 2 + 60, W / 2 + 380, f)
        y = lerp(1100, 1580, f)
        d.ellipse([x - 16, y - 12, x + 16, y + 12], fill=hx("#5a4a3a"), outline=hx("#111111"))
    d.line([(W / 2 + 40, 1100), (W / 2 + 200, 1350), (W / 2 + 420, 1600)], fill=hx("#2b6fff"), width=14)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1720), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_marte(d, t, dur, P, a):
    k = ease_out((t - 0.2) / max(dur * 0.7, 0.6))
    base = a.get("base", 1600)
    d.rectangle([0, base, W, base + 30], fill=hx("#6a5c4f"))
    montana(d, 260, base, 250 * k, 260, "#8a7a6a")
    texto_centrado(d, 260, base + 70, "EVEREST", 40, "#ffffff", borde=4, color_borde="#111111")
    alto = 250 * 2.8 * k
    d.polygon([(380, base), (520, base - alto), (900, base - alto), (1040, base)], fill=hx("#c4552d"), outline=hx("#111111"))
    d.ellipse([620, base - alto - 20, 800, base - alto + 20], fill=hx("#8a3a1d"), outline=hx("#111111"))
    texto_centrado(d, 710, base + 70, "OLIMPO (MARTE)", 40, P["rojo"], borde=4, color_borde="#111111")
    r = 90
    d.ellipse([60, 560, 60 + 2 * r, 560 + 2 * r], fill=hx("#c4552d"), outline=hx("#111111"), width=4)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_maunakea(d, t, dur, P, a):
    mar, fondo_m = 1200, 1560
    k = ease_out((t - 0.2) / max(dur * 0.7, 0.6))
    d.rectangle([0, mar, W, fondo_m], fill=hx("#2b6fff", 170))
    d.rectangle([0, fondo_m, W, H], fill=hx("#3a2a1f"))
    d.rectangle([0, mar, 470, fondo_m], fill=hx("#5a4a3a"))
    top = fondo_m - 612 * k
    d.polygon([(560, fondo_m), (800, top), (1040, fondo_m)], fill=hx("#4a3f36"), outline=hx("#111111"))
    montana(d, 240, mar, 530 * k, 420, "#8a7a6a")
    texto_centrado(d, 240, mar + 50, "EVEREST", 40, "#ffffff", borde=4, color_borde="#111111")
    texto_centrado(d, 800, fondo_m + 50, "MAUNA KEA", 40, P["dato"], borde=4, color_borde="#111111")
    d.line([(1050, fondo_m), (1050, top)], fill=hx(P["dato"]), width=8)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: delfín rosado
def delfin(d, cx, cy, s, t, mira=1, color="#f29bb8"):
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 3) * 14 * s
    lw = max(2, int(5 * s))
    cuerpo = []
    for k in range(21):
        f = k / 20
        cuerpo.append((cx + m * lerp(220, -260, f) * s, cy - 85 * s * math.sin(math.pi * min(1, f * 1.1 + 0.05)) + ond * f))
    for k in range(20, -1, -1):
        f = k / 20
        cuerpo.append((cx + m * lerp(220, -260, f) * s, cy + 70 * s * math.sin(math.pi * min(1, f * 1.1 + 0.05)) + ond * f))
    d.polygon(cuerpo, fill=hx(color), outline=hx("#111111"))
    d.line([(cx + m * 210 * s, cy - 10 * s), (cx + m * 330 * s, cy + 5 * s), (cx + m * 215 * s, cy + 25 * s)], fill=hx("#111111"), width=lw)
    d.polygon([(cx + m * 210 * s, cy - 12 * s), (cx + m * 330 * s, cy + 5 * s), (cx + m * 215 * s, cy + 25 * s)], fill=hx(color))
    d.ellipse([cx + m * 140 * s - 70 * s, cy - 95 * s, cx + m * 140 * s + 70 * s, cy + 15 * s], fill=hx(color))  # melón
    d.ellipse([cx + m * 160 * s - 8 * s, cy - 30 * s, cx + m * 160 * s + 8 * s, cy - 14 * s], fill=hx("#111111"))
    xc, yc = cx - m * 260 * s, cy + ond
    d.polygon([(xc, yc), (xc - m * 90 * s, yc - 70 * s), (xc - m * 50 * s, yc), (xc - m * 90 * s, yc + 70 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(cx - m * 20 * s, cy - 80 * s), (cx - m * 80 * s, cy - 130 * s), (cx - m * 90 * s, cy - 70 * s)], fill=hx(color), outline=hx("#111111"))


def sombrero(d, cx, top, s, color="#f2efe6"):
    d.ellipse([cx - 90 * s, top + 40 * s, cx + 90 * s, top + 70 * s], fill=hx(color), outline=hx("#111111"), width=3)
    d.rounded_rectangle([cx - 52 * s, top - 30 * s, cx + 52 * s, top + 58 * s], 16 * s, fill=hx(color), outline=hx("#111111"), width=3)
    d.rectangle([cx - 52 * s, top + 30 * s, cx + 52 * s, top + 46 * s], fill=hx("#c2185b"))


def esc_delfin(d, t, dur, P, a):
    agua(d, a.get("agua", 1000), t, "#6b4a2a", 200)
    delfin(d, W / 2, a.get("y", 1250) + math.sin(t * 2) * 20, a.get("s", 1.3) * pop(t, 0.05, 0.5), t, mira=a.get("mira", 1),
           color=a.get("color", "#f29bb8"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_transforma(d, t, dur, P, a):
    k = clamp((t - a.get("cambio", 1.0)) / 0.6)
    agua(d, 1500, t, "#6b4a2a", 200)
    if k < 1:
        delfin(d, W / 2, 1300 - 200 * k, 1.1 * (1 - k), t)
    if k > 0:
        persona(d, W / 2, 1500, 1.7 * k, "#f2efe6")
        sombrero(d, W / 2, 1500 - 330 * 1.7 * k - 40 * k, 1.5 * k)
    for i in range(10):  # destellos
        if 0.05 < k < 0.95:
            ang = i / 10 * 2 * math.pi + t * 3
            x, y = W / 2 + math.cos(ang) * 300, 1150 + math.sin(ang) * 300
            d.regular_polygon((x, y, 22), 4, rotation=45, fill=hx("#fff36b"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_fiesta(d, t, dur, P, a):
    for i in range(12):  # banderines
        x = 40 + i * 90
        col = ("#ff4a6a", "#ffcf3f", "#4ad6ff", "#7ed957")[i % 4]
        d.polygon([(x, 640), (x + 80, 640), (x + 40, 720)], fill=hx(col), outline=hx("#111111"))
    d.line([(40, 640), (W - 40, 640)], fill=hx("#ffffff"), width=4)
    for i, (x, c) in enumerate(((W / 2 - 280, "#ffcf3f"), (W / 2 + 280, "#4ad6ff"))):
        persona(d, x, 1500 + math.sin(t * 6 + i) * 10, 1.2, c)
    persona(d, W / 2, 1520, 1.5, "#f2efe6")
    sombrero(d, W / 2, 1520 - 330 * 1.5 - 40, 1.3)
    for i in range(5):  # notas
        f = (t * 0.5 + i / 5) % 1
        x, y = 200 + i * 170, lerp(1250, 800, f)
        d.ellipse([x - 18, y - 12, x + 18, y + 12], fill=hx("#ffffff", int(255 * (1 - f))))
        d.line([(x + 16, y), (x + 16, y - 60)], fill=hx("#ffffff", int(255 * (1 - f))), width=5)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1680), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_alerta(d, t, dur, P, a):
    agua(d, 1150, t, "#6b4a2a", 200)
    delfin(d, W / 2, 1350, 1.0, t, color="#f29bb8")
    s = pop(t, 0.3, 0.4)
    if s > 0.02:
        d.regular_polygon((W / 2, 820, 160 * s), 3, fill=hx(P["rojo"]), outline=hx("#111111"))
        texto_centrado(d, W / 2, 845, "!", 160 * s, "#ffffff")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1640), a["etiqueta"], pop(t, 0.6), fondo_c=P["rojo"], texto_c="#ffffff", tam=48, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: T. rex
def trex(d, cx, base, s, t, mira=1, color="#5f8f4e", paso=True, boca=0.0):
    """T. rex de perfil (plano). cx = centro, base = suelo, s=1 -> ~620 px de largo."""
    if s <= 0.02:
        return
    def P_(x, y):
        return (cx + mira * x * s, base - y * s)
    lw = max(2, int(5 * s))
    fase = math.sin(t * 6) if paso else 0
    # piernas (detrás y delante)
    for k, (dx, ph) in enumerate(((-20, 1), (20, -1))):
        col = hx("#4a7340" if k == 0 else color)
        sw = 35 * fase * ph
        d.polygon([P_(dx - 45, 250), P_(dx + 45, 250), P_(dx + 30 + sw * 0.5, 120), P_(dx + 20 + sw, 0), P_(dx - 15 + sw, 0), P_(dx - 25 + sw * 0.5, 120)],
                  fill=col, outline=hx("#111111"))
        d.polygon([P_(dx - 20 + sw, 0), P_(dx + 50 + sw, 0), P_(dx + 50 + sw, 18), P_(dx - 20 + sw, 18)], fill=col, outline=hx("#111111"))
    # cola + cuerpo
    cuerpo = [P_(-330, 300), P_(-150, 330), P_(40, 360), P_(130, 380), P_(170, 400), P_(175, 330),
              P_(120, 270), P_(40, 230), P_(-80, 230), P_(-200, 260), P_(-330, 290)]
    d.polygon(cuerpo, fill=hx(color), outline=hx("#111111"))
    # cabeza
    ab = 40 * boca
    d.polygon([P_(140, 420), P_(200, 450), P_(330, 440), P_(345, 405), P_(260, 390), P_(170, 370)], fill=hx(color), outline=hx("#111111"))
    d.polygon([P_(175, 375), P_(260, 388 - ab), P_(330, 385 - ab), P_(320, 365 - ab), P_(190, 345)], fill=hx(color), outline=hx("#111111"))
    for i in range(5):  # dientes
        x = 215 + i * 24
        d.polygon([P_(x, 392), P_(x + 10, 376), P_(x + 20, 392)], fill=hx("#f4f1e6"))
    e = P_(225, 430)
    r = 12 * s
    d.ellipse([e[0] - r, e[1] - r, e[0] + r, e[1] + r], fill=hx("#ffcc00"), outline=hx("#111111"), width=max(1, lw // 2))
    d.ellipse([e[0] - r * 0.4, e[1] - r * 0.8, e[0] + r * 0.4, e[1] + r * 0.8], fill=hx("#111111"))
    # bracito
    d.line([P_(130, 300), P_(165, 280), P_(180, 290)], fill=hx("#4a7340"), width=max(3, int(14 * s)))
    # manchas
    for x, y in ((-120, 290), (-30, 300), (60, 320)):
        q = P_(x, y)
        d.ellipse([q[0] - 18 * s, q[1] - 10 * s, q[0] + 18 * s, q[1] + 10 * s], fill=hx("#4a7340"))


def esc_trex(d, t, dur, P, a):
    suelo(d, a.get("suelo", 1500), "#5a4a3a")
    s = a.get("s", 1.3) * pop(t, 0.05, 0.5)
    trex(d, a.get("x", W / 2 - 40), a.get("suelo", 1500), s, t, paso=a.get("paso", False), boca=0.5 + 0.5 * math.sin(t * 2) if a.get("ruge") else 0)
    if a.get("persona"):
        figura(d, a.get("x_persona", 920), a.get("suelo", 1500), 0.55 * pop(t, 0.5), brazos=1.0)
        texto_centrado(d, a.get("x_persona", 920), a.get("suelo", 1500) + 60, "TÚ", 44, "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_carrera(d, t, dur, P, a):
    """Persecución: el T. rex corre detrás de la persona. a: vel_trex, vel_tu, gana ('tu'|'trex')."""
    y = a.get("suelo", 1450)
    suelo(d, y, "#5a4a3a")
    for i in range(8):  # líneas de velocidad
        x = (W - (t * 900 + i * 180) % (W + 200))
        d.line([(x, y - 80 - i * 30), (x + 120, y - 80 - i * 30)], fill=hx("#ffffff", 90), width=6)
    k = ease_out(t / 1.2)
    sep = a.get("sep", 420)
    xt = lerp(-200, W / 2 - sep / 2 - 60, k)
    trex(d, xt, y, 0.9, t * 1.6)
    xp = xt + sep + 120
    figura(d, xp, y, 0.6, brazos=1.0, abrazo=0.5 + 0.5 * math.sin(t * 10))
    d.text((xt, y + 80), a.get("vel_trex", "~20 km/h"), font=fuente(52), fill=hx(P["rojo"]), anchor="mm", stroke_width=5, stroke_fill=hx("#111111"))
    d.text((xp, y + 80), a.get("vel_tu", "TÚ"), font=fuente(52), fill=hx(P["dato"]), anchor="mm", stroke_width=5, stroke_fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_vista(d, t, dur, P, a):
    """Cabeza de T. rex vista desde arriba con los dos conos de visión que se cruzan."""
    cx, cy = W / 2, a.get("y", 1350)
    k = ease_out((t - 0.2) / 0.8)
    L = 700 * k
    for sg in (-1, 1):
        ang0 = math.radians(-90 + sg * 12)
        d.polygon([(cx + sg * 70, cy - 120), (cx + sg * 70 + L * math.cos(ang0 - 0.33), cy - 120 + L * math.sin(ang0 - 0.33)),
                   (cx + sg * 70 + L * math.cos(ang0 + 0.33), cy - 120 + L * math.sin(ang0 + 0.33))], fill=hx(P["dato"], 70))
    # cabeza (vista superior)
    d.polygon([(cx - 150, cy + 200), (cx - 120, cy - 60), (cx - 60, cy - 220), (cx + 60, cy - 220), (cx + 120, cy - 60), (cx + 150, cy + 200)],
              fill=hx("#5f8f4e"), outline=hx("#111111"))
    for sg in (-1, 1):
        d.ellipse([cx + sg * 80 - 22, cy - 90 - 22, cx + sg * 80 + 22, cy - 90 + 22], fill=hx("#ffcc00"), outline=hx("#111111"), width=4)
        d.ellipse([cx + sg * 80 - 8, cy - 90 - 16, cx + sg * 80 + 8, cy - 90 + 16], fill=hx("#111111"))
    if a.get("figura"):
        figura(d, cx, cy - 560, 0.4 * pop(t, 0.9), brazos=1.0)
    if a.get("grande"):
        texto_centrado(d, cx, a.get("y_grande", 640), a["grande"], 150 * max(pop(t, 0.6), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1660), a["etiqueta"], pop(t, 0.7), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_esconder(d, t, dur, P, a):
    """Persona quieta detrás de un arbusto y el T. rex olfateando / mirando."""
    y = a.get("suelo", 1480)
    suelo(d, y, "#2e5e2a")
    trex(d, lerp(-150, 300, ease_out(t / 1.5)), y, 0.95, t, paso=t < 1.5, mira=1)
    figura(d, 860, y, 0.6, brazos=1.0)
    for i, (dx, r) in enumerate(((-90, 90), (0, 110), (90, 90))):
        d.ellipse([820 + dx - r, y - 150 - r * 0.8, 820 + dx + r, y - 150 + r * 0.8], fill=hx("#3f8a3a"), outline=hx("#111111"), width=4)
    s = pop(t, 1.4, 0.4)
    if s > 0.02:
        texto_centrado(d, 720, y - 520, "?", 160 * s, P["rojo"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["rojo"]), texto_c="#ffffff", tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: Titán
def saturno(d, cx, cy, r):
    if r <= 2:
        return
    d.ellipse([cx - r * 2.1, cy - r * 0.5, cx + r * 2.1, cy + r * 0.5], outline=hx("#d8c49a"), width=max(2, int(r * 0.12)))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#e3c27a"), outline=hx("#111111"), width=4)
    for i in (-0.4, 0.0, 0.4):
        d.chord([cx - r * 0.98, cy + i * r - r * 0.08, cx + r * 0.98, cy + i * r + r * 0.08], 0, 360, fill=hx("#c9a25e"))
    d.arc([cx - r * 2.1, cy - r * 0.5, cx + r * 2.1, cy + r * 0.5], 0, 180, fill=hx("#d8c49a"), width=max(2, int(r * 0.12)))


def luna_titan(d, cx, cy, r):
    if r <= 2:
        return
    d.ellipse([cx - r * 1.12, cy - r * 1.12, cx + r * 1.12, cy + r * 1.12], fill=hx("#e8a845", 90))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#d98a2b"), outline=hx("#111111"), width=4)
    d.chord([cx - r, cy - r, cx + r, cy + r], 200, 340, fill=hx("#e8a845"))


def esc_titan(d, t, dur, P, a):
    rnd = random.Random(4)
    for i in range(70):
        x, y = rnd.random() * W, rnd.random() * H
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hx("#ffffff", 120))
    saturno(d, a.get("x_saturno", 330), a.get("y_saturno", 900), 210 * pop(t, 0.05, 0.5))
    luna_titan(d, a.get("x_titan", 800), a.get("y_titan", 1250), 120 * pop(t, 0.4, 0.5))
    texto_centrado(d, a.get("x_titan", 800), a.get("y_titan", 1250) + 180, "TITÁN", 52, P["dato"], borde=5, color_borde="#111111")
    if a.get("tierra"):
        r = 130 * pop(t, 0.8)
        if r > 2:
            x, y = 300, 1350
            d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#2b6fff"), outline=hx("#111111"), width=4)
            d.chord([x - r, y - r, x + r, y + r], 120, 250, fill=hx("#3fa34d"))
            texto_centrado(d, x, y + 180, "LA LUNA", 44, "#ffffff", borde=4, color_borde="#111111") if a.get("tierra") == "luna" else None
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.6), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_comparar_lunas(d, t, dur, P, a):
    """Titán al lado de nuestra Luna (Titán ~1,48 veces el diámetro de la Luna)."""
    r1, r2 = 200 * pop(t, 0.05), 135 * pop(t, 0.4)
    luna_titan(d, 700, 1150, r1)
    if r2 > 2:
        d.ellipse([260 - r2, 1150 - r2, 260 + r2, 1150 + r2], fill=hx("#cfcfcf"), outline=hx("#111111"), width=4)
        for dx, dy, rr in ((-40, -30, 25), (35, 40, 18), (20, -60, 12)):
            d.ellipse([260 + dx * r2 / 135 - rr, 1150 + dy * r2 / 135 - rr, 260 + dx * r2 / 135 + rr, 1150 + dy * r2 / 135 + rr], fill=hx("#a9a9a9"))
    texto_centrado(d, 260, 1400, "NUESTRA LUNA", 42, "#ffffff", borde=4, color_borde="#111111")
    texto_centrado(d, 700, 1400, "TITÁN", 52, P["dato"], borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.6), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def cielo_titan(d, y_suelo, t):
    d.rectangle([0, 0, W, y_suelo], fill=hx("#c98a3a", 120))
    d.rectangle([0, y_suelo, W, H], fill=hx("#6b4a2a"))
    for i in range(4):  # dunas
        cx = (i * 380 + 100) % (W + 200) - 100
        d.chord([cx - 300, y_suelo - 60, cx + 300, y_suelo + 90], 180, 360, fill=hx("#8a6236"))


def esc_superficie(d, t, dur, P, a):
    y = a.get("suelo", 1500)
    cielo_titan(d, y, t)
    if a.get("lago"):
        d.ellipse([80, y + 40, 760, y + 230], fill=hx("#1b2a3a"), outline=hx("#111111"), width=4)
        for i in range(3):
            xx = 200 + i * 180 + 20 * math.sin(t * 2 + i)
            d.arc([xx - 50, y + 110, xx + 50, y + 150], 200, 340, fill=hx("#5a7a9a"), width=4)
        texto_centrado(d, 420, y + 300, "LAGO DE METANO", 40, "#ffffff", borde=4, color_borde="#111111")
    vol = a.get("volar", False)
    alto = (350 + 40 * math.sin(t * 3)) * ease_out((t - 0.3) / 1.0) if vol else 0
    px = a.get("x_persona", 800)
    by = y - alto
    if vol:  # alas
        ab = math.sin(t * 8) * 40
        for sg in (-1, 1):
            d.polygon([(px + sg * 40, by - 200), (px + sg * 260, by - 260 - ab), (px + sg * 230, by - 140 + ab * 0.3)], fill=hx("#f2efe6", 220), outline=hx("#111111"))
    figura(d, px, by, 0.8, brazos=1.0, color="#e05a2b", abrazo=0.5 + 0.5 * math.sin(t * 8) if vol else 0.0)
    # máscara de oxígeno (visor)
    d.rounded_rectangle([px - 34, by - 300 * 0.8 - 10, px + 34, by - 300 * 0.8 + 30], 12, fill=hx("#7fd3ff", 200), outline=hx("#111111"), width=3) if a.get("mascara", True) else None
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_termometro(d, t, dur, P, a):
    cx, top, bot = W / 2 - 220, 700, 1450
    d.rounded_rectangle([cx - 45, top, cx + 45, bot], 45, fill=hx("#f2efe6"), outline=hx("#111111"), width=6)
    d.ellipse([cx - 90, bot - 60, cx + 90, bot + 120], fill=hx("#7fd3ff"), outline=hx("#111111"), width=6)
    k = ease_out((t - 0.2) / 1.0)
    nivel = lerp(top + 120, bot - 40, k)
    d.rounded_rectangle([cx - 22, nivel, cx + 22, bot], 22, fill=hx("#7fd3ff"))
    val = int(lerp(15, a.get("valor", -180), k))
    d.text((cx + 120, 1000), f"{val} °C", font=fuente(130), fill=hx("#7fd3ff"), anchor="lm", stroke_width=8, stroke_fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1300), a["etiqueta"], pop(t, 0.7), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_dron(d, t, dur, P, a):
    y = a.get("suelo", 1500)
    cielo_titan(d, y, t)
    cx = lerp(-150, W / 2, ease_out(t / 1.4))
    cy = a.get("y", 1000) + 25 * math.sin(t * 2)
    d.rounded_rectangle([cx - 150, cy - 50, cx + 150, cy + 50], 25, fill=hx("#e6e6e6"), outline=hx("#111111"), width=5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rx, ry = cx + sx * 200, cy + sy * 40 - 60
            d.line([(cx + sx * 140, cy - 30), (rx, ry)], fill=hx("#555555"), width=8)
            g = 70 * abs(math.sin(t * 30 + sx + sy))
            d.ellipse([rx - 90, ry - 10, rx + 90, ry + 10], fill=hx("#ffffff", 120))
            d.line([(rx - g, ry), (rx + g, ry)], fill=hx("#333333"), width=6)
    d.text((cx, cy), "DRAGONFLY", font=fuente(34), fill=hx("#111111"), anchor="mm")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: hacerse el muerto
def zarigueya(d, cx, cy, s, t, muerta=0.0, mira=1):
    """Zarigüeya (plana). muerta 0..1 -> se voltea patas arriba con la lengua afuera."""
    if s <= 0.02:
        return
    ang = math.pi * muerta
    def R(x, y):
        # rota alrededor del centro (volteo vertical)
        yy = y * math.cos(ang)
        return (cx + mira * x * s, cy + yy * s)
    lw = max(2, int(4 * s))
    # cola
    d.line([R(-150, 0), R(-230, -10), R(-290, 30), R(-300, 70)], fill=hx("#f0b5b5"), width=max(2, int(14 * s)), joint="curve")
    # patas
    for x in (-90, -40, 60, 110):
        d.line([R(x, 50), R(x, 110)], fill=hx("#3a3a3a"), width=max(2, int(16 * s)))
    d.ellipse([cx - 160 * s, cy - 80 * s, cx + 150 * s, cy + 80 * s], fill=hx("#b9b9b9"), outline=hx("#111111"), width=lw)
    # cabeza
    hxc, hyc = R(170, -10)
    d.polygon([R(120, -60), R(260, 0), R(120, 50)], fill=hx("#f2efe6"), outline=hx("#111111"))
    n = R(258, 0)
    d.ellipse([n[0] - 12 * s, n[1] - 12 * s, n[0] + 12 * s, n[1] + 12 * s], fill=hx("#f08fa3"))
    for ex in ((140, -55),):
        e = R(*ex)
        d.ellipse([e[0] - 18 * s, e[1] - 26 * s, e[0] + 18 * s, e[1] + 26 * s], fill=hx("#3a3a3a"))
    e = R(185, -12)
    if muerta > 0.6:
        r = 10 * s
        d.line([(e[0] - r, e[1] - r), (e[0] + r, e[1] + r)], fill=hx("#111111"), width=max(2, int(5 * s)))
        d.line([(e[0] - r, e[1] + r), (e[0] + r, e[1] - r)], fill=hx("#111111"), width=max(2, int(5 * s)))
        l = R(235, 25 + 15)
        d.ellipse([l[0] - 14 * s, l[1] - 8 * s, l[0] + 14 * s, l[1] + 22 * s], fill=hx("#f08fa3"), outline=hx("#111111"))
    else:
        d.ellipse([e[0] - 9 * s, e[1] - 9 * s, e[0] + 9 * s, e[1] + 9 * s], fill=hx("#111111"))


def zorro(d, cx, base, s, t, mira=-1):
    """Zorro plano de perfil (mira=-1: hacia la izquierda)."""
    def Q(x, y):
        return (cx + mira * x * s, base - y * s)
    for x in (-60, -30, 60, 90):  # patas
        d.line([Q(x, 120), Q(x, 0)], fill=hx("#3a2a1a"), width=int(16 * s))
    d.polygon([Q(-110, 160), Q(-230, 230), Q(-300, 180), Q(-230, 150), Q(-110, 130)], fill=hx("#d9822b"), outline=hx("#111111"))  # cola
    d.polygon([Q(-270, 195), Q(-300, 180), Q(-265, 165)], fill=hx("#f4f1e6"))
    d.ellipse([cx - 130 * s, base - 220 * s, cx + 130 * s, base - 100 * s], fill=hx("#d9822b"), outline=hx("#111111"), width=4)
    d.polygon([Q(90, 200), Q(150, 270), Q(250, 215), Q(150, 175)], fill=hx("#d9822b"), outline=hx("#111111"))  # cabeza
    d.polygon([Q(150, 175), Q(250, 215), Q(170, 195)], fill=hx("#f4f1e6"))
    d.polygon([Q(120, 245), Q(130, 310), Q(165, 262)], fill=hx("#d9822b"), outline=hx("#111111"))  # oreja
    e = Q(165, 230)
    d.ellipse([e[0] - 9 * s, e[1] - 9 * s, e[0] + 9 * s, e[1] + 9 * s], fill=hx("#111111"))
    n = Q(250, 215)
    d.ellipse([n[0] - 10 * s, n[1] - 10 * s, n[0] + 10 * s, n[1] + 10 * s], fill=hx("#111111"))


def esc_zarigueya(d, t, dur, P, a):
    suelo(d, a.get("suelo", 1500))
    m = clamp((t - a.get("cae", 99)) / 0.5) if a.get("cae") is not None else a.get("muerta", 0.0)
    zx, zs = (W / 2 - 200, 1.2) if a.get("zorro") else (W / 2, 1.5)
    zarigueya(d, zx, a.get("suelo", 1500) - 110 * zs / 1.2, zs * pop(t, 0.05), t, muerta=m)
    if a.get("zorro"):
        k = ease_out((t - 0.2) / 1.0)
        zorro(d, lerp(W + 250, W - 150, k), a.get("suelo", 1500), 0.9, t)
        if t > a.get("cae", 99) + 0.8:
            texto_centrado(d, W - 150, a.get("suelo", 1500) - 420, "?", 140, "#ffffff", borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def rana(d, cx, cy, s, boca=0.0):
    if s <= 0.02:
        return
    d.ellipse([cx - 220 * s, cy - 130 * s, cx + 220 * s, cy + 130 * s], fill=hx("#5fae4e"), outline=hx("#111111"), width=5)
    for sg in (-1, 1):
        ex = cx + sg * 110 * s
        d.ellipse([ex - 55 * s, cy - 200 * s, ex + 55 * s, cy - 90 * s], fill=hx("#5fae4e"), outline=hx("#111111"), width=5)
        d.ellipse([ex - 25 * s, cy - 170 * s, ex + 25 * s, cy - 120 * s], fill=hx("#111111"))
    ab = 70 * boca * s
    d.chord([cx - 170 * s, cy - 10 * s - ab, cx + 170 * s, cy + 60 * s + ab], 0, 180, fill=hx("#b83a4a"), outline=hx("#111111"), width=4)


def saltamontes(d, cx, cy, s, t, estira=0.0):
    if s <= 0.02:
        return
    lw = max(2, int(8 * s))
    d.ellipse([cx - 90 * s, cy - 35 * s, cx + 90 * s, cy + 35 * s], fill=hx("#8a7a3a"), outline=hx("#111111"), width=4)
    d.ellipse([cx + 70 * s, cy - 40 * s, cx + 130 * s, cy + 20 * s], fill=hx("#8a7a3a"), outline=hx("#111111"), width=4)
    # patas traseras: dobladas -> estiradas hacia afuera
    for sg in (-1, 1):
        rod = (cx - 20 * s, cy - 40 * s * sg)
        pie = (cx + lerp(40, -170, estira) * s, cy + sg * lerp(30, 120, estira) * s)
        d.line([(cx - 40 * s, cy), rod, pie], fill=hx("#6a5a2a"), width=lw)
    # espinas laterales
    if estira > 0.3:
        for sg in (-1, 1):
            d.polygon([(cx, cy + sg * 30 * s), (cx + 20 * s, cy + sg * (30 + 70 * estira) * s), (cx + 40 * s, cy + sg * 30 * s)], fill=hx("#6a5a2a"))


def esc_rana(d, t, dur, P, a):
    suelo(d, a.get("suelo", 1500))
    est = clamp((t - a.get("estira", 99)) / 0.4) if a.get("estira") is not None else 0.0
    rana(d, W / 2 - 120, a.get("suelo", 1500) - 130, 1.2 * pop(t, 0.05), boca=0.5 + 0.5 * math.sin(t * 4))
    saltamontes(d, W / 2 + 230, a.get("suelo", 1500) - 120, 1.4 * pop(t, 0.3), t, estira=est)
    if est > 0.9:
        texto_centrado(d, W / 2, a.get("suelo", 1500) - 560, "¡NO CABE!", 90, P["rojo"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def tiburon(d, cx, cy, s, t, invertido=0.0):
    if s <= 0.02:
        return
    c = math.cos(math.pi * invertido)
    def R(x, y):
        return (cx + x * s, cy + y * c * s)
    d.polygon([R(-300, 0), R(-200, -50), R(100, -70), R(280, -10), R(300, 20), R(100, 60), R(-200, 40)], fill=hx("#7f93a8"), outline=hx("#111111"))
    d.polygon([R(-40, -65), R(20, -170), R(60, -68)], fill=hx("#6a7e93"), outline=hx("#111111"))
    d.polygon([R(-290, 0), R(-390, -110), R(-350, 0), R(-390, 90)], fill=hx("#6a7e93"), outline=hx("#111111"))
    d.polygon([R(60, 50), R(0, 140), R(130, 55)], fill=hx("#6a7e93"), outline=hx("#111111"))
    d.polygon([R(100, 20), R(280, 0), R(300, 20), R(100, 60), R(-200, 40), R(-150, 20)], fill=hx("#e8eef2"))
    e = R(210, -20)
    d.ellipse([e[0] - 10 * s, e[1] - 10 * s, e[0] + 10 * s, e[1] + 10 * s], fill=hx("#111111"))


def esc_tiburon(d, t, dur, P, a):
    particulas(d, t, 30)
    inv = clamp((t - a.get("voltea", 99)) / 0.6) if a.get("voltea") is not None else a.get("invertido", 0.0)
    tiburon(d, W / 2 + 30, a.get("y", 1150), 1.3 * pop(t, 0.05), t, invertido=inv)
    if inv > 0.9:
        for i in range(3):
            z = (t * 0.6 + i * 0.33) % 1
            texto_centrado(d, W / 2 + 200 + z * 120, a.get("y", 1150) - 200 - z * 220, "z", 60 + 40 * z, "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: orca y humanos
def ballena_azul(d, cx, cy, s, t, mira=1, color="#5f86b5", manchas=False):
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 1.5) * 10 * s
    pts = []
    for k in range(25):
        f = k / 24
        pts.append((cx + m * lerp(420, -420, f) * s, cy - 95 * math.sin(math.pi * min(1, f * 1.1 + 0.05)) * s + ond * f))
    for k in range(24, -1, -1):
        f = k / 24
        pts.append((cx + m * lerp(420, -420, f) * s, cy + 70 * math.sin(math.pi * min(1, f * 1.1 + 0.05)) * s + ond * f))
    d.polygon(pts, fill=hx(color), outline=hx("#111111"))
    for i in range(6):  # pliegues de la garganta
        y = cy + (20 + i * 9) * s
        d.line([(cx + m * 380 * s, y), (cx + m * 180 * s, y + 6 * s)], fill=hx("#9fb8d6"), width=max(1, int(3 * s)))
    d.ellipse([cx + m * 300 * s - 9 * s, cy - 15 * s, cx + m * 300 * s + 9 * s, cy + 3 * s], fill=hx("#111111"))
    xc, yc = cx - m * 420 * s, cy + ond
    d.polygon([(xc, yc), (xc - m * 140 * s, yc - 80 * s), (xc - m * 90 * s, yc), (xc - m * 140 * s, yc + 80 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(cx - m * 200 * s, cy - 60 * s), (cx - m * 240 * s, cy - 110 * s), (cx - m * 260 * s, cy - 55 * s)], fill=hx(color), outline=hx("#111111"))
    if manchas:
        rnd = random.Random(9)
        for k in range(22):
            x = cx + m * rnd.uniform(-330, 330) * s; y = cy + rnd.uniform(-60, 40) * s
            r = rnd.uniform(6, 16) * s
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=hx("#d8dde2", 200))


def esc_orca_tiburon(d, t, dur, P, a):
    particulas(d, t, 30)
    k = ease_out(t / 1.2)
    orca(d, lerp(-200, 330, k), 1150, 0.7, t, mira=1)
    huye = clamp((t - a.get("huye", 99)) / 1.5)
    tiburon(d, lerp(800, 1500, huye ** 2), 1150, 0.65 * pop(t, 0.2), t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_orca_ballena(d, t, dur, P, a):
    particulas(d, t, 30)
    ballena_azul(d, W / 2 + 40, 1150, 1.0 * pop(t, 0.05, 0.6), t, mira=1)
    for i, (dx, dy, s) in enumerate(((-380, -260, 0.32), (300, 230, 0.36), (-250, 260, 0.3))):
        ang = t * 0.6 + i * 2.1
        orca(d, W / 2 + dx + math.cos(ang) * 40, 1150 + dy + math.sin(ang) * 25, s * pop(t, 0.4 + i * 0.2), t + i, mira=1 if i != 1 else -1)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 720), a["etiqueta"], pop(t, 0.6), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def nadador(d, cx, cy, s, t):
    d.ellipse([cx - 40 * s, cy - 40 * s, cx + 40 * s, cy + 40 * s], fill=hx("#e9b88a"), outline=hx("#111111"), width=4)
    d.chord([cx - 42 * s, cy - 44 * s, cx + 42 * s, cy + 20 * s], 180, 360, fill=hx("#ff6a3d"))  # gorro
    for ex in (-14, 14):
        d.ellipse([cx + ex * s - 5 * s, cy - 2 * s, cx + ex * s + 5 * s, cy + 8 * s], fill=hx("#111111"))
    for sg in (-1, 1):
        y = cy + 30 * s + math.sin(t * 5 + sg) * 10 * s
        d.line([(cx + sg * 30 * s, cy + 40 * s), (cx + sg * 110 * s, y)], fill=hx("#e9b88a"), width=max(3, int(18 * s)))


def esc_orca_persona(d, t, dur, P, a):
    agua(d, 1000, t, "#1f6fb5", 150)
    orca(d, W / 2 - 160 + math.sin(t) * 20, 1350, 0.7 * pop(t, 0.05), t, mira=1)
    nadador(d, W / 2 + 300, 1040 + math.sin(t * 2) * 8, 1.2 * pop(t, 0.3), t)
    s = pop(t, 0.8, 0.4)
    if a.get("signo") and s > 0.02:
        texto_centrado(d, W / 2 + 300, 860, a["signo"], 140 * s, a.get("color_signo", "#ffffff"), borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_timon(d, t, dur, P, a):
    agua(d, 1000, t, "#1f6fb5", 150)
    cx = W / 2 + 60
    sube = math.sin(t * 2) * 8
    # velero
    d.polygon([(cx - 300, 990 + sube), (cx + 300, 990 + sube), (cx + 220, 1090 + sube), (cx - 230, 1090 + sube)], fill=hx("#f2efe6"), outline=hx("#111111"))
    d.line([(cx, 990 + sube), (cx, 600 + sube)], fill=hx("#777777"), width=10)
    d.polygon([(cx + 10, 620 + sube), (cx + 10, 970 + sube), (cx + 250, 970 + sube)], fill=hx("#ffffff"), outline=hx("#111111"))
    gol = math.sin(t * 6) * 12 if t > 0.8 else 0
    d.rectangle([cx - 240 + gol, 1090 + sube, cx - 210 + gol, 1230 + sube], fill=hx("#6b4a2a"), outline=hx("#111111"))  # timón
    orca(d, lerp(-300, cx - 470, ease_out(t / 1.0)), 1300, 0.55, t, mira=1)
    if t > 0.8:
        for i in range(3):
            r = 30 + ((t * 80 + i * 30) % 90)
            d.arc([cx - 225 - r, 1170 - r, cx - 225 + r, 1170 + r], 200, 340, fill=hx("#ffffff", 160), width=4)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def marca(d, cx, cy, s, ok=True):
    if ok:
        d.line([(cx - 30 * s, cy), (cx - 8 * s, cy + 24 * s), (cx + 34 * s, cy - 28 * s)], fill=hx("#3fd16b"), width=max(3, int(14 * s)))
    else:
        for sg in (-1, 1):
            d.line([(cx - 28 * s, cy - 28 * s * sg), (cx + 28 * s, cy + 28 * s * sg)], fill=hx("#ff3b30"), width=max(3, int(14 * s)))


def esc_menu(d, t, dur, P, a):
    filas = a["filas"]  # [[texto, ok]]
    top = a.get("y", 720)
    alto = 140 * len(filas) + 140
    d.rounded_rectangle([140, top, W - 140, top + alto], 30, fill=hx("#f2efe6"), outline=hx("#111111"), width=6)
    texto_centrado(d, W / 2, top + 70, a.get("titulo", "MENÚ DE LA ORCA"), 56, "#111111")
    for i, (txt, ok) in enumerate(filas):
        s = pop(t, 0.3 + i * a.get("paso", 0.45), 0.3)
        y = top + 170 + i * 140
        if s <= 0.02:
            continue
        d.text((220, y), txt, font=fuente(int(58 * max(s, 0.5))), fill=hx("#111111"), anchor="lm")
        marca(d, W - 240, y, 1.3 * s, ok)
    if a.get("orca", True):
        orca(d, W / 2, top + alto + 260, 0.5 * pop(t, 0.1), t, mira=-1)


# ---------------------------------------------------------------- escenas: kril
def krill(d, cx, cy, s, t, mira=1, color="#ff7a5a"):
    if s <= 0.02:
        return
    m = mira
    lw = max(1, int(4 * s))
    segs = 6
    for i in range(segs):  # cuerpo segmentado, curvado
        f = i / (segs - 1)
        x = cx + m * lerp(120, -120, f) * s
        y = cy + 25 * math.sin(f * math.pi) * s
        r = lerp(42, 20, f) * s
        d.ellipse([x - r * 1.2, y - r, x + r * 1.2, y + r], fill=hx(color), outline=hx("#111111"), width=lw)
    xc, yc = cx - m * 150 * s, cy + 10 * s
    d.polygon([(xc, yc), (xc - m * 50 * s, yc - 30 * s), (xc - m * 50 * s, yc + 30 * s)], fill=hx(color), outline=hx("#111111"))
    for i in range(5):  # patitas
        x = cx + m * (80 - i * 35) * s
        mv = math.sin(t * 12 + i) * 8 * s
        d.line([(x, cy + 30 * s), (x + m * 10 * s + mv, cy + 75 * s)], fill=hx("#c94a2f"), width=lw)
    d.ellipse([cx + m * 135 * s - 13 * s, cy - 20 * s, cx + m * 135 * s + 13 * s, cy + 6 * s], fill=hx("#111111"))
    for k in (0, 1):  # antenas
        d.line([(cx + m * 150 * s, cy - 10 * s), (cx + m * (260 + k * 40) * s, cy - (90 + k * 40) * s + math.sin(t * 3 + k) * 10 * s)], fill=hx("#c94a2f"), width=lw)


def esc_krill(d, t, dur, P, a):
    particulas(d, t, 30)
    krill(d, W / 2, a.get("y", 1150), 2.2 * pop(t, 0.05, 0.5), t)
    if a.get("regla", True):
        k = ease_out((t - 0.5) / 0.6)
        x0, x1, y = W / 2 - 360, W / 2 + 330, a.get("y", 1150) + 260
        d.line([(x0, y), (lerp(x0, x1, k), y)], fill=hx(P["dato"]), width=8)
        for x in (x0, x1):
            d.line([(x, y - 25), (x, y + 25)], fill=hx(P["dato"]), width=8)
        texto_centrado(d, W / 2, y + 80, a.get("medida", "6 cm"), 90 * max(k, 0.01), P["dato"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 720), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_enjambre(d, t, dur, P, a):
    particulas(d, t, 20)
    rnd = random.Random(11)
    n = int(a.get("n", 70) * ease_out(t / 1.2))
    cy = a.get("y", 1150)
    for i in range(n):
        ang = rnd.random() * 6.28 + t * 0.4
        r = rnd.random() ** 0.5 * 380
        krill(d, W / 2 + math.cos(ang) * r, cy + math.sin(ang) * r * 0.7, 0.22, t + i, mira=1 if math.sin(ang) > 0 else -1)
    if a.get("ballena"):
        x = lerp(-600, W / 2 - 80, ease_out((t - 0.6) / 1.4))
        ballena_azul(d, x, cy + 500, 0.65, t)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 700), a["grande"], 120 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.6), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_fluor(d, t, dur, P, a):
    particulas(d, t, 20)
    krill(d, W / 2, 1150, 2.0, t)
    rnd = random.Random(3)
    for i in range(9):
        s = pop(t, 0.3 + i * 0.12)
        if s <= 0.02:
            continue
        x, y = W / 2 + rnd.uniform(-300, 300), 1150 + rnd.uniform(-170, -60)
        r = 42 * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#7fd3ff"), outline=hx("#111111"), width=4)
        texto_centrado(d, x, y + 3, "F", 46 * s, "#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 720), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_reloj_krill(d, t, dur, P, a):
    particulas(d, t, 20)
    cx, cy, r = W / 2, 900, 170
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#f2efe6"), outline=hx("#111111"), width=8)
    ang = -math.pi / 2 + t * 4
    d.line([(cx, cy), (cx + math.cos(ang) * 130, cy + math.sin(ang) * 130)], fill=hx("#111111"), width=10)
    d.line([(cx, cy), (cx + math.cos(ang / 12) * 80, cy + math.sin(ang / 12) * 80)], fill=hx("#111111"), width=12)
    k = clamp(t / max(dur, 1))
    krill(d, W / 2, 1360, 1.6, t * (1 - k), color=lerp_color("#ff7a5a", "#8a8a6a", k))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1640), a["etiqueta"], pop(t, 0.5), fondo_c=P["rojo"], texto_c="#ffffff", tam=46, sub=a.get("sub"))


def lerp_color(c1, c2, k):
    a, b = hx(c1), hx(c2)
    return "#%02x%02x%02x" % tuple(int(lerp(a[i], b[i], k)) for i in range(3))


def esc_hielo(d, t, dur, P, a):
    agua(d, 1150, t, "#2a5f8a", 200)
    rnd = random.Random(5)
    for i in range(6):
        x, w = rnd.uniform(0, W), rnd.uniform(140, 300)
        y = 1150 + rnd.uniform(-10, 60) + math.sin(t + i) * 6
        d.polygon([(x - w / 2, y), (x - w / 3, y - 50), (x + w / 3, y - 60), (x + w / 2, y)], fill=hx("#eef6fb"), outline=hx("#111111"))
    bote(d, lerp(-300, W / 2 + 40, ease_out(t / 1.5)), 1110, 1.0, t, gente=1)
    for i in range(50):  # copos
        x = (rnd.uniform(0, W) + t * 30) % W
        y = (rnd.uniform(0, H) + t * 120) % 1100
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=hx("#ffffff", 200))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_lata(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    if s > 0.02:
        cx, cy, w, h = W / 2, 1120, 420 * s, 300 * s
        d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=hx("#c9c9c9"), outline=hx("#111111"), width=6)
        d.ellipse([cx - w / 2, cy - h / 2 - 50 * s, cx + w / 2, cy - h / 2 + 50 * s], fill=hx("#e0e0e0"), outline=hx("#111111"), width=6)
        d.rectangle([cx - w / 2 + 6, cy - 80 * s, cx + w / 2 - 6, cy + 90 * s], fill=hx("#2b5fa8"))
        texto_centrado(d, cx, cy + 5 * s, a.get("texto", "OCÉANO"), 70 * s, "#ffffff")
        krill(d, cx + 130 * s, cy + 60 * s, 0.35 * s, t)
    if a.get("grande"):
        texto_centrado(d, W / 2, 700, a["grande"], 140 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1480), a["etiqueta"], pop(t, 0.6), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_destinos(d, t, dur, P, a):
    """Kril -> capsulas de omega 3 + comida para peces."""
    particulas(d, t, 20)
    krill(d, W / 2, 800, 1.2 * pop(t, 0.05), t)
    for i, (x, txt) in enumerate(((W / 2 - 230, "CÁPSULAS"), (W / 2 + 230, "COMIDA PARA PECES"))):
        s = pop(t, 0.5 + i * 0.5)
        if s <= 0.02:
            continue
        d.line([(W / 2, 900), (x, 1080)], fill=hx("#ffffff", 180), width=6)
        if i == 0:
            for j in range(3):
                xx = x - 70 + j * 70
                d.rounded_rectangle([xx - 26 * s, 1150 - 60 * s, xx + 26 * s, 1150 + 60 * s], 26 * s, fill=hx("#ffcc00"), outline=hx("#111111"), width=4)
        else:
            icono(d, "pez", x, 1150, 0.9 * s, t)
        texto_centrado(d, x, 1290, txt, 40, "#ffffff", borde=4, color_borde="#111111", ancho_max=420)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: Cicada 3301
def cigarra(d, cx, cy, s, color="#e8e8e8"):
    if s <= 0.02:
        return
    lw = max(2, int(4 * s))
    for sg in (-1, 1):  # alas
        d.polygon([(cx, cy - 60 * s), (cx + sg * 170 * s, cy + 40 * s), (cx + sg * 120 * s, cy + 220 * s), (cx + sg * 20 * s, cy + 120 * s)],
                  fill=hx(color, 90), outline=hx(color), width=lw)
        d.line([(cx + sg * 20 * s, cy), (cx + sg * 140 * s, cy + 150 * s)], fill=hx(color, 160), width=max(1, lw // 2))
    d.ellipse([cx - 45 * s, cy - 40 * s, cx + 45 * s, cy + 190 * s], fill=hx("#111111"), outline=hx(color), width=lw)
    d.ellipse([cx - 60 * s, cy - 100 * s, cx + 60 * s, cy - 20 * s], fill=hx("#111111"), outline=hx(color), width=lw)
    for sg in (-1, 1):
        d.ellipse([cx + sg * 50 * s - 16 * s, cy - 80 * s, cx + sg * 50 * s + 16 * s, cy - 48 * s], fill=hx(color))
    for i in range(3):
        d.line([(cx - 40 * s, cy + (60 + i * 40) * s), (cx + 40 * s, cy + (60 + i * 40) * s)], fill=hx(color, 150), width=max(1, lw // 2))


def esc_imagen3301(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    if s > 0.02:
        cx, cy, w = W / 2, a.get("y", 1100), 720 * s
        d.rectangle([cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2], fill=hx("#000000"), outline=hx("#777777"), width=4)
        cigarra(d, cx, cy - 60 * s, 1.3 * s)
        texto_centrado(d, cx, cy + 270 * s, "3301", 90 * s, "#e8e8e8")
        if t > 1.0:  # destello de "mensaje oculto"
            k = (t * 1.5) % 1
            d.rectangle([cx - w / 2, cy - w / 2 + k * w, cx + w / 2, cy - w / 2 + k * w + 10], fill=hx(P["dato"], 120))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_monitor(d, t, dur, P, a):
    cx, cy = W / 2, a.get("y", 1080)
    d.rounded_rectangle([cx - 420, cy - 300, cx + 420, cy + 260], 30, fill=hx("#1b1b1b"), outline=hx("#111111"), width=8)
    d.rectangle([cx - 380, cy - 260, cx + 380, cy + 220], fill=hx("#0b1a0b"))
    d.rectangle([cx - 60, cy + 260, cx + 60, cy + 360], fill=hx("#333333"))
    d.rounded_rectangle([cx - 200, cy + 350, cx + 200, cy + 390], 14, fill=hx("#333333"))
    lineas = a.get("lineas", [])
    for i, ln in enumerate(lineas):
        k = clamp((t - 0.2 - i * 0.5) / 0.5)
        if k <= 0:
            continue
        txt = ln[:int(len(ln) * k)]
        d.text((cx - 350, cy - 220 + i * 80), txt, font=fuente(44, True), fill=hx("#5dff7a"))
    if a.get("cigarra"):
        cigarra(d, cx + 230, cy + 60, 0.45 * pop(t, 0.4))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def qr(d, cx, cy, tam, seed=1):
    rnd = random.Random(seed)
    n = 13
    c = tam / n
    d.rectangle([cx - tam / 2 - c, cy - tam / 2 - c, cx + tam / 2 + c, cy + tam / 2 + c], fill=hx("#ffffff"))
    for i in range(n):
        for j in range(n):
            esquina = (i < 3 and j < 3) or (i < 3 and j > n - 4) or (i > n - 4 and j < 3)
            if esquina or rnd.random() < 0.45:
                x, y = cx - tam / 2 + i * c, cy - tam / 2 + j * c
                d.rectangle([x, y, x + c, y + c], fill=hx("#111111"))


def esc_poste(d, t, dur, P, a):
    d.rectangle([0, 1600, W, H], fill=hx("#3a3f4a"))
    d.rectangle([W / 2 - 40, 400, W / 2 + 40, 1600], fill=hx("#6b4a2a"), outline=hx("#111111"), width=4)
    s = pop(t, 0.2, 0.4)
    if s > 0.02:
        x0, y0, w, h = W / 2 - 230 * s, 820, 460 * s, 600 * s
        d.rectangle([x0, y0, x0 + w, y0 + h], fill=hx("#f2efe6"), outline=hx("#111111"), width=5)
        cigarra(d, W / 2, y0 + 120 * s, 0.4 * s, color="#333333")
        qr(d, W / 2, y0 + 410 * s, 240 * s, seed=a.get("seed", 1))
    if a.get("telefono"):
        k = pop(t, 0.9, 0.4)
        if k > 0.02:
            d.rounded_rectangle([W / 2 + 180, 1100, W / 2 + 180 + 220 * k, 1100 + 400 * k], 30 * k, fill=hx("#222222"), outline=hx("#111111"), width=5)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ciudades(d, t, dur, P, a):
    cx, cy, r = W / 2, a.get("y", 1150), 400
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#1b3a66"), outline=hx("#111111"), width=6)
    rnd = random.Random(2)
    for i in range(7):  # manchas de continentes
        x, y = cx + rnd.uniform(-260, 260), cy + rnd.uniform(-260, 260)
        rr = rnd.uniform(60, 130)
        d.ellipse([x - rr, y - rr * 0.7, x + rr, y + rr * 0.7], fill=hx("#3f7a4a"))
    pins = a.get("pins", [["VARSOVIA", 40, -170], ["PARÍS", -150, -40], ["SEÚL", 260, -60], ["SÍDNEY", 260, 230], ["SEATTLE", -300, -110]])
    for i, (txt, dx, dy) in enumerate(pins):
        s = pop(t, 0.3 + i * 0.35)
        if s <= 0.02:
            continue
        x, y = cx + dx, cy + dy
        d.ellipse([x - 22 * s, y - 60 * s, x + 22 * s, y - 16 * s], fill=hx(P["rojo"]), outline=hx("#111111"), width=3)
        d.polygon([(x - 18 * s, y - 30 * s), (x + 18 * s, y - 30 * s), (x, y)], fill=hx(P["rojo"]))
        d.text((x, y - 85 * s), txt, font=fuente(int(38 * s) + 1), fill=hx("#ffffff"), anchor="mm", stroke_width=4, stroke_fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


RUNAS = "ᚠᚢᚦᚨᚱᚲᚷᚹᚺᚾᛁᛃᛇᛈᛉᛊᛏᛒᛖᛗᛚᛝᛟᛞ"


def runa(d, x, y, k, tam, color):
    """Runa dibujada con trazos (la fuente no trae runas)."""
    rnd = random.Random(k)
    d.line([(x, y - tam / 2), (x, y + tam / 2)], fill=hx(color), width=5)
    for _ in range(rnd.randint(1, 2)):
        y1 = y + rnd.uniform(-tam / 2, 0)
        sg = rnd.choice((-1, 1))
        d.line([(x, y1), (x + sg * tam * 0.4, y1 + rnd.uniform(tam * 0.15, tam * 0.4) * rnd.choice((-1, 1)))], fill=hx(color), width=5)


def esc_libro_runas(d, t, dur, P, a):
    cx, cy = W / 2, a.get("y", 1150)
    s = pop(t, 0.05, 0.5)
    if s <= 0.02:
        return
    w, h = 420 * s, 560 * s
    for sg in (-1, 1):
        d.polygon([(cx, cy - h / 2 + 20 * s), (cx + sg * w, cy - h / 2), (cx + sg * w, cy + h / 2), (cx, cy + h / 2 + 20 * s)], fill=hx("#efe3c2"), outline=hx("#111111"))
    d.line([(cx, cy - h / 2 + 20 * s), (cx, cy + h / 2 + 20 * s)], fill=hx("#111111"), width=4)
    n = int(48 * clamp((t - 0.3) / 1.5))
    for i in range(n):
        lado = -1 if i < 24 else 1
        j = i % 24
        x = cx + lado * (80 + (j % 4) * 90) * s
        y = cy - h / 2 + (80 + (j // 4) * 80) * s
        descifrada = a.get("descifradas", 0) > i
        runa(d, x, y, i, 50 * s, P["dato"] if descifrada else "#3a2a1a")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_candado(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    cx, cy = W / 2, a.get("y", 1150)
    if s > 0.02:
        d.arc([cx - 130 * s, cy - 300 * s, cx + 130 * s, cy - 40 * s], 180, 360, fill=hx("#c9c9c9"), width=int(40 * s))
        d.line([(cx - 130 * s, cy - 170 * s), (cx - 130 * s, cy - 40 * s)], fill=hx("#c9c9c9"), width=int(40 * s))
        d.line([(cx + 130 * s, cy - 170 * s), (cx + 130 * s, cy - 40 * s)], fill=hx("#c9c9c9"), width=int(40 * s))
        d.rounded_rectangle([cx - 200 * s, cy - 60 * s, cx + 200 * s, cy + 220 * s], 30 * s, fill=hx(P["dato"]), outline=hx("#111111"), width=6)
        d.ellipse([cx - 30 * s, cy + 30 * s, cx + 30 * s, cy + 90 * s], fill=hx("#111111"))
        d.rectangle([cx - 12 * s, cy + 80 * s, cx + 12 * s, cy + 150 * s], fill=hx("#111111"))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 720), a["grande"], 200 * max(pop(t, 0.2), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1520), a["etiqueta"], pop(t, 0.6), fondo_c=a.get("color_etq", P["rojo"]), texto_c=a.get("texto_etq", "#ffffff"), tam=44, sub=a.get("sub"))


def esc_pistas(d, t, dur, P, a):
    """Cadena de acertijos: imagen -> libro -> teléfono -> cartel."""
    items = a.get("items", ["CÓDIGOS", "LIBROS", "TELÉFONOS"])
    n = len(items)
    for i, txt in enumerate(items):
        s = pop(t, 0.2 + i * 0.6)
        y = 760 + i * 330
        if i > 0 and s > 0.02:
            d.line([(W / 2, y - 330 + 120), (W / 2, y - 120)], fill=hx(P["dato"]), width=8)
        if s <= 0.02:
            continue
        d.rounded_rectangle([W / 2 - 300 * s, y - 100 * s, W / 2 + 300 * s, y + 100 * s], 30 * s, fill=hx("#111111"), outline=hx(P["dato"]), width=5)
        texto_centrado(d, W / 2, y, txt, 70 * s, "#ffffff")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.1), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: mamut y mastodonte
def proboscideo(d, cx, base, s, t, tipo="mamut", mira=1, cria=False):
    """tipo: mamut (peludo, colmillos curvos), mastodonte (bajo, colmillos rectos), elefante (gris, liso)."""
    if s <= 0.02:
        return
    m = mira
    col = {"mamut": "#7a4a2a", "mastodonte": "#5a3a24", "elefante": "#8c8f96"}[tipo]
    alto = {"mamut": 1.0, "mastodonte": 0.85, "elefante": 0.95}[tipo]
    def Q(x, y):
        return (cx + m * x * s, base - y * alto * s)
    paso = math.sin(t * 4) * 10
    for x in (-110, -60, 70, 120):  # patas
        dx = paso if x in (-110, 70) else -paso
        d.rounded_rectangle([min(Q(x - 28 + dx, 0)[0], Q(x + 28 + dx, 0)[0]), Q(0, 170)[1], max(Q(x - 28 + dx, 0)[0], Q(x + 28 + dx, 0)[0]), base],
                            int(12 * s), fill=hx(col), outline=hx("#111111"), width=max(2, int(4 * s)))
    # cuerpo
    joroba = 40 if tipo == "mamut" else 0
    d.polygon([Q(-170, 150), Q(-160, 290), Q(-40, 330 + joroba), Q(110, 320 + joroba * 1.4), Q(170, 280), Q(180, 150)], fill=hx(col), outline=hx("#111111"))
    # cabeza
    hxp = Q(205, 270 + joroba)
    r = 85 * s
    d.ellipse([hxp[0] - r, hxp[1] - r * 0.95, hxp[0] + r, hxp[1] + r * 0.95], fill=hx(col), outline=hx("#111111"), width=max(2, int(4 * s)))
    # trompa
    tr = [Q(250, 250 + joroba), Q(285, 170), Q(275, 80), Q(300 + math.sin(t * 2) * 10, 40)]
    d.line(tr, fill=hx(col), width=max(3, int(34 * s)), joint="curve")
    # oreja
    o = Q(175, 280 + joroba)
    ro = (30 if tipo == "mamut" else 55) * s
    d.ellipse([o[0] - ro, o[1] - ro * 1.1, o[0] + ro, o[1] + ro * 1.1], fill=hx(col), outline=hx("#111111"), width=max(2, int(3 * s)))
    e = Q(235, 290 + joroba)
    d.ellipse([e[0] - 7 * s, e[1] - 7 * s, e[0] + 7 * s, e[1] + 7 * s], fill=hx("#111111"))
    if not cria:  # colmillos
        if tipo == "mamut":
            pts = [Q(250, 210 + joroba), Q(330, 150), Q(380, 190), Q(370, 260)]
        elif tipo == "mastodonte":
            pts = [Q(250, 210), Q(330, 190), Q(390, 180)]
        else:
            pts = [Q(250, 210), Q(290, 180)]
        d.line(pts, fill=hx("#f2efe6"), width=max(3, int(18 * s)), joint="curve")
    if tipo == "mamut":  # pelo
        rnd = random.Random(7)
        for i in range(40):
            x, y = rnd.uniform(-160, 170), rnd.uniform(160, 310)
            p = Q(x, y)
            d.line([p, (p[0] + m * 6 * s, p[1] + 45 * s)], fill=hx("#4a2a14"), width=max(1, int(4 * s)))


def esc_mamut_vs(d, t, dur, P, a):
    suelo(d, 1450, a.get("suelo_col", "#9fb4c8"))
    s1, s2 = pop(t, 0.05), pop(t, 0.4)
    nombres = {"mamut": "MAMUT", "mastodonte": "MASTODONTE", "elefante": "ELEFANTE ASIÁTICO"}
    if a.get("izq", "mamut") == a.get("der", "mastodonte"):
        proboscideo(d, W / 2 - 120, 1450, 0.95 * s1, t, a["izq"], mira=1)
        if a.get("etiqueta"):
            etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))
        return
    proboscideo(d, 230, 1450, 0.65 * s1, t, a.get("izq", "mamut"), mira=1)
    proboscideo(d, 850, 1450, 0.65 * s2, t, a.get("der", "mastodonte"), mira=-1)
    nombres = {"mamut": "MAMUT", "mastodonte": "MASTODONTE", "elefante": "ELEFANTE ASIÁTICO"}
    texto_centrado(d, 250, 1520, nombres[a.get("izq", "mamut")], 46, "#ffffff", borde=5, color_borde="#111111", ancho_max=480)
    texto_centrado(d, 830, 1520, nombres[a.get("der", "mastodonte")], 46, "#ffffff", borde=5, color_borde="#111111", ancho_max=480)
    if a.get("vs", True):
        texto_centrado(d, W / 2, 900, "VS", 180 * max(pop(t, 0.7, 0.3), 0.01), P["rojo"], borde=12, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_arbol(d, t, dur, P, a):
    """Árbol familiar: mastodonte se separa hace ~25 M años; mamut y elefante asiático hace ~6-7 M."""
    k1, k2 = ease_out((t - 0.2) / 0.8), ease_out((t - 1.0) / 0.8)
    raiz = (W / 2, 1650)
    nodo1 = (W / 2 - 80, 1300)
    d.line([raiz, (raiz[0], lerp(raiz[1], nodo1[1], k1))], fill=hx("#ffffff"), width=10)
    if k1 > 0.99:
        d.line([(W / 2, 1300), (W / 2 - 330, 1300 - 380 * k1)], fill=hx("#ffffff"), width=10)  # mastodonte
        d.line([(W / 2, 1300), (W / 2 + 160, 1300 - 250 * k1)], fill=hx("#ffffff"), width=10)
        texto_centrado(d, W / 2 + 230, 1330, a.get("t1", "~25 M años"), 46, P["dato"], borde=5, color_borde="#111111")
    if k2 > 0.01:
        n2 = (W / 2 + 160, 1050)
        d.line([n2, (n2[0] - 160 * k2, n2[1] - 230 * k2)], fill=hx(P["dato"]), width=10)
        d.line([n2, (n2[0] + 170 * k2, n2[1] - 230 * k2)], fill=hx(P["dato"]), width=10)
        texto_centrado(d, n2[0] + 150, n2[1] + 50, a.get("t2", "~6-7 M años"), 46, P["dato"], borde=5, color_borde="#111111")
    proboscideo(d, W / 2 - 330, 850, 0.4 * pop(t, 0.7), t, "mastodonte", mira=1)
    proboscideo(d, W / 2, 760, 0.4 * pop(t, 1.4), t, "mamut", mira=1)
    proboscideo(d, W / 2 + 330, 760, 0.4 * pop(t, 1.6), t, "elefante", mira=-1)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1760), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def adn(d, cx, cy, alto, t, color1="#c8f53b", color2="#7fd3ff"):
    n = 18
    for i in range(n):
        y = cy - alto / 2 + i * alto / (n - 1)
        f = i * 0.6 + t * 2
        x1, x2 = cx + math.sin(f) * 110, cx - math.sin(f) * 110
        d.line([(x1, y), (x2, y)], fill=hx("#ffffff", 120), width=5)
        d.ellipse([x1 - 14, y - 14, x1 + 14, y + 14], fill=hx(color1))
        d.ellipse([x2 - 14, y - 14, x2 + 14, y + 14], fill=hx(color2))


def esc_permafrost(d, t, dur, P, a):
    d.rectangle([0, 1100, W, H], fill=hx("#6f8aa0"))
    d.rectangle([100, 1150, W - 100, 1650], fill=hx("#bfe3f5", 170), outline=hx("#ffffff"), width=6)
    proboscideo(d, W / 2 - 40, 1600, 0.85, 0, "mamut", mira=1)
    d.rectangle([100, 1150, W - 100, 1650], fill=hx("#dff3ff", 90))
    if a.get("adn"):
        adn(d, W - 230, 800, 420 * pop(t, 0.6), t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2 - 100 if a.get("adn") else W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_editar(d, t, dur, P, a):
    """ADN de elefante -> se editan algunos genes -> rasgos de mamut."""
    adn(d, 270, 1050, 700, t)
    k = clamp((t - 0.6) / 1.0)
    for i in range(3):
        y = 850 + i * 200
        if k > i / 3:
            d.rounded_rectangle([170, y - 22, 370, y + 22], 12, outline=hx(P["rojo"]), width=6)
    proboscideo(d, 760, 1450, 0.75, t, "elefante" if k < 0.95 else "mamut", mira=-1)
    for i, txt in enumerate(a.get("rasgos", ["PELO LARGO", "GRASA", "AGUANTA EL FRÍO"])):
        s = pop(t, 1.2 + i * 0.4)
        if s > 0.02:
            etiqueta(d, 760, 640 + i * 110, txt, s, fondo_c=P["dato"], tam=40)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1640), a["etiqueta"], pop(t, 0.3), fondo_c="#f2efe6", tam=44, sub=a.get("sub"))


def esc_madre(d, t, dur, P, a):
    suelo(d, 1450, "#9fb4c8")
    proboscideo(d, 420, 1450, 0.95, t * 0.5, "elefante", mira=1)
    proboscideo(d, 830, 1450, 0.45 * pop(t, 0.5), t, "mamut", mira=-1, cria=True)
    s = pop(t, 1.0, 0.4)
    if s > 0.02:
        cx, cy, r = 620, 960, 40 * s
        d.ellipse([cx - r, cy - r, cx, cy + r * 0.2], fill=hx(P["rojo"]))
        d.ellipse([cx, cy - r, cx + r, cy + r * 0.2], fill=hx(P["rojo"]))
        d.polygon([(cx - r, cy - r * 0.2), (cx + r, cy - r * 0.2), (cx, cy + r * 1.2)], fill=hx(P["rojo"]))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.5), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: flamencos
def flamenco(d, cx, base, s, t, color="#ff7fa8", cria=False, pata_arriba=False):
    if s <= 0.02:
        return
    lw = max(2, int(4 * s))
    patas = "#e06a8a" if not cria else "#7a7a7a"
    if cria:  # pollito gris redondo
        d.line([(cx - 15 * s, base), (cx - 15 * s, base - 90 * s)], fill=hx(patas), width=max(2, int(8 * s)))
        d.line([(cx + 15 * s, base), (cx + 15 * s, base - 90 * s)], fill=hx(patas), width=max(2, int(8 * s)))
        d.ellipse([cx - 80 * s, base - 200 * s, cx + 80 * s, base - 80 * s], fill=hx(color), outline=hx("#111111"), width=lw)
        d.ellipse([cx + 30 * s, base - 260 * s, cx + 110 * s, base - 180 * s], fill=hx(color), outline=hx("#111111"), width=lw)
        d.polygon([(cx + 105 * s, base - 225 * s), (cx + 150 * s, base - 215 * s), (cx + 105 * s, base - 205 * s)], fill=hx("#333333"))
        d.ellipse([cx + 72 * s, base - 236 * s, cx + 86 * s, base - 222 * s], fill=hx("#111111"))
        return
    d.line([(cx, base), (cx, base - 330 * s)], fill=hx(patas), width=max(2, int(10 * s)))
    if pata_arriba:
        d.line([(cx + 5 * s, base - 330 * s), (cx + 60 * s, base - 250 * s), (cx + 5 * s, base - 200 * s)], fill=hx(patas), width=max(2, int(10 * s)))
    else:
        d.line([(cx + 25 * s, base), (cx + 25 * s, base - 330 * s)], fill=hx(patas), width=max(2, int(10 * s)))
    d.ellipse([cx - 140 * s, base - 470 * s, cx + 120 * s, base - 320 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    d.polygon([(cx - 140 * s, base - 410 * s), (cx - 200 * s, base - 380 * s), (cx - 120 * s, base - 350 * s)], fill=hx(color), outline=hx("#111111"))
    cuello = [(cx + 90 * s, base - 430 * s), (cx + 150 * s, base - 560 * s), (cx + 80 * s, base - 680 * s), (cx + 120 * s, base - 760 * s)]
    d.line(cuello, fill=hx(color), width=max(3, int(26 * s)), joint="curve")
    hxp = (cx + 140 * s, base - 770 * s)
    d.ellipse([hxp[0] - 40 * s, hxp[1] - 32 * s, hxp[0] + 40 * s, hxp[1] + 32 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    d.polygon([(hxp[0] + 30 * s, hxp[1] - 15 * s), (hxp[0] + 110 * s, hxp[1] + 20 * s), (hxp[0] + 90 * s, hxp[1] + 60 * s), (hxp[0] + 30 * s, hxp[1] + 20 * s)],
              fill=hx("#f2efe6"), outline=hx("#111111"))
    d.polygon([(hxp[0] + 80 * s, hxp[1] + 20 * s), (hxp[0] + 110 * s, hxp[1] + 20 * s), (hxp[0] + 90 * s, hxp[1] + 60 * s)], fill=hx("#111111"))
    d.ellipse([hxp[0] + 5 * s, hxp[1] - 12 * s, hxp[0] + 19 * s, hxp[1] + 2 * s], fill=hx("#111111"))


def laguna(d, y, t):
    d.rectangle([0, y, W, H], fill=hx("#3d7a8a"))
    for i in range(6):
        x = (i * 200 + t * 40) % (W + 100) - 50
        d.arc([x - 60, y + 40 + i * 30, x + 60, y + 70 + i * 30], 200, 340, fill=hx("#ffffff", 120), width=4)


def esc_flamencos(d, t, dur, P, a):
    y = a.get("suelo", 1450)
    laguna(d, y, t)
    k = clamp((t - a.get("cambia", 99)) / 1.5)
    if a.get("adulto", True):
        c = a.get("color", lerp_color("#cfcfcf", "#ff7fa8", k) if a.get("cambia") is not None else "#ff7fa8")
        flamenco(d, a.get("x", 380), y + 40, a.get("s", 0.75) * pop(t, 0.05), t, color=c, pata_arriba=a.get("pata", True))
    if a.get("cria"):
        flamenco(d, 800, y + 30, 1.0 * pop(t, 0.3), t, color="#b5b5b5", cria=True)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.5), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_dieta(d, t, dur, P, a):
    laguna(d, 1450, t)
    rnd = random.Random(6)
    for i in range(18):  # algas y artemias flotando
        x, y = rnd.uniform(80, W - 80), rnd.uniform(1500, 1850) + math.sin(t * 2 + i) * 8
        if i % 2:
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=hx("#ff6a3d"))
        else:
            krill(d, x, y, 0.18, t + i, color="#ff5a5a")
    flamenco(d, 420, 1480, 0.8, t, color=a.get("color", "#ff7fa8"))
    if a.get("zanahoria"):
        s = pop(t, 0.8)
        if s > 0.02:
            x, y = 900, 1180
            d.polygon([(x - 50 * s, y - 120 * s), (x + 50 * s, y - 120 * s), (x, y + 180 * s)], fill=hx("#ff8a2a"), outline=hx("#111111"))
            for dx in (-25, 0, 25):
                d.line([(x + dx * s, y - 120 * s), (x + dx * 2 * s, y - 200 * s)], fill=hx("#3fa34d"), width=max(2, int(10 * s)))
    for i, txt in enumerate(a.get("items", [])):
        s = pop(t, 0.4 + i * 0.4)
        if s > 0.02:
            etiqueta(d, W / 2 + 180, 700 + i * 110, txt, s, fondo_c=P["dato"], tam=42)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_palido(d, t, dur, P, a):
    laguna(d, 1450, t)
    k = clamp((t - 0.4) / max(1.5, dur * 0.7))
    flamenco(d, 300, 1480, 0.75, t, color="#ff7fa8")
    flamenco(d, 760, 1480, 0.75, t, color=lerp_color("#ff7fa8", "#e8e2e4", k), pata_arriba=False)
    if a.get("izq", "COME PIGMENTOS"):
        texto_centrado(d, 300, 1560, a.get("izq", "COME PIGMENTOS"), 36, "#ffffff", borde=4, color_borde="#111111", ancho_max=420)
    if a.get("der", "COME POCOS"):
        texto_centrado(d, 760, 1560, a.get("der", "COME POCOS"), 36, "#ffffff", borde=4, color_borde="#111111", ancho_max=420)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: Proyecto A119
def luna(d, cx, cy, r):
    if r <= 2:
        return
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#d8d8d0"), outline=hx("#111111"), width=5)
    for dx, dy, rr in ((-0.35, -0.25, 0.18), (0.3, 0.2, 0.14), (0.1, -0.45, 0.1), (-0.2, 0.4, 0.12)):
        d.ellipse([cx + dx * r - rr * r, cy + dy * r - rr * r, cx + dx * r + rr * r, cy + dy * r + rr * r], fill=hx("#b5b5ad"))


def estrellas(d, n=80, seed=4):
    rnd = random.Random(seed)
    for i in range(n):
        x, y = rnd.random() * W, rnd.random() * H
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hx("#ffffff", 140))


def esc_luna_bomba(d, t, dur, P, a):
    estrellas(d)
    lx, ly, lr = W / 2 + 120, 800, 230
    luna(d, lx, ly, lr * pop(t, 0.05, 0.5))
    tb = a.get("boom", 1.4)
    if t < tb:  # cohete en camino
        k = ease_out(t / tb)
        x, y = lerp(-50, lx - 200, k), lerp(1700, ly + 150, k)
        ang = math.atan2((ly + 150) - 1700, (lx - 200) + 50)
        dx, dy = math.cos(ang), math.sin(ang)
        d.line([(x - dx * 90, y - dy * 90), (x, y)], fill=hx("#f2efe6"), width=26)
        d.polygon([(x + dx * 40, y + dy * 40), (x - dy * 16, y + dx * 16), (x + dy * 16, y - dx * 16)], fill=hx(P["rojo"]))
        d.line([(x - dx * 90, y - dy * 90), (x - dx * 150, y - dy * 150)], fill=hx("#ffcc00"), width=18)
    elif a.get("boom_on", True):
        k = clamp((t - tb) / 1.2)
        bx, by = lx - 150, ly + 90
        for i, (rr, c) in enumerate(((260, "#ffcc00"), (170, "#ff7a2a"), (90, "#ffffff"))):
            r = rr * ease_out(k) * (1 - 0.2 * i)
            d.ellipse([bx - r, by - r, bx + r, by + r], fill=hx(c, int(230 * (1 - k * 0.35))))
    if a.get("tierra", True):  # la Tierra abajo con gente mirando
        d.chord([-200, 1500, W + 200, 2300], 180, 360, fill=hx("#2b6fff"), outline=hx("#111111"), width=5)
        d.chord([100, 1520, 600, 1800], 180, 360, fill=hx("#3fa34d"))
        for i, x in enumerate((360, 540, 720)):
            figura(d, x, 1590, 0.45, brazos=1.0, abrazo=0.9 if t > tb else 0.0, color=["#3f6bff", "#e05a2b", "#9b59b6"][i])
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 520), a["etiqueta"], pop(t, 0.3), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_sputnik(d, t, dur, P, a):
    estrellas(d)
    cx, cy = W / 2, 1100
    r = 230
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#2b6fff"), outline=hx("#111111"), width=5)
    d.chord([cx - r, cy - r, cx + r, cy + r], 110, 230, fill=hx("#3fa34d"))
    d.ellipse([cx - 380, cy - 150, cx + 380, cy + 150], outline=hx("#ffffff", 90), width=3)
    ang = t * 1.4
    sx, sy = cx + math.cos(ang) * 380, cy + math.sin(ang) * 150
    d.ellipse([sx - 28, sy - 28, sx + 28, sy + 28], fill=hx("#d0d0d0"), outline=hx("#111111"), width=3)
    for k in (-1, 1):
        d.line([(sx, sy), (sx - 90, sy + k * 40)], fill=hx("#d0d0d0"), width=4)
    if (t * 2) % 1 < 0.5:
        texto_centrado(d, sx + 70, sy - 70, "bip", 40, P["dato"], borde=4, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, 640, a["grande"], 180 * max(pop(t, 0.1), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1480), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_secreto(d, t, dur, P, a):
    s = pop(t, 0.05, 0.5)
    cx, cy = W / 2, a.get("y", 1100)
    if s > 0.02:
        w, h = 620 * s, 440 * s
        d.rounded_rectangle([cx - w / 2, cy - h / 2 - 50 * s, cx - w / 2 + 220 * s, cy - h / 2 + 10 * s], 14, fill=hx("#d9b36a"), outline=hx("#111111"), width=4)
        d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 18, fill=hx("#e8c57e"), outline=hx("#111111"), width=5)
        texto_centrado(d, cx, cy - 40 * s, a.get("texto", "PROYECTO A119"), 66 * s, "#111111")
        texto_centrado(d, cx, cy + 70 * s, a.get("sub_texto", "1958"), 54 * s, "#5a3a10")
    k = pop(t, 0.7, 0.3)
    if k > 0.02 and a.get("sello", True):
        sx, sy = cx + 40, cy + 150
        mw = (len(a.get("sello_txt", "SECRETO")) * 24 + 30) * k
        d.rounded_rectangle([sx - mw, sy - 55 * k, sx + mw, sy + 55 * k], 10, outline=hx(P["rojo"]), width=8)
        texto_centrado(d, sx, sy, a.get("sello_txt", "SECRETO"), 70 * k, P["rojo"])
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_alunizaje(d, t, dur, P, a):
    estrellas(d)
    d.chord([-300, 1350, W + 300, 2400], 180, 360, fill=hx("#cfcfc7"), outline=hx("#111111"), width=5)
    for x, y, r in ((200, 1480, 40), (760, 1530, 60), (500, 1700, 50)):
        d.ellipse([x - r, y - r * 0.4, x + r, y + r * 0.4], fill=hx("#b0b0a8"))
    ax, ay = W / 2, 1450 + math.sin(t * 2) * 6
    d.rounded_rectangle([ax - 70, ay - 230, ax + 70, ay - 40], 30, fill=hx("#f2f2f2"), outline=hx("#111111"), width=5)
    d.ellipse([ax - 70, ay - 360, ax + 70, ay - 220], fill=hx("#f2f2f2"), outline=hx("#111111"), width=5)
    d.ellipse([ax - 45, ay - 330, ax + 45, ay - 250], fill=hx("#ffcc66"))
    for sg in (-1, 1):
        d.rounded_rectangle([ax + sg * 20 - 25, ay - 50, ax + sg * 20 + 25, ay + 40], 12, fill=hx("#f2f2f2"), outline=hx("#111111"), width=4)
    d.line([(ax + 150, ay + 40), (ax + 150, ay - 400)], fill=hx("#999999"), width=8)
    d.rectangle([ax + 150, ay - 400, ax + 340, ay - 290], fill=hx("#ffffff"), outline=hx("#111111"), width=3)
    if a.get("grande"):
        texto_centrado(d, W / 2, 640, a["grande"], 180 * max(pop(t, 0.1), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 880), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: aguacate y megafauna
def aguacate(d, cx, cy, s, t=0, abierto=True, hueso=True):
    if s <= 0.02:
        return
    w, h = 170 * s, 230 * s
    d.ellipse([cx - w, cy - h * 0.55, cx + w, cy + h], fill=hx("#2f5a1f"), outline=hx("#111111"), width=max(2, int(5 * s)))
    d.ellipse([cx - w * 0.75, cy - h * 0.95, cx + w * 0.75, cy + h * 0.2], fill=hx("#2f5a1f"))
    if abierto:
        d.ellipse([cx - w * 0.85, cy - h * 0.4, cx + w * 0.85, cy + h * 0.88], fill=hx("#d6e88a"))
        d.ellipse([cx - w * 0.6, cy - h * 0.75, cx + w * 0.6, cy + h * 0.1], fill=hx("#d6e88a"))
        if hueso:
            r = 85 * s
            d.ellipse([cx - r, cy + h * 0.15 - r, cx + r, cy + h * 0.15 + r * 1.1], fill=hx("#7a4a22"), outline=hx("#3a2210"), width=max(2, int(4 * s)))
            d.ellipse([cx - r * 0.45, cy + h * 0.15 - r * 0.6, cx - r * 0.05, cy + h * 0.15 - r * 0.2], fill=hx("#a06a3a"))


def perezoso(d, cx, base, s, t, mira=1, comiendo=False):
    """Perezoso gigante de pie (Megatherium), dibujo simple."""
    if s <= 0.02:
        return
    m = mira
    col, osc = "#8a6a48", "#5a4028"
    lw = max(2, int(4 * s))
    def Q(x, y):
        return (cx + m * x * s, base - y * s)
    # cola y patas
    d.polygon([Q(-90, 40), Q(-210, 0), Q(-70, 0)], fill=hx(col), outline=hx("#111111"))
    for x in (-50, 50):
        d.rounded_rectangle([min(Q(x - 35, 0)[0], Q(x + 35, 0)[0]), Q(0, 150)[1], max(Q(x - 35, 0)[0], Q(x + 35, 0)[0]), base], int(14 * s), fill=hx(osc), outline=hx("#111111"), width=lw)
    # cuerpo (pera)
    b = Q(0, 260)
    d.ellipse([b[0] - 140 * s, b[1] - 190 * s, b[0] + 140 * s, b[1] + 150 * s], fill=hx(col), outline=hx("#111111"), width=lw)
    # brazo levantado
    br = math.sin(t * 2) * 15
    d.line([Q(60, 360), Q(150, 470 + br), Q(170, 560 + br)], fill=hx(col), width=max(3, int(40 * s)), joint="curve")
    for k in (-14, 0, 14):
        p = Q(170 + k, 560 + br)
        d.line([p, (p[0] + m * 12 * s, p[1] - 40 * s)], fill=hx("#f2efe6"), width=max(2, int(6 * s)))
    # cabeza
    hp = Q(40, 470)
    d.ellipse([hp[0] - 62 * s, hp[1] - 55 * s, hp[0] + 62 * s, hp[1] + 55 * s], fill=hx(col), outline=hx("#111111"), width=lw)
    hm = Q(85, 455)
    d.ellipse([hm[0] - 40 * s, hm[1] - 28 * s, hm[0] + 40 * s, hm[1] + 28 * s], fill=hx(osc), outline=hx("#111111"), width=lw)
    e = Q(55, 490)
    d.ellipse([e[0] - 7 * s, e[1] - 7 * s, e[0] + 7 * s, e[1] + 7 * s], fill=hx("#111111"))
    if comiendo:
        aguacate(d, Q(115, 440)[0], Q(115, 440)[1], 0.22 * s, abierto=False)


def arbol_aguacate(d, cx, base, s, frutos=5):
    d.rectangle([cx - 30 * s, base - 420 * s, cx + 30 * s, base], fill=hx("#5a3a20"), outline=hx("#111111"), width=4)
    for dx, dy, r in ((-150, 520, 180), (130, 540, 170), (0, 650, 200), (-60, 430, 150), (90, 420, 140)):
        d.ellipse([cx + (dx - r) * s, base - (dy + r) * s, cx + (dx + r) * s, base - (dy - r) * s], fill=hx("#2e6b2a"), outline=hx("#173a14"), width=3)
    rnd = random.Random(3)
    for i in range(frutos):
        x, y = cx + rnd.uniform(-200, 200) * s, base - rnd.uniform(380, 620) * s
        aguacate(d, x, y, 0.14 * s, abierto=False)


def esc_aguacate(d, t, dur, P, a):
    aguacate(d, W / 2, a.get("y", 1050), a.get("s", 1.6) * pop(t, 0.05, 0.5), t)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 150 * max(pop(t, 0.5), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1560), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_megafauna(d, t, dur, P, a):
    suelo(d, 1450, "#6a7a3a")
    arbol_aguacate(d, 220, 1450, 0.75)
    if a.get("perezoso", True):
        perezoso(d, 640, 1450, 0.9 * pop(t, 0.2), t, mira=-1, comiendo=a.get("comiendo", True))
    if a.get("gonfoterio"):
        proboscideo(d, 760, 1450, 0.55 * pop(t, 0.5), t, "mastodonte", mira=-1)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_dispersar(d, t, dur, P, a):
    """El animal se traga el aguacate entero y deja la semilla lejos."""
    suelo(d, 1450, "#6a7a3a")
    k = clamp(t / max(dur * 0.8, 0.1))
    x = lerp(260, 820, k)
    perezoso(d, x, 1450, 0.7, t, mira=1)
    for i in range(3):
        if k > (i + 1) / 4:
            sx = lerp(260, 820, (i + 1) / 4) - 120
            d.ellipse([sx - 22, 1430, sx + 22, 1462], fill=hx("#7a4a22"), outline=hx("#111111"), width=3)
            if a.get("brote"):
                d.line([(sx, 1430), (sx, 1380)], fill=hx("#3fa34d"), width=6)
                d.ellipse([sx - 24, 1360, sx, 1385], fill=hx("#3fa34d"))
                d.ellipse([sx, 1360, sx + 24, 1385], fill=hx("#3fa34d"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_extincion(d, t, dur, P, a):
    suelo(d, 1450, "#6a7a3a")
    arbol_aguacate(d, W / 2 + 230, 1450, 0.7)
    k = clamp((t - 0.4) / 1.2)
    sx = W / 2 - 200
    s = 0.85 * (1 - k)
    if s > 0.05:
        perezoso(d, sx, 1450, s, t, mira=1)
    if k > 0.5:
        for i, dx in enumerate((-60, 30, 120)):
            d.ellipse([W / 2 + 230 + dx - 22, 1430, W / 2 + 230 + dx + 22, 1462], fill=hx("#7a4a22"), outline=hx("#111111"), width=3)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.2), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 800), a["etiqueta"], pop(t, 0.6), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_cultivo(d, t, dur, P, a):
    suelo(d, 1450, "#6a7a3a")
    for i, x in enumerate((160, 420, 680, 940)):
        arbol_aguacate(d, x, 1450, 0.45 * pop(t, 0.1 + i * 0.2), frutos=4)
    persona(d, W / 2, 1600, 0.8 * pop(t, 0.3))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: delfines que duermen
def cerebro_mitades(d, cx, cy, r, izq_duerme=True, t=0):
    ci = "#3c4a7a" if izq_duerme else "#ffcc4a"
    cd = "#ffcc4a" if izq_duerme else "#3c4a7a"
    d.pieslice([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], 90, 270, fill=hx(ci), outline=hx("#111111"), width=5)
    d.pieslice([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], 270, 90, fill=hx(cd), outline=hx("#111111"), width=5)
    d.line([(cx, cy - r * 0.8), (cx, cy + r * 0.8)], fill=hx("#111111"), width=6)
    zx = cx - r * 0.5 if izq_duerme else cx + r * 0.5
    off = (t * 30) % 40
    for i, sz in enumerate((40, 32, 26)):
        texto_centrado(d, zx + i * 18, cy - r * 0.15 - i * 38 - off * 0.3, "z", sz, "#ffffff", borde=3, color_borde="#111111")


def esc_delfin_duerme(d, t, dur, P, a):
    agua(d, a.get("agua", 1100), t, "#1f6fb5", 200)
    delfin(d, W / 2, a.get("y", 1300) + math.sin(t * 1.5) * 10, a.get("s", 1.2) * pop(t, 0.05, 0.5), t * 0.3, mira=1, color="#8fa6bd")
    if a.get("cerebro", True):
        alt = a.get("alterna")
        izq = (int(t / 1.5) % 2 == 0) if alt else a.get("izq", True)
        cerebro_mitades(d, W / 2, a.get("y_cerebro", 760), 170 * pop(t, 0.3), izq, t)
        if a.get("ojos", True):
            texto_centrado(d, W / 2 - 230, a.get("y_cerebro", 760) + 200, "DUERME" if izq else "DESPIERTA", 38, "#ffffff", borde=4, color_borde="#111111")
            texto_centrado(d, W / 2 + 230, a.get("y_cerebro", 760) + 200, "DESPIERTA" if izq else "DUERME", 38, "#ffffff", borde=4, color_borde="#111111")
    if a.get("burbujas"):
        for i in range(6):
            y = 1300 - ((t * 120 + i * 60) % 300)
            d.ellipse([W / 2 + 230 - 10, y - 10, W / 2 + 230 + 10, y + 10], outline=hx("#ffffff"), width=3)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_respirar(d, t, dur, P, a):
    agua(d, 1100, t, "#1f6fb5", 200)
    k = 0.5 + 0.5 * math.sin(t * 1.6)
    delfin(d, W / 2, lerp(1350, 1120, k), 1.1 * pop(t, 0.05), t * 0.3, mira=1, color="#8fa6bd")
    if k > 0.85:
        for i in range(8):
            ang = -math.pi / 2 + (i - 3.5) * 0.18
            r = 60 + (t * 200) % 120
            x, y = W / 2 + 40 + math.cos(ang) * r, 1000 + math.sin(ang) * r
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=hx("#dff3ff"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_grupo_delfines(d, t, dur, P, a):
    agua(d, 900, t, "#1f6fb5", 200)
    for i, (x, y) in enumerate(((300, 1150), (620, 1250), (850, 1080), (480, 1450))):
        delfin(d, x, y + math.sin(t * 1.5 + i) * 10, 0.6 * pop(t, 0.1 + i * 0.15), t * 0.3 + i, mira=1, color="#8fa6bd")
    if a.get("tiburon"):
        tiburon(d, 160, 1700, 0.7 * pop(t, 0.8), t)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ojo_abierto(d, t, dur, P, a):
    agua(d, 600, t, "#1f6fb5", 200)
    cx, cy = W / 2, 1080
    r = 260 * pop(t, 0.05, 0.4)
    if r > 3:
        d.ellipse([cx - r * 1.6, cy - r, cx + r * 1.6, cy + r], fill=hx("#8fa6bd"), outline=hx("#111111"), width=6)
        abierto = a.get("abierto", True)
        if abierto:
            d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=hx("#ffffff"), outline=hx("#111111"), width=5)
            d.ellipse([cx - r * 0.25, cy - r * 0.25, cx + r * 0.25, cy + r * 0.25], fill=hx("#111111"))
            d.ellipse([cx - r * 0.12, cy - r * 0.18, cx - r * 0.02, cy - r * 0.08], fill=hx("#ffffff"))
        else:
            d.arc([cx - r * 0.45, cy - r * 0.3, cx + r * 0.45, cy + r * 0.3], 0, 180, fill=hx("#111111"), width=10)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1500), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: pez remo y terremotos
def pez_remo(d, x0, y0, largo, t, s=1.0):
    """Cinta plateada larga con cresta roja."""
    if largo <= 5:
        return
    n = 40
    pts = []
    for i in range(n + 1):
        u = i / n
        x = x0 + u * largo
        y = y0 + math.sin(u * 6 - t * 3) * 40 * s * (0.4 + u)
        pts.append((x, y))
    gro = max(4, int(46 * s))
    for i in range(n):
        g = gro * (1 - 0.7 * i / n)
        d.line([pts[i], pts[i + 1]], fill=hx("#c9d3dc"), width=max(3, int(g)))
    for i in range(0, n, 2):  # aleta dorsal roja
        g = gro * (1 - 0.7 * i / n)
        p = pts[i]
        d.line([(p[0], p[1] - g / 2), (p[0], p[1] - g / 2 - 16 * s)], fill=hx("#e8413a"), width=max(2, int(6 * s)))
    hx0, hy0 = pts[0]
    for k in range(6):  # cresta
        d.line([(hx0 + 10 * s, hy0 - 20 * s), (hx0 + (10 - k * 14) * s, hy0 - (90 + k * 12) * s)], fill=hx("#e8413a"), width=max(2, int(7 * s)))
    d.ellipse([hx0 - 30 * s, hy0 - 26 * s, hx0 + 30 * s, hy0 + 26 * s], fill=hx("#c9d3dc"), outline=hx("#111111"), width=max(2, int(3 * s)))
    d.ellipse([hx0 - 14 * s, hy0 - 12 * s, hx0 - 2 * s, hy0], fill=hx("#111111"))


def esc_pez_remo(d, t, dur, P, a):
    if a.get("profundo", True):
        d.rectangle([0, 0, W, H], fill=hx("#020a1a", 120))
    largo = 900 * pop(t, 0.05, 0.8)
    pez_remo(d, a.get("x", 120), a.get("y", 1100), largo, t, a.get("s", 1.0))
    if a.get("persona"):
        figura(d, 980, 1350, 0.55, color="#3f6bff")
        d.line([(1060, 1360), (1060, 1180)], fill=hx("#ffffff"), width=4)
        texto_centrado(d, 1010, 1420, "1,7 m", 34, "#ffffff", borde=4, color_borde="#111111")
    if a.get("regla"):
        d.line([(120, 1260), (120 + largo, 1260)], fill=hx(P["dato"]), width=6)
        texto_centrado(d, 120 + largo / 2, 1310, a["regla"], 60, P["dato"], borde=6, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 150 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_profundidad(d, t, dur, P, a):
    for i in range(10):
        c = lerp_color("#2a7fc0", "#020818", i / 9)
        d.rectangle([0, 560 + i * 140, W, 700 + i * 140], fill=hx(c))
    for i, (txt, y) in enumerate((("0 m", 600), ("200 m", 900), ("500 m", 1250), ("1000 m", 1700))):
        d.line([(60, y), (200, y)], fill=hx("#ffffff"), width=4)
        texto_centrado(d, 290, y, txt, 40, "#ffffff", borde=4, color_borde="#111111")
    pez_remo(d, 420, 1350 + math.sin(t) * 30, 560 * pop(t, 0.2), t, 0.6)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1820), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_playa_remo(d, t, dur, P, a):
    d.rectangle([0, 1250, W, H], fill=hx("#e8d29a"))
    agua(d, 1100, t, "#2a7fc0", 230)
    d.rectangle([0, 1250, W, 1290], fill=hx("#ffffff", 120))
    pez_remo(d, 120, 1420, 860 * pop(t, 0.05), 0, 0.8)
    if a.get("gente", True):
        for i, x in enumerate((260, 520, 800)):
            figura(d, x, 1700, 0.5 * pop(t, 0.4 + i * 0.15), brazos=0.8, color=["#3f6bff", "#e05a2b", "#9b59b6"][i])
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_leyenda_mar(d, t, dur, P, a):
    """Palacio del dios del mar bajo el agua (dibujo simple) y el pez como mensajero."""
    d.rectangle([0, 0, W, H], fill=hx("#04224a", 140))
    bx, by = W / 2, 1500
    d.rectangle([bx - 300, by - 200, bx + 300, by], fill=hx("#c0392b"), outline=hx("#111111"), width=5)
    d.polygon([(bx - 380, by - 200), (bx + 380, by - 200), (bx + 300, by - 300), (bx - 300, by - 300)], fill=hx("#2c3e50"), outline=hx("#111111"))
    d.polygon([(bx - 260, by - 300), (bx + 260, by - 300), (bx + 190, by - 390), (bx - 190, by - 390)], fill=hx("#2c3e50"), outline=hx("#111111"))
    for x in (-200, -70, 70, 200):
        d.rectangle([bx + x - 22, by - 160, bx + x + 22, by], fill=hx("#f2efe6"))
    pez_remo(d, 140, 900 + math.sin(t) * 20, 760 * pop(t, 0.3), t, 0.7)
    particulas(d, t, 40, "#9fc3ff")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_sismo(d, t, dur, P, a):
    """Sismógrafo: línea que tiembla."""
    d.rounded_rectangle([90, 760, W - 90, 1380], 24, fill=hx("#f2efe6"), outline=hx("#111111"), width=6)
    for i in range(1, 6):
        d.line([(120, 760 + i * 104), (W - 120, 760 + i * 104)], fill=hx("#d0ccbf"), width=2)
    pts = []
    fuerte = a.get("fuerte", True)
    for i in range(160):
        x = 120 + i * (W - 240) / 159
        u = i / 159
        amp = (260 if fuerte and 0.45 < u < 0.7 else 18) * (1 if u < (t / max(dur, 0.1)) * 1.4 else 0)
        pts.append((x, 1070 + math.sin(i * 1.9 + t * 9) * amp * random.Random(i).random()))
    d.line(pts, fill=hx(P["rojo"]), width=5)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.2), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1500), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_estudio(d, t, dur, P, a):
    """Comparar avistamientos vs terremotos: dos columnas y un resultado."""
    filas = a.get("filas", [["AVISTAMIENTOS", "336"], ["TERREMOTOS", "221"], ["COINCIDENCIAS", "1"]])
    for i, (txt, num) in enumerate(filas):
        s = pop(t, 0.3 + i * 0.5)
        if s > 0.02:
            y = 780 + i * 240
            d.rounded_rectangle([110, y - 90, W - 110, y + 90], 20, fill=hx("#f2efe6"), outline=hx("#111111"), width=5)
            texto_centrado(d, 420, y, txt, 46 * s, "#111111", ancho_max=560)
            largo = len(num) > 4
            texto_centrado(d, W - (320 if largo else 230), y, num, (52 if largo else 96) * s, P["rojo"] if i == len(filas) - 1 else "#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.2), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: camarón mantis
def mantis(d, cx, cy, s, t, mira=1, golpe=0.0):
    """Camarón mantis de colores; golpe 0..1 extiende el mazo."""
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    def Q(x, y):
        return (cx + m * x * s, cy + y * s)
    cols = ["#2fbf71", "#21a3a8", "#3f6bff", "#9b59b6", "#e74c3c"]
    for i in range(6):  # segmentos del cuerpo
        x = -260 + i * 55
        r = 55 - i * 3
        d.ellipse([min(Q(x - r, 0)[0], Q(x + r, 0)[0]), Q(0, -r)[1], max(Q(x - r, 0)[0], Q(x + r, 0)[0]), Q(0, r)[1]],
                  fill=hx(cols[i % len(cols)]), outline=hx("#111111"), width=lw)
    d.polygon([Q(-300, 0), Q(-380, -60), Q(-390, 60)], fill=hx("#e74c3c"), outline=hx("#111111"))  # cola
    for i in range(4):  # patitas
        x = -200 + i * 55
        d.line([Q(x, 40), Q(x - 10, 95)], fill=hx("#e67e22"), width=max(2, int(8 * s)))
    # cabeza
    h = Q(95, -10)
    d.ellipse([h[0] - 60 * s, h[1] - 50 * s, h[0] + 60 * s, h[1] + 50 * s], fill=hx("#2fbf71"), outline=hx("#111111"), width=lw)
    for dy in (-1, 1):  # ojos en tallos
        b = Q(130, -50)
        e = Q(150 + dy * 18, -120)
        d.line([b, e], fill=hx("#2fbf71"), width=max(2, int(10 * s)))
        d.ellipse([e[0] - 18 * s, e[1] - 14 * s, e[0] + 18 * s, e[1] + 14 * s], fill=hx("#3fd0e0"), outline=hx("#111111"), width=lw)
        d.line([(e[0] - 14 * s, e[1]), (e[0] + 14 * s, e[1])], fill=hx("#111111"), width=max(1, int(3 * s)))
    # brazo-mazo
    k = clamp(golpe)
    codo = Q(150, 30)
    mano = Q(lerp(110, 300, k), lerp(110, 40, k))
    d.line([Q(110, 20), codo, mano], fill=hx("#e67e22"), width=max(3, int(26 * s)), joint="curve")
    d.ellipse([mano[0] - 30 * s, mano[1] - 30 * s, mano[0] + 30 * s, mano[1] + 30 * s], fill=hx("#ff5a3d"), outline=hx("#111111"), width=lw)
    return mano


def burbuja_cav(d, x, y, r, k):
    if r <= 1:
        return
    d.ellipse([x - r, y - r, x + r, y + r], outline=hx("#dff3ff"), width=max(2, int(6 * (1 - k) + 2)))
    if k > 0.6:  # destello al colapsar
        rr = r * 0.5
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=hx("#ffffff", int(255 * (k - 0.6) / 0.4)))


def fondo_mar(d, t):
    d.rectangle([0, 0, W, H], fill=hx("#0a3a5a", 110))
    d.rectangle([0, 1450, W, H], fill=hx("#c9b27a"))
    for i in range(8):
        x = (i * 160 + 40) % W
        d.ellipse([x - 50, 1430, x + 50, 1475], fill=hx("#a8915c"))


def esc_mantis(d, t, dur, P, a):
    fondo_mar(d, t)
    ciclo = (t % 1.6) / 1.6 if a.get("golpea") else 0
    g = 1 - abs(ciclo * 2 - 1) if a.get("golpea") else 0
    mantis(d, a.get("x", W / 2 - 60), a.get("y", 1320), a.get("s", 1.1) * pop(t, 0.05, 0.5), t, golpe=g)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 860), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_golpe(d, t, dur, P, a):
    """Golpe contra un caracol, con burbuja de cavitación."""
    fondo_mar(d, t)
    tg = a.get("t_golpe", 0.8)
    g = clamp((t - tg + 0.15) / 0.15) if t < tg + 0.3 else clamp(1 - (t - tg - 0.3) / 0.4)
    mano = mantis(d, 340, 1320, 0.9, t, golpe=g)
    cx, cy = 720, 1340
    roto = t > tg
    if not roto:
        caracol(d, cx, cy, 0.7, t, infectado=False, mira=-1)
    else:
        for i in range(7):
            ang = i * 0.9
            dd = 40 + (t - tg) * 260
            x, y = cx + math.cos(ang) * dd, cy - 40 + math.sin(ang) * dd * 0.6
            d.polygon([(x, y - 18), (x + 20, y), (x, y + 18), (x - 16, y)], fill=hx("#c8a27a"), outline=hx("#111111"))
    if tg - 0.05 < t < tg + 0.7:
        k = clamp((t - tg) / 0.7)
        burbuja_cav(d, cx - 70, cy - 40, 90 * (1 - k) + 10, k)
    if a.get("burbuja_grande"):
        k = (t % 1.4) / 1.4
        burbuja_cav(d, W / 2, 760, 200 * (1 - k * 0.8), k)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_velocimetro(d, t, dur, P, a):
    cx, cy, r = W / 2, a.get("y", 1150), 300
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=hx("#1b2733"), outline=hx("#ffffff"), width=6)
    for i in range(11):
        ang = math.pi + i * math.pi / 10
        d.line([(cx + math.cos(ang) * (r - 40), cy + math.sin(ang) * (r - 40)), (cx + math.cos(ang) * (r - 8), cy + math.sin(ang) * (r - 8))], fill=hx("#ffffff"), width=5)
    k = ease_out(clamp((t - 0.2) / 1.0)) * a.get("nivel", 0.85)
    ang = math.pi + k * math.pi
    d.line([(cx, cy), (cx + math.cos(ang) * (r - 60), cy + math.sin(ang) * (r - 60))], fill=hx(P["rojo"]), width=14)
    d.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], fill=hx("#ffffff"))
    if a.get("valor"):
        texto_centrado(d, cx, cy + 110, a["valor"], 90, P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_acuario(d, t, dur, P, a):
    x0, y0, x1, y1 = 120, 760, W - 120, 1500
    d.rectangle([x0, y0, x1, y1], fill=hx("#1f6fb5", 150), outline=hx("#dff3ff"), width=10)
    d.rectangle([x0, y1 - 90, x1, y1], fill=hx("#c9b27a"))
    mantis(d, W / 2 - 40, y1 - 140, 0.6, t, golpe=0.0)
    k = clamp((t - 0.8) / 0.4)
    if k > 0:  # grieta
        px, py = x1 - 5, (y0 + y1) / 2
        rnd = random.Random(5)
        for j in range(6):
            pts = [(px, py)]
            ang = math.pi + (j - 2.5) * 0.4
            for s_ in range(4):
                lx, ly = pts[-1]
                pts.append((lx + math.cos(ang + rnd.uniform(-0.3, 0.3)) * 45 * k, ly + math.sin(ang + rnd.uniform(-0.3, 0.3)) * 45 * k))
            d.line(pts, fill=hx("#ffffff"), width=4)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: canas
def cabeza_pelo(d, cx, cy, s, gris=0.0, t=0):
    if s <= 0.02:
        return
    r = 170 * s
    d.ellipse([cx - r, cy - r * 1.15, cx + r, cy + r * 1.15], fill=hx("#e9b88a"), outline=hx("#111111"), width=5)
    pelo = lerp_color("#3a2414", "#e8e8e8", gris)
    d.chord([cx - r * 1.05, cy - r * 1.3, cx + r * 1.05, cy + r * 0.4], 180, 360, fill=hx(pelo), outline=hx("#111111"), width=5)
    rnd = random.Random(2)
    for i in range(int(30 * gris)):
        x = cx + rnd.uniform(-0.9, 0.9) * r
        y = cy - rnd.uniform(0.3, 1.1) * r
        d.line([(x, y), (x + rnd.uniform(-10, 10), y + 40 * s)], fill=hx("#ffffff"), width=3)
    for dx in (-0.4, 0.4):
        d.ellipse([cx + dx * r - 12 * s, cy + 0.1 * r - 12 * s, cx + dx * r + 12 * s, cy + 0.1 * r + 12 * s], fill=hx("#111111"))
    d.arc([cx - 0.35 * r, cy + 0.3 * r, cx + 0.35 * r, cy + 0.65 * r], 20, 160, fill=hx("#111111"), width=5)


def esc_canas(d, t, dur, P, a):
    g = a.get("gris", 0.0)
    if a.get("cambia"):
        g = clamp((t - 0.4) / 1.6) * a.get("cambia")
    cabeza_pelo(d, W / 2, a.get("y", 1150), 1.5 * pop(t, 0.05, 0.5), g, t)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1560), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_foliculo(d, t, dur, P, a):
    """Corte de un folículo: células madre en la 'bulge' y melanocitos que pintan el pelo."""
    d.rectangle([0, 700, W, H], fill=hx("#f2c9a8"))
    d.rectangle([0, 700, W, 760], fill=hx("#e9b88a"))
    cx = W / 2
    d.rounded_rectangle([cx - 110, 740, cx + 110, 1560], 100, fill=hx("#e8a98a"), outline=hx("#8a4a3a"), width=6)
    d.ellipse([cx - 150, 1440, cx + 150, 1680], fill=hx("#d98a7a"), outline=hx("#8a4a3a"), width=6)
    con_color = a.get("color", True)
    pelo = "#3a2414" if con_color else "#e8e8e8"
    d.rectangle([cx - 30, 380, cx + 30, 1500], fill=hx(pelo), outline=hx("#111111"), width=3)
    # bulge (nicho de células madre)
    by = 1050
    d.ellipse([cx + 90, by - 60, cx + 210, by + 60], fill=hx("#f7d9c4"), outline=hx("#8a4a3a"), width=4)
    atascadas = a.get("atascadas", False)
    k = (t % 2.0) / 2.0
    for i in range(3):
        if atascadas:
            x, y = cx + 120 + i * 30, by - 10 + (i % 2) * 20
        else:
            u = clamp(k * 1.5 - i * 0.2)
            x, y = lerp(cx + 130 + i * 25, cx - 60 + i * 40, u), lerp(by, 1530, u)
        d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=hx("#ffcc4a"), outline=hx("#111111"), width=3)
    if con_color and not atascadas:
        for i in range(5):
            y = 1500 - ((t * 200 + i * 80) % 500)
            d.ellipse([cx - 10, y - 10, cx + 10, y + 10], fill=hx("#6a3a1a"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))
    if a.get("nota"):
        etiqueta(d, cx + 160, by - 110, a["nota"], pop(t, 0.6), fondo_c="#ffffff", tam=32)


def esc_pinza(d, t, dur, P, a):
    cabeza_pelo(d, W / 2, 1250, 1.3, 0.3, t)
    k = clamp((t - 0.3) / 0.8)
    x, y = W / 2 + 60, lerp(700, 820, k)
    d.line([(x, y), (x + 260, y - 220)], fill=hx("#c0c0c0"), width=16)
    d.line([(x + 20, y), (x + 280, y - 200)], fill=hx("#a0a0a0"), width=16)
    if a.get("x_mito"):
        s = pop(t, 1.2)
        if s > 0.02:
            d.line([(W / 2 - 200 * s, 900 - 200 * s), (W / 2 + 200 * s, 900 + 200 * s)], fill=hx(P["rojo"]), width=24)
            d.line([(W / 2 + 200 * s, 900 - 200 * s), (W / 2 - 200 * s, 900 + 200 * s)], fill=hx(P["rojo"]), width=24)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.4), fondo_c=a.get("color_etq", P["dato"]), tam=46, sub=a.get("sub"))


def esc_estres(d, t, dur, P, a):
    cabeza_pelo(d, W / 2, 1250, 1.3, clamp(t / 3), t)
    for i in range(5):
        ang = -math.pi / 2 + (i - 2) * 0.45
        r = 330 + math.sin(t * 8 + i) * 15
        x, y = W / 2 + math.cos(ang) * r, 1180 + math.sin(ang) * r
        d.line([(x, y), (x + math.cos(ang) * 60, y + math.sin(ang) * 60)], fill=hx(P["rojo"]), width=10)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: daga de meteorito
def daga(d, cx, cy, s, ang=0.0, brillo=0.0):
    if s <= 0.02:
        return
    def R(x, y):
        c, sn = math.cos(ang), math.sin(ang)
        return (cx + (x * c - y * sn) * s, cy + (x * sn + y * c) * s)
    d.polygon([R(-30, -40), R(30, -40), R(0, -420)], fill=hx("#b9c2cc"), outline=hx("#111111"))
    d.line([R(0, -40), R(0, -400)], fill=hx("#ffffff", 160), width=max(2, int(4 * s)))
    d.rounded_rectangle([R(-90, -50)[0] - 1, min(R(-90, -50)[1], R(90, -30)[1]), R(90, -30)[0] + 1, max(R(-90, -50)[1], R(90, -30)[1])], 8, fill=hx("#e3b23c"), outline=hx("#111111"), width=3) if abs(ang) < 0.01 else None
    d.polygon([R(-28, -30), R(28, -30), R(22, 140), R(-22, 140)], fill=hx("#e3b23c"), outline=hx("#111111"))
    for yy in (0, 40, 80, 120):
        d.line([R(-24, yy), R(24, yy)], fill=hx("#2a6fdb"), width=max(2, int(6 * s)))
    d.ellipse([R(-45, 150)[0], R(-45, 150)[1] - 30 * s, R(45, 150)[0], R(45, 150)[1] + 30 * s], fill=hx("#e3b23c"), outline=hx("#111111"), width=3)
    if brillo > 0:
        p = R(0, -300)
        r = 40 * brillo * s
        d.line([(p[0] - r, p[1]), (p[0] + r, p[1])], fill=hx("#ffffff"), width=4)
        d.line([(p[0], p[1] - r), (p[0], p[1] + r)], fill=hx("#ffffff"), width=4)


def meteorito(d, x, y, s, t, cola=True):
    if cola:
        for i in range(8):
            rr = (60 - i * 6) * s
            d.ellipse([x - 60 * s * i * 0.5 - rr, y - 60 * s * i * 0.5 - rr, x - 60 * s * i * 0.5 + rr, y - 60 * s * i * 0.5 + rr], fill=hx("#ff9a3d", 200 - i * 22))
    r = 60 * s
    d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#5a5048"), outline=hx("#111111"), width=4)
    d.ellipse([x - r * 0.4, y - r * 0.3, x - r * 0.05, y + r * 0.05], fill=hx("#3a332e"))


def esc_meteorito(d, t, dur, P, a):
    estrellas(d)
    k = ease_out(clamp(t / 1.4))
    x, y = lerp(150, 760, k), lerp(300, 1350, k)
    d.rectangle([0, 1450, W, H], fill=hx("#d9b36a"))
    if k < 0.99:
        meteorito(d, x, y, 1.0, t)
    else:
        d.ellipse([620, 1400, 900, 1490], fill=hx("#b08a48"))
        meteorito(d, 760, 1410, 0.9, t, cola=False)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_daga(d, t, dur, P, a):
    daga(d, W / 2, a.get("y", 1200), a.get("s", 1.5) * pop(t, 0.05, 0.6), 0.0, brillo=0.5 + 0.5 * math.sin(t * 3))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 600), a["grande"], 130 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1560), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_tumba(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#1a1208", 150))
    d.rectangle([140, 900, W - 140, 1500], fill=hx("#3a2a14"), outline=hx("#e3b23c"), width=8)
    for i in range(5):
        x = 200 + i * 160
        d.rectangle([x, 960, x + 100, 1040], fill=hx("#e3b23c", 120))
    # sarcófago dorado simple
    d.rounded_rectangle([W / 2 - 120, 1080, W / 2 + 120, 1460], 90, fill=hx("#e3b23c"), outline=hx("#111111"), width=6)
    d.rounded_rectangle([W / 2 - 70, 1120, W / 2 + 70, 1230], 50, fill=hx("#2a6fdb"))
    k = clamp((t - 0.3) / 1.0)
    d.pieslice([W / 2 - 600, 400, W / 2 + 600, 1700], 60, 120, fill=hx("#fff1b0", int(60 * k)))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 140 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 800), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_analisis(d, t, dur, P, a):
    daga(d, 300, 1280, 1.0, 0.0)
    # aparato de rayos X
    d.rounded_rectangle([560, 880, 960, 1100], 20, fill=hx("#dfe6ee"), outline=hx("#111111"), width=5)
    d.polygon([(600, 1100), (660, 1100), (420, 1000)], fill=hx("#9aa3c0"))
    if (t * 3) % 1 < 0.6:
        d.line([(600, 1060), (320, 950)], fill=hx(P["dato"], 200), width=6)
    for i, (txt, val, c) in enumerate(a.get("barras", [["NÍQUEL", 0.78, "~11 %"], ["COBALTO", 0.25, "~0,6 %"]])):
        y = 1180 + i * 120
        w = 230 * clamp((t - 0.4 - i * 0.3) / 0.8) * val
        texto_centrado(d, 610, y, txt, 36, "#ffffff", borde=4, color_borde="#111111")
        d.rectangle([700, y - 28, 700 + w, y + 28], fill=hx(P["dato"]))
        texto_centrado(d, 700 + w + 80, y, c, 36, "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_herrero(d, t, dur, P, a):
    d.rectangle([0, 1450, W, H], fill=hx("#6a4a2a"))
    d.rectangle([W / 2 - 160, 1260, W / 2 + 160, 1330], fill=hx("#3a3a3a"), outline=hx("#111111"), width=4)
    d.rectangle([W / 2 - 60, 1330, W / 2 + 60, 1450], fill=hx("#3a3a3a"))
    meteorito(d, W / 2, 1220, 0.6, t, cola=False)
    k = abs(math.sin(t * 4))
    hxm, hym = W / 2 + 180, lerp(1000, 1180, k)
    d.line([(hxm + 200, hym - 80), (hxm, hym)], fill=hx("#8a5a2a"), width=16)
    d.rectangle([hxm - 50, hym - 30, hxm + 30, hym + 30], fill=hx("#555555"), outline=hx("#111111"), width=3)
    if k > 0.9:
        for i in range(6):
            ang = -math.pi / 2 + (i - 2.5) * 0.4
            d.line([(W / 2 + 40, 1200), (W / 2 + 40 + math.cos(ang) * 90, 1200 + math.sin(ang) * 90)], fill=hx("#ffcc4a"), width=5)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: tiburón blanco en acuario
def pez_chico(d, x, y, s, mira=1, color="#ffcc33"):
    if s <= 0.02:
        return
    m = mira
    d.ellipse([x - 40 * s, y - 20 * s, x + 40 * s, y + 20 * s], fill=hx(color), outline=hx("#111111"), width=2)
    d.polygon([(x - m * 36 * s, y), (x - m * 70 * s, y - 22 * s), (x - m * 70 * s, y + 22 * s)], fill=hx(color), outline=hx("#111111"))
    d.ellipse([x + m * 20 * s - 5 * s, y - 8 * s, x + m * 20 * s + 5 * s, y + 2 * s], fill=hx("#111111"))


def esc_tanque_tiburon(d, t, dur, P, a):
    """Gran tanque de acuario con un tiburón blanco nadando; gente mirando."""
    x0, y0, x1, y1 = 70, a.get("y0", 700), W - 70, a.get("y1", 1480)
    d.rectangle([x0, y0, x1, y1], fill=hx("#1a5c8f", 200), outline=hx("#dff3ff"), width=12)
    d.rectangle([x0 + 6, y1 - 80, x1 - 6, y1 - 6], fill=hx("#c9b27a"))
    for i in range(5):  # rayos de luz
        x = x0 + 120 + i * 190
        d.polygon([(x, y0 + 6), (x + 60, y0 + 6), (x + 160, y1 - 80), (x + 60, y1 - 80)], fill=hx("#ffffff", 18))
    come = a.get("come")
    for i in range(6):
        if come and t > 0.8 + i * 0.25:
            continue
        fx = x0 + 120 + ((t * 60 + i * 150) % (x1 - x0 - 240))
        pez_chico(d, fx, y0 + 140 + (i * 97) % 500, 0.7, mira=1, color="#ffcc33" if i % 2 else "#ff8a3d")
    ciclo = (t * 0.25) % 1
    sx = lerp(x0 + 380, x1 - 380, 0.5 - 0.5 * math.cos(ciclo * 2 * math.pi))
    tiburon(d, sx, (y0 + y1) / 2 + math.sin(t * 1.3) * 30, a.get("s", 0.75) * pop(t, 0.05, 0.5), t)
    if a.get("gente", True):
        for i in range(5):
            figura(d, 160 + i * 190, 1560 + (i % 2) * 20, 0.55, color=["#3f6bff", "#e74c3c", "#2fbf71", "#9b59b6", "#ff9f1a"][i])
    if a.get("dia"):
        texto_centrado(d, W / 2, y0 + 90, a["dia"], 80 * max(pop(t, 0.3), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_mar_abierto(d, t, dur, P, a):
    """El tiburón cruza el océano abierto (o sale del tanque si libre=True)."""
    d.rectangle([0, 520, W, H], fill=hx("#0f4c7a", 160))
    for i in range(9):
        y = 520 + 14 * math.sin(t * 2 + i)
        d.arc([i * 130 - 40, y - 30, i * 130 + 90, y + 30], 200, 340, fill=hx("#dff3ff"), width=5)
    particulas(d, t, 25)
    k = ease_out(clamp(t / max(1.0, dur * 0.8)))
    if a.get("libre"):
        d.rectangle([60, 900, 300, 1400], outline=hx("#dff3ff", 160), width=8)
        x = lerp(250, W - 330, k)
    else:
        x = W / 2 + 40 + math.sin(t * 0.8) * 140
        for j in range(12):  # estela
            xx = x - 320 - j * 70
            if 0 < xx < W:
                d.ellipse([xx - 10, 1150 - 10, xx + 10, 1150 + 10], fill=hx("#ffffff", 120 - j * 9))
    tiburon(d, x, 1150, a.get("s", 0.8), t)
    if a.get("km"):
        texto_centrado(d, W / 2, 1450, a["km"], 90 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_tumba_tanque(d, t, dur, P, a):
    """Otros intentos: tiburón que no come, choca con el vidrio; x roja."""
    x0, y0, x1, y1 = 140, 760, W - 140, 1450
    d.rectangle([x0, y0, x1, y1], fill=hx("#1a5c8f", 170), outline=hx("#dff3ff"), width=10)
    x = lerp(x0 + 350, x1 - 300, 0.5 + 0.5 * math.sin(t * 1.6))
    tiburon(d, x, 1110, 0.55, t)
    if t % 1.9 < 0.25:
        texto_centrado(d, x1 - 40, 1060, "¡PUM!", 60, "#ffffff", borde=6, color_borde="#111111")
    if a.get("cruz") and t > 1.0:
        k = clamp((t - 1.0) / 0.4)
        d.line([(x0 + 60, y0 + 60), (lerp(x0 + 60, x1 - 60, k), lerp(y0 + 60, y1 - 60, k))], fill=hx(P["rojo"]), width=26)
        if k >= 1:
            k2 = clamp((t - 1.4) / 0.4)
            d.line([(x1 - 60, y0 + 60), (lerp(x1 - 60, x0 + 60, k2), lerp(y0 + 60, y1 - 60, k2))], fill=hx(P["rojo"]), width=26)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: palomas
def paloma(d, cx, cy, s, t, mira=1, cria=0.0, picotea=False, alas=False):
    """Paloma de ciudad. cria=1 -> pichón con plumón amarillo y pico grande."""
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    def Q(x, y):
        return (cx + m * x * s, cy + y * s)
    def box(x0, y0_, x1, y1_):
        a_, b_ = Q(x0, y0_), Q(x1, y1_)
        return [min(a_[0], b_[0]), min(a_[1], b_[1]), max(a_[0], b_[0]), max(a_[1], b_[1])]
    cuerpo = lerp_color("#8a93a6", "#e8d27a", cria)
    cuello = lerp_color("#4f8a7a", "#e8d27a", cria)
    pk = (math.sin(t * 8) * 0.5 + 0.5) * 40 if picotea else 0
    # patas
    for dx in (-20, 15):
        d.line([Q(dx, 60), Q(dx + 5, 110)], fill=hx("#e2544a"), width=max(2, int(8 * s)))
        d.line([Q(dx - 15, 110), Q(dx + 25, 110)], fill=hx("#e2544a"), width=max(2, int(7 * s)))
    # cola
    d.polygon([Q(-90, 0), Q(-190, -20), Q(-190, 30), Q(-90, 40)], fill=hx(lerp_color("#5b6275", "#e8d27a", cria)), outline=hx("#111111"))
    d.ellipse(box(-110, -55, 90, 75), fill=hx(cuerpo), outline=hx("#111111"), width=lw)
    # ala
    if alas:
        al = math.sin(t * 14) * 70
        d.polygon([Q(-60, -20), Q(40, -20), Q(-40, -130 - al)], fill=hx("#6f788b"), outline=hx("#111111"))
    else:
        d.chord(box(-90, -30, 50, 55), 180, 360, fill=hx(lerp_color("#6f788b", "#e0c86a", cria)), outline=hx("#111111"), width=lw)
        if cria < 0.5:
            for i in range(2):
                d.line([Q(-60 + i * 30, 5), Q(-30 + i * 30, 5)], fill=hx("#2b2f3a"), width=max(2, int(6 * s)))
    # cuello y cabeza
    hxc, hyc = 75, -60 + pk
    d.polygon([Q(30, -40), Q(90, -40 + pk * 0.6), Q(100, 10 + pk * 0.3), Q(50, 20)], fill=hx(cuello), outline=hx("#111111"))
    if cria < 0.5:
        d.polygon([Q(50, -20), Q(95, -30 + pk * 0.5), Q(98, 0 + pk * 0.3), Q(55, 5)], fill=hx("#9b6bb8"))
    r = lerp(38, 46, cria)
    d.ellipse(box(hxc - r, hyc - r, hxc + r, hyc + r), fill=hx(lerp_color("#7a8396", "#e8d27a", cria)), outline=hx("#111111"), width=lw)
    pico = lerp(30, 55, cria)
    d.polygon([Q(hxc + r - 6, hyc - 6), Q(hxc + r - 6 + pico, hyc + 4), Q(hxc + r - 6, hyc + 14)], fill=hx(lerp_color("#3a3a3a", "#c9a46a", cria)), outline=hx("#111111"))
    if cria < 0.5:
        d.ellipse(box(hxc + r - 14, hyc - 14, hxc + r + 6, hyc - 2), fill=hx("#f2f2f2"))
    e = Q(hxc + 10, hyc - 10)
    d.ellipse([e[0] - 9 * s, e[1] - 9 * s, e[0] + 9 * s, e[1] + 9 * s], fill=hx("#ff8a1a" if cria < 0.5 else "#111111"), outline=hx("#111111"))
    d.ellipse([e[0] - 4 * s, e[1] - 4 * s, e[0] + 4 * s, e[1] + 4 * s], fill=hx("#111111"))
    if cria > 0.5:  # plumón
        rnd = random.Random(8)
        for i in range(14):
            x, y = Q(rnd.uniform(-90, 80), rnd.uniform(-60, 60))
            d.line([(x, y), (x + rnd.uniform(-10, 10) * s, y - 18 * s)], fill=hx("#fff2a8"), width=max(1, int(3 * s)))


def ciudad_fondo(d, y_suelo=1500, color="#2a3550"):
    rnd = random.Random(12)
    x = 0
    while x < W:
        w = rnd.randint(110, 190)
        h = rnd.randint(300, 750)
        d.rectangle([x, y_suelo - h, x + w - 8, y_suelo], fill=hx(color), outline=hx("#111111"), width=3)
        for yy in range(int(y_suelo - h + 30), y_suelo - 40, 70):
            for xx in range(x + 18, x + w - 30, 45):
                if rnd.random() < 0.5:
                    d.rectangle([xx, yy, xx + 22, yy + 32], fill=hx("#ffd36b", 150))
        x += w
    d.rectangle([0, y_suelo, W, H], fill=hx("#5a5f6b"))


def esc_palomas_ciudad(d, t, dur, P, a):
    ciudad_fondo(d, 1500)
    for i in range(6):
        x = 120 + i * 170
        paloma(d, x, 1470 + (i % 2) * 40, 0.5 * pop(t, 0.1 + i * 0.08), t + i, mira=1 if i % 2 else -1, picotea=True)
    if a.get("pregunta"):
        texto_centrado(d, W / 2, 1050, "?", 300 * max(pop(t, 0.6), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_nido_paloma(d, t, dur, P, a):
    """Nido escondido bajo un puente/cornisa con pichones; padre alimentando."""
    d.rectangle([0, 560, W, 760], fill=hx("#6b6f7a"), outline=hx("#111111"), width=6)  # viga/puente
    for i in range(6):
        d.rectangle([i * 200 + 40, 760, i * 200 + 80, 1300], fill=hx("#555a66"), outline=hx("#111111"), width=4)
    d.rectangle([60, 1300, W - 60, 1360], fill=hx("#7a7f8a"), outline=hx("#111111"), width=5)  # cornisa
    d.chord([W / 2 - 260, 1180, W / 2 + 260, 1340], 0, 180, fill=hx("#8a6a3a"), outline=hx("#111111"), width=5)
    rnd = random.Random(5)
    for i in range(26):
        x = W / 2 + rnd.uniform(-240, 240)
        d.line([(x, 1270 + rnd.uniform(-15, 30)), (x + rnd.uniform(-60, 60), 1260 + rnd.uniform(-10, 20))], fill=hx("#b08a4a"), width=4)
    crece = a.get("crece", 0.0)
    if a.get("animar_crece"):
        crece = ease_out(clamp(t / max(1.0, dur * 0.8)))
    cria = 1 - clamp(crece * 1.2)
    sc = lerp(0.45, 0.6, crece)
    for j, dx in enumerate((-110, 100)):
        paloma(d, W / 2 + dx, 1215 - 60 * sc, sc * pop(t, 0.1 + j * 0.15), t, mira=1 if j else -1, cria=cria)
    if a.get("padre"):
        paloma(d, W / 2 + 330, 1180, 0.55, t, mira=-1, picotea=a.get("alimenta", False))
        if a.get("alimenta"):
            for i in range(4):
                z = (t * 1.2 + i * 0.25) % 1
                d.ellipse([W / 2 + 270 - z * 120 - 9, 1150 - 9, W / 2 + 270 - z * 120 + 9, 1150 + 9], fill=hx("#fff4d6", int(255 * (1 - z))))
    if a.get("dias"):
        texto_centrado(d, W / 2, 900, a["dias"], 110 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1480), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_buche(d, t, dur, P, a):
    """Paloma grande con el buche brillando: leche de buche."""
    paloma(d, W / 2 - 40, 1200, 1.5 * pop(t, 0.05, 0.5), t, mira=1)
    cx, cy = W / 2 - 40 + 95 * 1.5, 1200 - 5 * 1.5
    r = 55 + 8 * math.sin(t * 4)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#fff4d6", 200), outline=hx(P["dato"]), width=6)
    filas = a.get("datos", [])
    for i, txt in enumerate(filas):
        s = pop(t, 0.5 + i * 0.4)
        if s > 0.02:
            etiqueta(d, 300 + i * 480, a.get("y_datos", 1480), txt, s, tam=40)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_cual_joven(d, t, dur, P, a):
    """Dos palomas iguales: el joven ya parece adulto."""
    ciudad_fondo(d, 1450, "#334066")
    paloma(d, W / 2 - 230, 1340, 0.9 * pop(t, 0.1), t, mira=1, picotea=True)
    paloma(d, W / 2 + 230, 1340, 0.86 * pop(t, 0.3), t + 0.5, mira=-1)
    if a.get("revela") and t > 1.0:
        etiqueta(d, W / 2 + 230, 1060, "JOVEN", pop(t, 1.0), fondo_c=P["dato"], tam=40)
        etiqueta(d, W / 2 - 230, 1060, "ADULTO", pop(t, 1.1), tam=40)
    elif a.get("pregunta"):
        texto_centrado(d, W / 2, 1050, "?", 200 * max(pop(t, 0.5), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: cinco especies humanas
HUMANOS = {
    "sapiens": dict(alto=1.0, piel="#c98e62", ropa="#3f6bff", ceja=False, nombre="SAPIENS"),
    "neandertal": dict(alto=0.92, piel="#e0b48a", ropa="#8a5a2b", ceja=True, ancho=1.25, nombre="NEANDERTAL"),
    "denisovano": dict(alto=0.95, piel="#b07a52", ropa="#5a7a3a", ceja=True, ancho=1.15, nombre="DENISOVANO"),
    "floresiensis": dict(alto=0.6, piel="#a8734a", ropa="#7a4a8a", ceja=True, nombre="FLORESIENSIS"),
    "luzonensis": dict(alto=0.68, piel="#9a6a42", ropa="#2f8a7a", ceja=True, nombre="LUZONENSIS"),
}


def humano(d, cx, base, s, tipo="sapiens", alfa=255):
    """Humano genérico dibujado (no representa a nadie real)."""
    if s <= 0.02:
        return
    h = HUMANOS[tipo]
    s2 = s * h["alto"]
    an = h.get("ancho", 1.0)
    lw = max(2, int(5 * s2))
    o = hx("#111111", alfa)
    d.rectangle([cx - 30 * s2 * an, base - 120 * s2, cx - 6 * s2, base], fill=hx("#5a4030", alfa), outline=o, width=lw)
    d.rectangle([cx + 6 * s2, base - 120 * s2, cx + 30 * s2 * an, base], fill=hx("#5a4030", alfa), outline=o, width=lw)
    d.rounded_rectangle([cx - 58 * s2 * an, base - 290 * s2, cx + 58 * s2 * an, base - 105 * s2], 26 * s2, fill=hx(h["ropa"], alfa), outline=o, width=lw)
    for sg in (-1, 1):
        d.line([(cx + sg * 58 * s2 * an, base - 270 * s2), (cx + sg * 78 * s2 * an, base - 150 * s2)], fill=hx(h["piel"], alfa), width=int(26 * s2))
    d.ellipse([cx - 48 * s2, base - 400 * s2, cx + 48 * s2, base - 292 * s2], fill=hx(h["piel"], alfa), outline=o, width=lw)
    d.chord([cx - 52 * s2, base - 410 * s2, cx + 52 * s2, base - 320 * s2], 180, 360, fill=hx("#3a2414", alfa))
    if h["ceja"]:
        d.line([(cx - 40 * s2, base - 352 * s2), (cx + 40 * s2, base - 352 * s2)], fill=hx("#3a2414", alfa), width=max(2, int(12 * s2)))
    for ex in (-17, 17):
        d.ellipse([cx + (ex - 6) * s2, base - 345 * s2, cx + (ex + 6) * s2, base - 331 * s2], fill=hx("#111111", alfa))


def esc_cinco_humanos(d, t, dur, P, a):
    """Cinco tipos de humanos en fila; los que no están en 'quedan' se desvanecen."""
    tipos = a.get("tipos", ["neandertal", "denisovano", "sapiens", "floresiensis", "luzonensis"])
    quedan = a.get("quedan")
    yb = a.get("y", 1430)
    d.rectangle([0, yb, W, yb + 14], fill=hx("#ffffff", 60))
    n = len(tipos)
    for i, tp in enumerate(tipos):
        x = W / (n + 1) * (i + 1)
        s = pop(t, 0.1 + i * 0.15)
        alfa = 255
        if quedan is not None and tp not in quedan:
            alfa = int(255 * (1 - clamp((t - 0.8 - i * 0.2) / 0.6)) * 0.85 + 30)
        humano(d, x, yb, 0.95 * s, tp, alfa)
        if a.get("nombres", True) and s > 0.5:
            d.text((x, yb + 45 + (i % 2) * 42), HUMANOS[tp]["nombre"], font=fuente(26), fill=hx("#ffffff", alfa), anchor="mm", stroke_width=4, stroke_fill=hx("#111111", alfa))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_mapa_humanos(d, t, dur, P, a):
    """Mapa simplificado del Viejo Mundo con dónde vivía cada tipo de humano."""
    tierra = "#3f7a4a"
    d.polygon([(330, 900), (560, 880), (640, 1050), (600, 1300), (520, 1480), (440, 1400), (380, 1150), (300, 1020)], fill=hx(tierra), outline=hx("#111111"))  # África
    d.polygon([(300, 620), (560, 560), (600, 760), (520, 860), (360, 850), (300, 760)], fill=hx(tierra), outline=hx("#111111"))  # Europa
    d.polygon([(560, 560), (1000, 520), (1060, 760), (940, 940), (760, 1000), (640, 880), (600, 760)], fill=hx(tierra), outline=hx("#111111"))  # Asia
    for x, y, r in ((900, 1130, 30), (980, 1060, 25), (1010, 1170, 20)):  # islas
        d.ellipse([x - r * 1.5, y - r, x + r * 1.5, y + r], fill=hx(tierra), outline=hx("#111111"), width=3)
    pins = a.get("pins", [["SAPIENS", 480, 1150], ["NEANDERTALES", 420, 700], ["DENISOVANOS", 820, 720], ["FLORES", 900, 1200], ["LUZÓN", 980, 1010]])
    for i, (txt, x, y) in enumerate(pins):
        s = pop(t, 0.3 + i * 0.3)
        if s <= 0.02:
            continue
        d.ellipse([x - 18 * s, y - 18 * s, x + 18 * s, y + 18 * s], fill=hx(P["dato"]), outline=hx("#111111"), width=3)
        d.text((x, y - 45 * s), txt, font=fuente(int(32 * s) + 1), fill=hx("#ffffff"), anchor="mm", stroke_width=4, stroke_fill=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1500), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_adn_mezcla(d, t, dur, P, a):
    """Doble hélice con un tramo de otro color: ADN neandertal en nosotros."""
    adn(d, W / 2, 1150, 600, t)
    k = pop(t, 0.6)
    if k > 0.02:
        y = 1150 + 120
        d.rounded_rectangle([W / 2 - 170, y - 40, W / 2 + 170, y + 40], 14, outline=hx(P["rojo"]), width=8)
    if a.get("valor"):
        texto_centrado(d, W / 2, 1540 if a.get("abajo") else 740, a["valor"], 110 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 610), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: cero absoluto
def esc_termometro(d, t, dur, P, a):
    """Termómetro que baja hasta un valor; muestra °C y K."""
    cx, top, bot = W / 2 - 160, 680, 1450
    d.rounded_rectangle([cx - 45, top, cx + 45, bot], 45, fill=hx("#e8eef2"), outline=hx("#111111"), width=6)
    d.ellipse([cx - 80, bot - 60, cx + 80, bot + 100], fill=hx("#3fa9ff"), outline=hx("#111111"), width=6)
    nivel = a.get("nivel", 0.05)
    k = ease_out(clamp(t / 1.4))
    f = lerp(a.get("desde", 0.7), nivel, k)
    yv = lerp(bot - 30, top + 40, f)
    d.rectangle([cx - 22, yv, cx + 22, bot], fill=hx("#3fa9ff"))
    for i in range(9):
        y = top + 60 + i * 80
        d.line([(cx + 45, y), (cx + 75, y)], fill=hx("#ffffff"), width=5)
    if a.get("valor"):
        texto_centrado(d, W / 2 + 210, 960, a["valor"], 110 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111", ancho_max=560)
    if a.get("valor2"):
        texto_centrado(d, W / 2 + 210, 1110, a["valor2"], 60 * max(pop(t, 0.6), 0.01), "#ffffff", borde=6, color_borde="#111111", ancho_max=560)
    if t > 0.4:  # escarcha
        rnd = random.Random(3)
        for i in range(int(24 * clamp((1 - f) * 1.2))):
            x, y = rnd.uniform(60, W - 60), rnd.uniform(560, 1500)
            r = rnd.uniform(6, 14)
            d.line([(x - r, y), (x + r, y)], fill=hx("#dff3ff", 160), width=3)
            d.line([(x, y - r), (x, y + r)], fill=hx("#dff3ff", 160), width=3)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_moleculas(d, t, dur, P, a):
    """Caja con partículas que se mueven; 'frio' de 0 (caliente) a 1 (casi quietas)."""
    x0, y0, x1, y1 = 140, 720, W - 140, 1460
    frio = a.get("frio", 0.0)
    if a.get("enfria"):
        frio = ease_out(clamp(t / max(1.0, dur * 0.8)))
    col = lerp_color("#ff6a3d", "#7fd3ff", frio)
    d.rounded_rectangle([x0, y0, x1, y1], 30, fill=hx("#0d1b2a", 160), outline=hx(col), width=8)
    rnd = random.Random(9)
    vel = lerp(1.0, 0.04, frio)
    for i in range(22):
        bx, by = rnd.uniform(x0 + 60, x1 - 60), rnd.uniform(y0 + 60, y1 - 60)
        ph, w = rnd.uniform(0, 6.28), rnd.uniform(3, 7)
        amp = 70 * vel
        x = bx + math.sin(t * w + ph) * amp
        y = by + math.cos(t * w * 1.3 + ph) * amp
        x, y = clamp((x - x0 - 30) / (x1 - x0 - 60)) * (x1 - x0 - 60) + x0 + 30, clamp((y - y0 - 30) / (y1 - y0 - 60)) * (y1 - y0 - 60) + y0 + 30
        d.ellipse([x - 24, y - 24, x + 24, y + 24], fill=hx(col), outline=hx("#111111"), width=3)
        if vel > 0.3:
            d.line([(x - math.cos(t * w + ph) * 50 * vel, y + math.sin(t * w * 1.3 + ph) * 50 * vel), (x, y)], fill=hx(col, 90), width=6)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_espacio_frio(d, t, dur, P, a):
    estrellas(d, 120)
    if a.get("nebulosa"):
        cx, cy = W / 2, 1100
        for i in range(6, 0, -1):
            r = 60 + i * 45 + 10 * math.sin(t + i)
            d.ellipse([cx - r * 1.6, cy - r * 0.6, cx + r * 1.6, cy + r * 0.6], fill=hx("#7fb8ff", 22 + i * 4))
        d.polygon([(cx - 420, cy - 200), (cx, cy), (cx - 420, cy + 200)], fill=hx("#a8c8ff", 60))
        d.polygon([(cx + 420, cy - 200), (cx, cy), (cx + 420, cy + 200)], fill=hx("#a8c8ff", 60))
        d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=hx("#ffffff"))
    else:
        tierra_r = 160 * pop(t, 0.1)
        if tierra_r > 2:
            d.ellipse([W / 2 - tierra_r, 1150 - tierra_r, W / 2 + tierra_r, 1150 + tierra_r], fill=hx("#2f6fb5"), outline=hx("#111111"), width=5)
            d.ellipse([W / 2 - tierra_r * 0.6, 1150 - tierra_r * 0.5, W / 2 + tierra_r * 0.1, 1150 + tierra_r * 0.2], fill=hx("#3f9a4a"))
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1450), a["valor"], 110 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_laser_frio(d, t, dur, P, a):
    """Laboratorio: láseres que atrapan una nubecita de átomos."""
    cx, cy = W / 2, 1100
    d.rounded_rectangle([cx - 300, cy - 300, cx + 300, cy + 300], 40, fill=hx("#1b2733"), outline=hx("#9aa3c0"), width=8)
    for ang in (0, math.pi / 2, math.pi / 4, -math.pi / 4):
        dx, dy = math.cos(ang) * 520, math.sin(ang) * 520
        alfa = int(120 + 60 * math.sin(t * 6 + ang))
        d.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=hx("#ff3d6a", alfa), width=10)
    rnd = random.Random(2)
    enc = clamp(t / 1.5)
    for i in range(40):
        r = lerp(240, 50, enc) * rnd.random()
        ang = rnd.uniform(0, 6.28) + t * 0.5
        x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=hx("#7fd3ff"))
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1500), a["valor"], 70 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: narval
def narval(d, cx, cy, s, t, mira=1, colmillo=1.0, color="#9aa6b2"):
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 2) * 12 * s
    pts = []
    for k in range(21):
        f = k / 20
        pts.append((cx + m * lerp(260, -260, f) * s, cy - 80 * math.sin(math.pi * min(1, f * 1.05 + 0.06)) * s + ond * f))
    for k in range(20, -1, -1):
        f = k / 20
        pts.append((cx + m * lerp(260, -260, f) * s, cy + 70 * math.sin(math.pi * min(1, f * 1.05 + 0.06)) * s + ond * f))
    d.polygon(pts, fill=hx(color), outline=hx("#111111"))
    rnd = random.Random(6)
    for i in range(26):  # manchas
        x = cx + m * rnd.uniform(-200, 200) * s
        y = cy + rnd.uniform(-55, 20) * s
        r = rnd.uniform(5, 12) * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#5f6b78"))
    d.polygon([(cx + m * 260 * s, cy - 10 * s), (cx + m * 260 * s, cy + 30 * s), (cx + m * 200 * s, cy + 10 * s)], fill=hx(color))
    xc, yc = cx - m * 260 * s, cy + ond
    d.polygon([(xc, yc), (xc - m * 110 * s, yc - 70 * s), (xc - m * 70 * s, yc), (xc - m * 110 * s, yc + 70 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(cx + m * 60 * s, cy + 50 * s), (cx + m * 10 * s, cy + 120 * s), (cx + m * 110 * s, cy + 55 * s)], fill=hx("#7f8b97"), outline=hx("#111111"))
    d.ellipse([cx + m * 190 * s - 8 * s, cy - 22 * s, cx + m * 190 * s + 8 * s, cy - 6 * s], fill=hx("#111111"))
    if colmillo > 0.01:
        L = 360 * s * colmillo
        x0, y0 = cx + m * 250 * s, cy - 5 * s
        x1, y1 = x0 + m * L, y0 - L * 0.18
        d.polygon([(x0, y0 - 12 * s), (x1, y1), (x0, y0 + 12 * s)], fill=hx("#f3ead2"), outline=hx("#111111"))
        for j in range(1, 12):  # espiral
            f = j / 12
            x, y = lerp(x0, x1, f), lerp(y0, y1, f)
            w = 12 * s * (1 - f)
            d.line([(x - m * 6 * s, y - w), (x + m * 6 * s, y + w)], fill=hx("#b8a77a"), width=max(1, int(3 * s)))


def hielo_artico(d, y=640):
    d.rectangle([0, y, W, H], fill=hx("#0f4c7a", 150))
    rnd = random.Random(4)
    for i in range(6):
        x = rnd.uniform(-60, W)
        w = rnd.uniform(140, 300)
        d.polygon([(x, y), (x + w, y), (x + w - 30, y + 40), (x + 20, y + 40)], fill=hx("#eaf6ff"), outline=hx("#9fc3d9"))


def esc_narval(d, t, dur, P, a):
    hielo_artico(d, a.get("y_hielo", 620))
    particulas(d, t, 20)
    k = a.get("colmillo", 1.0)
    if a.get("crece"):
        k = ease_out(clamp((t - 0.3) / 1.4))
    narval(d, a.get("x", W / 2 - 200), a.get("y", 1150), a.get("s", 0.85) * pop(t, 0.05, 0.5), t, colmillo=k)
    if a.get("metros"):
        x0 = W / 2 - 200 + 250 * 0.85
        d.line([(x0, 1290), (x0 + 306, 1235)], fill=hx(P["dato"]), width=6)
        texto_centrado(d, x0 + 160, 1330, a["metros"], 64 * max(pop(t, 0.6), 0.01), P["dato"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_diente(d, t, dur, P, a):
    """Corte del colmillo: es un diente con nervio por dentro."""
    cx, cy = W / 2, 1100
    L = 380
    d.polygon([(cx - 120, cy - L), (cx + 120, cy - L), (cx + 60, cy + L), (cx - 60, cy + L)], fill=hx("#f3ead2"), outline=hx("#111111"))
    d.polygon([(cx - 40, cy - L + 40), (cx + 40, cy - L + 40), (cx + 18, cy + L - 20), (cx - 18, cy + L - 20)], fill=hx("#ff8a8a"))
    if a.get("nervios"):
        k = clamp(t / 1.2)
        rnd = random.Random(1)
        for i in range(18):
            y = cy - L + 80 + i * 38
            if (i / 18) > k:
                break
            w = lerp(110, 50, i / 18)
            dx = rnd.choice((-1, 1))
            d.line([(cx, y), (cx + dx * w, y - 20)], fill=hx(P["dato"]), width=4)
            if 0.5 < math.sin(t * 8 + i) :
                d.ellipse([cx + dx * w - 8, y - 28, cx + dx * w + 8, y - 12], fill=hx("#ffffff"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_duelo_narvales(d, t, dur, P, a):
    hielo_artico(d, 620)
    k = 0.5 + 0.5 * math.sin(t * 2)
    narval(d, W / 2 - 330 + 30 * k, 1080, 0.55, t, mira=1)
    narval(d, W / 2 + 330 - 30 * k, 1180, 0.55, t + 1, mira=-1)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_unicornio(d, t, dur, P, a):
    """Mercado antiguo: colmillo vendido como 'cuerno de unicornio'."""
    d.rectangle([140, 1250, W - 140, 1330], fill=hx("#6b4a2a"), outline=hx("#111111"), width=5)
    for x in (180, W - 180):
        d.rectangle([x - 20, 1330, x + 20, 1560], fill=hx("#5a3d22"), outline=hx("#111111"), width=4)
    ang = -0.12
    L = 760 * pop(t, 0.1)
    x0, y0 = W / 2 - L / 2, 1220
    x1, y1 = W / 2 + L / 2, 1220 + L * ang
    if L > 10:
        d.polygon([(x0, y0 - 18), (x1, y1), (x0, y0 + 18)], fill=hx("#f3ead2"), outline=hx("#111111"))
        for j in range(1, 14):
            f = j / 14
            x, y = lerp(x0, x1, f), lerp(y0, y1, f)
            w = 18 * (1 - f)
            d.line([(x - 8, y - w), (x + 8, y + w)], fill=hx("#b8a77a"), width=3)
    if a.get("precio"):
        etiqueta(d, W / 2 + 230, 1060, a["precio"], pop(t, 0.6), fondo_c="#ffd36b", tam=40)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: pan y arroz
def trigo(d, x, base, s, t=0):
    sway = math.sin(t * 2 + x) * 8 * s
    d.line([(x, base), (x + sway, base - 260 * s)], fill=hx("#c9a24a"), width=max(2, int(6 * s)))
    for i in range(7):
        y = base - 200 * s - i * 18 * s
        for sg in (-1, 1):
            d.ellipse([x + sway + sg * 10 * s - 9 * s, y - 13 * s, x + sway + sg * 10 * s + 9 * s, y + 13 * s], fill=hx("#e8c25a"), outline=hx("#8a6a1a"))


def arroz_planta(d, x, base, s, t=0):
    sway = math.sin(t * 2 + x) * 6 * s
    for k in (-1, 0, 1):
        d.line([(x, base), (x + k * 40 * s + sway, base - 230 * s)], fill=hx("#4f9a3f"), width=max(2, int(6 * s)))
    for i in range(6):
        y = base - 210 * s + i * 16 * s
        d.ellipse([x + 40 * s + sway + i * 6 * s - 7 * s, y - 10 * s, x + 40 * s + sway + i * 6 * s + 7 * s, y + 10 * s], fill=hx("#e8e0b0"), outline=hx("#8a7a3a"))


def esc_campos(d, t, dur, P, a):
    """Dos campos: trigo en tierra seca / arroz en agua con lluvia."""
    modo = a.get("modo", "ambos")
    yb = 1450
    if modo in ("ambos", "trigo"):
        x0, x1 = (0, W / 2) if modo == "ambos" else (0, W)
        d.rectangle([x0, yb, x1, H], fill=hx("#8a6a3a"))
        n = 5 if modo == "ambos" else 9
        for i in range(n):
            trigo(d, x0 + 60 + i * (x1 - x0 - 120) / max(1, n - 1), yb, 1.2, t)
        if a.get("sol", True):
            r = 70
            sx = x0 + (x1 - x0) / 2
            d.ellipse([sx - r, 780 - r, sx + r, 780 + r], fill=hx("#ffcc33"))
    if modo in ("ambos", "arroz"):
        x0, x1 = (W / 2, W) if modo == "ambos" else (0, W)
        d.rectangle([x0, yb - 40, x1, H], fill=hx("#3a7ab5", 200))
        n = 5 if modo == "ambos" else 9
        for i in range(n):
            arroz_planta(d, x0 + 60 + i * (x1 - x0 - 120) / max(1, n - 1), yb, 1.2, t)
        rnd = random.Random(5)
        for i in range(30 if modo == "arroz" else 16):  # lluvia
            x = rnd.uniform(x0 + 10, x1 - 10)
            y = (rnd.uniform(700, 1500) + t * 700) % 800 + 700
            d.line([(x, y), (x - 8, y + 34)], fill=hx("#9fd0ff", 170), width=4)
    if modo == "ambos":
        d.line([(W / 2, 700), (W / 2, H)], fill=hx("#ffffff", 120), width=4)
    for txt, x in a.get("titulos", []):
        etiqueta(d, x, 1000, txt, pop(t, 0.4), tam=42)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def pan(d, cx, cy, s):
    if s <= 0.02:
        return
    d.chord([cx - 170 * s, cy - 120 * s, cx + 170 * s, cy + 80 * s], 180, 360, fill=hx("#d9953f"), outline=hx("#111111"), width=5)
    d.rectangle([cx - 170 * s, cy - 20 * s, cx + 170 * s, cy + 40 * s], fill=hx("#d9953f"), outline=hx("#111111"), width=5)
    for i in range(3):
        x = cx - 80 * s + i * 80 * s
        d.line([(x - 25 * s, cy - 70 * s), (x + 25 * s, cy - 40 * s)], fill=hx("#f2c27a"), width=max(2, int(8 * s)))


def plato_arroz(d, cx, cy, s):
    if s <= 0.02:
        return
    d.ellipse([cx - 160 * s, cy - 90 * s, cx + 160 * s, cy + 70 * s], fill=hx("#f7f4ea"), outline=hx("#111111"), width=4)
    d.chord([cx - 175 * s, cy - 100 * s, cx + 175 * s, cy + 140 * s], 0, 180, fill=hx("#3f6bff"), outline=hx("#111111"), width=5)
    rnd = random.Random(2)
    for i in range(30):
        x, y = cx + rnd.uniform(-130, 130) * s, cy + rnd.uniform(-90, 10) * s
        if (x - cx) ** 2 / (150 * s) ** 2 + (y - cy + 30 * s) ** 2 / (90 * s) ** 2 < 1:
            d.ellipse([x - 7 * s, y - 3 * s, x + 7 * s, y + 3 * s], fill=hx("#e0dccb"))


def esc_pan_arroz(d, t, dur, P, a):
    izq, der = a.get("izq", True), a.get("der", True)
    if izq:
        pan(d, W / 2 - 280 if der else W / 2, 1150, (0.85 if der else 1.5) * pop(t, 0.1))
    if der:
        plato_arroz(d, W / 2 + 280 if izq else W / 2, 1150, (0.85 if izq else 1.5) * pop(t, 0.3))
    if izq and der and a.get("vs", True):
        texto_centrado(d, W / 2, 1140, "VS", 90 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: cangrejos (carcinización)
def crustaceo(d, cx, cy, s, t, forma=1.0, color="#e2544a", concha=False, espinas=False):
    """forma 0 = cuerpo largo con cola (tipo langosta); 1 = cangrejo (cola escondida)."""
    if s <= 0.02:
        return
    lw = max(2, int(4 * s))
    k = clamp(forma)
    cola_l = lerp(260, 0, k)
    ancho = lerp(90, 170, k)
    alto = lerp(70, 110, k)
    # patas
    for i in range(4):
        for sg in (-1, 1):
            bx = cx + sg * ancho * 0.6 * s
            by = cy + (-30 + i * 25) * s
            ang = sg * (0.6 + i * 0.25) + math.sin(t * 6 + i) * 0.08
            mx, my = bx + sg * 70 * s, by + 40 * s
            ex, ey = mx + sg * 30 * s, my + 70 * s
            pl = lerp(0.8, 1.6 if espinas else 1.0, k)
            d.line([(bx, by), (bx + (mx - bx) * pl, by + (my - by) * pl), (bx + (ex - bx) * pl, by + (ey - by) * pl)], fill=hx(color), width=max(2, int(10 * s)))
    # cola
    if cola_l > 5:
        n = 5
        for i in range(n):
            x = cx - ancho * s - (i + 0.5) * cola_l / n * s
            r = lerp(alto * 0.6, alto * 0.35, i / n) * s
            d.ellipse([x - cola_l / n * 0.7 * s, cy - r, x + cola_l / n * 0.7 * s, cy + r], fill=hx(color), outline=hx("#111111"), width=lw)
        xc = cx - ancho * s - cola_l * s
        d.polygon([(xc, cy), (xc - 60 * s, cy - 45 * s), (xc - 60 * s, cy + 45 * s)], fill=hx(color), outline=hx("#111111"))
    if concha:
        d.ellipse([cx - 260 * s, cy - 150 * s, cx - 20 * s, cy + 90 * s], fill=hx("#d9b98a"), outline=hx("#111111"), width=lw)
        d.arc([cx - 210 * s, cy - 100 * s, cx - 70 * s, cy + 40 * s], 0, 300, fill=hx("#8a6a3a"), width=max(2, int(6 * s)))
    # caparazón
    d.ellipse([cx - ancho * s, cy - alto * s, cx + ancho * s, cy + alto * s], fill=hx(color), outline=hx("#111111"), width=lw)
    if espinas:
        for i in range(9):
            ang = math.pi + i * math.pi / 8
            x, y = cx + math.cos(ang) * ancho * 0.85 * s, cy + math.sin(ang) * alto * 0.85 * s
            d.polygon([(x - 8 * s, y), (x + 8 * s, y), (x, y - 22 * s)], fill=hx("#ffffff", 160))
    # pinzas
    for sg in (-1, 1) if k > 0.4 else (1,):
        px = cx + sg * (ancho + 60) * s if k > 0.4 else cx + (ancho + 90) * s
        py = cy - (alto + 30) * s if k > 0.4 else cy - 20 * s
        d.line([(cx + sg * ancho * 0.7 * s, cy - alto * 0.5 * s), (px, py)], fill=hx(color), width=max(2, int(16 * s)))
        ab = 0.3 + 0.2 * math.sin(t * 5)
        d.pieslice([px - 40 * s, py - 40 * s, px + 40 * s, py + 40 * s], -60 + 40 * ab * sg, 300 - 40 * ab * sg, fill=hx(color), outline=hx("#111111"), width=lw)
    # ojos
    for dx in (-30, 30):
        ex, ey = cx + dx * s, cy - alto * s - 30 * s
        d.line([(ex, cy - alto * 0.8 * s), (ex, ey)], fill=hx(color), width=max(2, int(7 * s)))
        d.ellipse([ex - 12 * s, ey - 12 * s, ex + 12 * s, ey + 12 * s], fill=hx("#ffffff"), outline=hx("#111111"), width=lw)
        d.ellipse([ex - 5 * s, ey - 5 * s, ex + 5 * s, ey + 5 * s], fill=hx("#111111"))


def esc_cangrejizar(d, t, dur, P, a):
    """Un animal de cuerpo largo se va convirtiendo en cangrejo."""
    fondo_mar(d, t)
    k = a.get("forma", None)
    if k is None:
        k = ease_out(clamp((t - 0.4) / max(1.0, dur * 0.7)))
    crustaceo(d, a.get("x", W / 2 + 80), 1250, a.get("s", 1.15) * pop(t, 0.05, 0.5), t, forma=k, color=a.get("color", "#e2544a"),
              concha=a.get("concha", False), espinas=a.get("espinas", False))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_cinco_cangrejos(d, t, dur, P, a):
    """Árbol: un ancestro y cinco ramas que terminan en cangrejo."""
    base = (W / 2, 1480)
    cols = ["#e2544a", "#ff9f1a", "#9b59b6", "#2fbf71", "#3f6bff"]
    n = a.get("n", 5)
    for i in range(n):
        s = pop(t, 0.2 + i * 0.25)
        if s <= 0.02:
            continue
        x = 150 + i * (W - 300) / 4
        y = 860 if i % 2 == 0 else 1040
        d.line([base, (lerp(base[0], x, s), lerp(base[1], y + 90, s))], fill=hx("#dff3ff"), width=8)
        crustaceo(d, x, y, 0.3 * s, t + i, forma=1.0, color=cols[i % 5])
    if a.get("ancestro", True):
        crustaceo(d, base[0], base[1] + 30, 0.35, t, forma=0.0, color="#c8a27a")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ventaja_cangrejo(d, t, dur, P, a):
    """Cuerpo plano y cola escondida: corre de lado y se mete en grietas."""
    fondo_mar(d, t)
    for x0 in (120, 760):  # rocas
        d.polygon([(x0, 1450), (x0 + 60, 1200), (x0 + 160, 1180), (x0 + 220, 1450)], fill=hx("#5a5f6b"), outline=hx("#111111"))
    x = W / 2 + math.sin(t * 2) * 220
    crustaceo(d, x, 1360, 0.7, t * 2, forma=1.0)
    for i, txt in enumerate(a.get("datos", [])):
        etiqueta(d, W / 2, 860 + i * 110, txt, pop(t, 0.4 + i * 0.4), tam=42)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: fuegos artificiales
def estallido(d, cx, cy, r, color, k, n=18):
    if r <= 2:
        return
    alfa = int(255 * (1 - clamp((k - 0.6) / 0.4)))
    for i in range(n):
        ang = i / n * 2 * math.pi
        x0, y0 = cx + math.cos(ang) * r * 0.25, cy + math.sin(ang) * r * 0.25
        x1, y1 = cx + math.cos(ang) * r, cy + math.sin(ang) * r + k * 40
        d.line([(x0, y0), (x1, y1)], fill=hx(color, alfa), width=6)
        d.ellipse([x1 - 9, y1 - 9, x1 + 9, y1 + 9], fill=hx("#ffffff", alfa))


def esc_fuegos(d, t, dur, P, a):
    cielo = a.get("cielo")
    if cielo:
        d.rectangle([0, 0, W, H], fill=hx(cielo, 210))
    else:
        estrellas(d, 60)
    ciudad_fondo(d, 1520, "#141b2e")
    cols = a.get("colores", ["#ff3d3d", "#2fdc5a", "#ffd23d", "#ff8a1a", "#d04dff"])
    pos = [(260, 820), (800, 760), (540, 1000), (330, 1180), (780, 1180)]
    for i, col in enumerate(cols):
        ph = (t * 0.6 + i * 0.37) % 1
        x, y = pos[i % len(pos)]
        estallido(d, x, y, ease_out(ph) * a.get("r", 230), col, ph)
    if a.get("grande"):
        texto_centrado(d, W / 2, 1650 if a.get("abajo") else 640, a["grande"], 90 * max(pop(t, 0.3), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_metales(d, t, dur, P, a):
    """Cada metal da un color: tarjetas con llama de color."""
    filas = a.get("filas", [["ESTRONCIO", "#ff3d3d"], ["BARIO", "#2fdc5a"], ["SODIO", "#ffd23d"], ["COBRE", "#3d7bff"]])
    for i, (txt, col) in enumerate(filas):
        s = pop(t, 0.2 + i * 0.35)
        if s <= 0.02:
            continue
        y = 760 + i * 190
        d.rounded_rectangle([140, y - 75, W - 140, y + 75], 20, fill=hx("#f2efe6"), outline=hx("#111111"), width=5)
        texto_centrado(d, 430, y, txt, 50 * s, "#111111", ancho_max=520)
        fx, fy = W - 300, y + 40
        f = 1 + 0.1 * math.sin(t * 9 + i)
        d.polygon([(fx - 40, fy), (fx, fy - 110 * f * s), (fx + 40, fy)], fill=hx(col), outline=hx("#111111"))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.2), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ventana_azul(d, t, dur, P, a):
    """Barra de temperatura: el azul vive en una franja angosta."""
    x0, x1, y = 140, W - 140, 1100
    for i in range(60):
        f = i / 59
        d.rectangle([lerp(x0, x1, f), y - 50, lerp(x0, x1, f) + (x1 - x0) / 59 + 1, y + 50], fill=hx(lerp_color("#3a2a6a", "#ff5a1a", f)))
    d.rectangle([x0, y - 50, x1, y + 50], outline=hx("#111111"), width=5)
    zx0, zx1 = lerp(x0, x1, 0.42), lerp(x0, x1, 0.52)
    d.rectangle([zx0, y - 80, zx1, y + 80], outline=hx("#3d9bff"), width=10)
    texto_centrado(d, (zx0 + zx1) / 2, y - 140, "AZUL", 56, "#3d9bff", borde=6, color_borde="#111111")
    texto_centrado(d, x0 + 90, y + 120, "FRÍO", 40, "#ffffff", borde=4, color_borde="#111111")
    texto_centrado(d, x1 - 90, y + 120, "CALIENTE", 40, "#ffffff", borde=4, color_borde="#111111")
    k = 0.47 + 0.35 * math.sin(t * 1.5) if a.get("mueve", True) else 0.47
    mx = lerp(x0, x1, k)
    d.polygon([(mx - 26, y + 70), (mx + 26, y + 70), (mx, y + 30)], fill=hx("#ffffff"), outline=hx("#111111"))
    dentro = 0.42 <= k <= 0.52
    col = "#3d9bff" if dentro else ("#7a6a9a" if k < 0.42 else "#f2f2f2")
    r = 110 + 10 * math.sin(t * 7)
    d.ellipse([W / 2 - r, 1400 - r * 0.6, W / 2 + r, 1400 + r * 0.6], fill=hx(col, 220))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: ballenas
def esc_ballena_nada(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#0a3a5a", 120))
    particulas(d, t, 30)
    ballena_azul(d, W / 2 + math.sin(t * 0.6) * 60, a.get("y", 1150), a.get("s", 0.95) * pop(t, 0.05, 0.6), t)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1450), a["grande"], 100 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_lampara(d, t, dur, P, a):
    """Lámpara de aceite de los años 1800."""
    cx, cy = W / 2, 1150
    d.ellipse([cx - 160, cy + 60, cx + 160, cy + 200], fill=hx("#b88a3a"), outline=hx("#111111"), width=6)
    d.rectangle([cx - 40, cy - 40, cx + 40, cy + 80], fill=hx("#8a6a2a"), outline=hx("#111111"), width=5)
    d.chord([cx - 110, cy - 330, cx + 110, cy - 10], 0, 360, fill=hx("#ffffff", 50), outline=hx("#dff3ff"), width=6)
    f = 1 + 0.12 * math.sin(t * 11)
    d.polygon([(cx - 30, cy - 50), (cx, cy - 50 - 120 * f), (cx + 30, cy - 50)], fill=hx("#ffb02e"), outline=hx("#ff6a1a"))
    for i in range(3):
        r = 220 + i * 70 + 10 * math.sin(t * 3 + i)
        d.ellipse([cx - r, cy - 110 - r, cx + r, cy - 110 + r], outline=hx("#ffd36b", 50 - i * 14), width=6)
    if a.get("grande"):
        texto_centrado(d, W / 2, 1480, a["grande"], 90 * max(pop(t, 0.3), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 650), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: atún
def atun(d, cx, cy, s, t, mira=1, boca=0.6, color="#2b4c7e"):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    def Q(x, y):
        return (cx + m * x * s, cy + y * s)
    ond = math.sin(t * 8) * 18
    d.polygon([Q(-250, 0), Q(-330, -90 + ond), Q(-300, 0), Q(-330, 90 + ond)], fill=hx(color), outline=hx("#111111"))
    for i in range(5):  # aletillas amarillas
        d.polygon([Q(-200 + i * 22, -55), Q(-190 + i * 22, -75), Q(-180 + i * 22, -52)], fill=hx("#ffd23d"))
        d.polygon([Q(-200 + i * 22, 52), Q(-190 + i * 22, 72), Q(-180 + i * 22, 50)], fill=hx("#ffd23d"))
    pts = [Q(x, y) for x, y in ((-260, 0), (-150, -75), (60, -105), (200, -60), (250, -12 - boca * 18), (250, 12 + boca * 18), (200, 60), (60, 100), (-150, 70))]
    d.polygon(pts, fill=hx(color), outline=hx("#111111"))
    d.polygon([Q(-200, 10), Q(60, 30), Q(200, 30), Q(240, 10), Q(200, 58), Q(60, 98), Q(-150, 66)], fill=hx("#c9d3de"))
    d.polygon([Q(-40, -100), Q(20, -180), Q(60, -102)], fill=hx(color), outline=hx("#111111"))
    d.polygon([Q(40, 20), Q(-60, 70), Q(60, 40)], fill=hx("#7d8fa8"), outline=hx("#111111"))
    d.arc([min(Q(100, -60)[0], Q(170, 60)[0]), Q(0, -60)[1], max(Q(100, -60)[0], Q(170, 60)[0]), Q(0, 60)[1]], -70 if m > 0 else 110, 70 if m > 0 else 250, fill=hx("#111111"), width=lw)
    ex, ey = Q(195, -25)
    d.ellipse([ex - 16 * s, ey - 16 * s, ex + 16 * s, ey + 16 * s], fill=hx("#ffffff"), outline=hx("#111111"), width=lw)
    d.ellipse([ex - 7 * s, ey - 7 * s, ex + 7 * s, ey + 7 * s], fill=hx("#111111"))


def esc_atun_nada(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#0a4a7a", 120))
    particulas(d, t, 30)
    para = a.get("para", False)
    x = W / 2 if para else W / 2 + math.sin(t * 0.9) * 60
    if a.get("agua", True) and not para:  # flujo de agua por la boca
        for i in range(7):
            k = ((t * 1.4 + i / 7) % 1)
            xx = lerp(x + 420, x + 40, k)
            yy = 1150 + (i - 3) * 14 * (1 - k)
            d.line([(xx, yy), (xx + 40, yy)], fill=hx("#bfe6ff", int(220 * (1 - k))), width=6)
    atun(d, x, 1150, a.get("s", 1.3) * pop(t, 0.05, 0.5), 0 if para else t, mira=1, boca=0.8)
    if para:
        for i in range(6):
            yy = 1050 - ((t * 120 + i * 60) % 300)
            d.ellipse([x + 300 - 10, yy - 10, x + 300 + 10, yy + 10], outline=hx("#ffffff", 160), width=3)
        texto_centrado(d, W / 2, 1480, a.get("grande", "SIN OXÍGENO"), 80 * max(pop(t, 0.4), 0.01), P["rojo"], borde=8, color_borde="#111111")
    elif a.get("grande"):
        texto_centrado(d, W / 2, 1480, a["grande"], 90 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_branquias(d, t, dur, P, a):
    """Corte de branquias: agua entra, oxígeno pasa a la sangre."""
    cx, cy = W / 2, 1120
    for i in range(6):
        y = cy - 200 + i * 80
        d.rounded_rectangle([cx - 180, y - 25, cx + 180, y + 25], 25, fill=hx("#e24a5a"), outline=hx("#111111"), width=4)
        for j in range(12):
            d.line([(cx - 160 + j * 30, y - 25), (cx - 160 + j * 30, y + 25)], fill=hx("#a8283a"), width=3)
    flujo = a.get("flujo", 1.0)
    for i in range(10):
        k = ((t * 0.8 * flujo + i / 10) % 1) if flujo > 0 else 0.0
        if flujo <= 0:
            continue
        x = lerp(80, W - 80, k)
        y = cy - 230 + (i % 7) * 80
        d.line([(x, y), (x + 50, y)], fill=hx("#bfe6ff", 200), width=6)
        if 0.35 < k < 0.65:
            d.ellipse([x - 12, y + 18, x + 12, y + 42], fill=hx("#ffffff"), outline=hx("#3d9bff"), width=3)
    texto_centrado(d, 220, cy + 330, "AGUA", 44, "#bfe6ff", borde=4, color_borde="#111111")
    texto_centrado(d, W - 220, cy + 330, "O₂ → SANGRE" if flujo > 0 else "O₂: CASI CERO", 44, "#ffffff" if flujo > 0 else P["rojo"], borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_pez_bombea(d, t, dur, P, a):
    """Pez común quieto que bombea agua abriendo y cerrando boca y opérculo."""
    d.rectangle([0, 0, W, H], fill=hx("#0a4a7a", 120))
    particulas(d, t, 20)
    b = 0.5 + 0.5 * math.sin(t * 5)
    atun(d, W / 2, 1150, 1.0 * pop(t, 0.05), 0, boca=b, color="#d8892a")
    texto_centrado(d, W / 2, 1450, "ABRE Y CIERRA", 64 * max(pop(t, 0.4), 0.01), "#ffffff", borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: papel doblado
def esc_doblar_papel(d, t, dur, P, a):
    """Una hoja que se dobla: el número de capas se duplica."""
    n0, n1 = a.get("desde", 0), a.get("hasta", 7)
    k = clamp((t - 0.3) / max(0.5, dur * 0.7))
    n = int(round(lerp(n0, n1, k)))
    capas = 2 ** n
    ancho = 700 / (2 ** (n / 2))
    alto = min(600, 6 * capas)
    cx, base = W / 2, 1400
    if capas <= 32:
        for i in range(capas):
            y = base - (i + 1) * (alto / capas)
            d.rectangle([cx - ancho / 2, y, cx + ancho / 2, y + alto / capas - 1], fill=hx("#f6f3ea"), outline=hx("#9a9a9a"), width=1)
    else:
        d.rectangle([cx - max(ancho, 30) / 2, base - alto, cx + max(ancho, 30) / 2, base], fill=hx("#f6f3ea"), outline=hx("#9a9a9a"), width=2)
        for i in range(0, int(alto), 6):
            d.line([(cx - max(ancho, 30) / 2, base - i), (cx + max(ancho, 30) / 2, base - i)], fill=hx("#c8c8c8"), width=1)
    d.line([(100, base), (W - 100, base)], fill=hx("#ffffff", 120), width=4)
    yt = a.get("y_txt", 1520)
    texto_centrado(d, W / 2, yt, f"{n} DOBLECES", 64, "#ffffff", borde=6, color_borde="#111111")
    texto_centrado(d, W / 2, yt + 90, f"{capas:,} CAPAS".replace(",", "."), 56, P["dato"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_torre_papel(d, t, dur, P, a):
    """Altura del papel doblado comparada con algo conocido."""
    estrellas(d, 50) if a.get("espacio") else None
    cx, base = W / 2 - 170, 1450
    k = ease_out(clamp((t - 0.2) / 1.2))
    h = lerp(30, a.get("alto", 700), k)
    d.rectangle([cx - 40, base - h, cx + 40, base], fill=hx("#f6f3ea"), outline=hx("#111111"), width=4)
    obj = a.get("objeto", "")
    ox = W / 2 + 200
    if obj == "luna":
        r = 150
        d.ellipse([ox - r, 520 - r, ox + r, 520 + r], fill=hx("#d9d9d9"), outline=hx("#111111"), width=5)
        for (dx, dy, rr) in ((-50, -30, 30), (40, 40, 22), (60, -60, 18)):
            d.ellipse([ox + dx - rr, 520 + dy - rr, ox + dx + rr, 520 + dy + rr], fill=hx("#b5b5b5"))
        d.ellipse([ox - 70, base - 140, ox + 70, base], fill=hx("#3d7bff"), outline=hx("#111111"), width=4)
        d.polygon([(ox - 40, base - 110), (ox + 10, base - 120), (ox + 30, base - 60), (ox - 20, base - 40)], fill=hx("#2fbf71"))
    elif obj == "edificio":
        bh = a.get("alto_obj", 600)
        d.rectangle([ox - 110, base - bh, ox + 110, base], fill=hx("#4a5a7a"), outline=hx("#111111"), width=4)
        for yy in range(int(base - bh + 30), base - 20, 50):
            for xx in (ox - 70, ox - 10, ox + 50):
                d.rectangle([xx, yy, xx + 30, yy + 25], fill=hx("#ffd36b"))
    elif obj == "cuaderno":
        d.rectangle([ox - 130, base - 60, ox + 130, base], fill=hx("#3f6bff"), outline=hx("#111111"), width=4)
    d.line([(80, base), (W - 80, base)], fill=hx("#ffffff", 120), width=4)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1580), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_rollo_papel(d, t, dur, P, a):
    """Estudiante (figura genérica) con una tira de papel larguísima."""
    base = 1450
    figura(d, 230, base, 1.0 * pop(t, 0.1), brazos=1.0)
    k = ease_out(clamp((t - 0.3) / 1.5))
    x1 = lerp(330, W + 200, k)
    d.rectangle([300, base - 140, x1, base - 120], fill=hx("#f6f3ea"), outline=hx("#9a9a9a"), width=2)
    d.ellipse([280, base - 170, 360, base - 90], fill=hx("#f6f3ea"), outline=hx("#111111"), width=4)
    if a.get("grande"):
        texto_centrado(d, W / 2, 1100, a["grande"], 110 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: los 33 mineros
def esc_mina(d, t, dur, P, a):
    """Corte de la montaña: superficie, túnel y refugio a 700 m."""
    d.rectangle([0, 0, W, 560], fill=hx("#f0a35a", 90))
    d.polygon([(0, 560), (300, 470), (620, 520), (W, 460), (W, H), (0, H)], fill=hx("#8a5a3a"))
    for i in range(8):
        y = 620 + i * 140
        d.line([(0, y), (W, y + (i % 2) * 30)], fill=hx("#6e452c"), width=4)
    # túnel en zigzag
    pts = [(180, 540), (820, 760), (220, 980), (840, 1200), (330, 1420)]
    for p0, p1 in zip(pts, pts[1:]):
        d.line([p0, p1], fill=hx("#3a2516"), width=40)
    rx, ry = 330, 1420
    d.rounded_rectangle([rx - 140, ry - 60, rx + 140, ry + 60], 20, fill=hx("#2a1a10"), outline=hx("#ffd36b" if a.get("luz") else "#111111"), width=5)
    if a.get("mineros", True):
        for i in range(5):
            x = rx - 100 + i * 50
            d.ellipse([x - 12, ry - 10, x + 12, ry + 14], fill=hx("#e9b88a"))
            d.chord([x - 15, ry - 22, x + 15, ry + 4], 180, 360, fill=hx("#ffd23d"))
            d.ellipse([x - 4, ry - 18, x + 4, ry - 10], fill=hx("#ffffff"))
    if a.get("derrumbe"):
        rnd = random.Random(int(t * 6))
        for i in range(30):
            x = rnd.uniform(500, 900); y = rnd.uniform(700, 1000)
            d.polygon([(x, y), (x + 30, y + 10), (x + 10, y + 30)], fill=hx("#5a3a22"))
        d.rectangle([640, 820, 900, 900], fill=hx("#5a3a22"))
    if a.get("sonda"):
        k = clamp((t - 0.2) / 1.5) if a.get("sube") is None else a["sube"]
        y = lerp(560, ry - 70, k if not a.get("bajando", False) else k)
        d.line([(W - 260, 560), (W - 260, y)], fill=hx("#d0d0d0"), width=10)
        d.line([(W - 260, y), (rx + 140, ry - 50)], fill=hx("#d0d0d0", 0), width=1)
    if a.get("capsula") is not None:
        k = a["capsula"] if isinstance(a["capsula"], float) else ease_out(clamp((t - 0.3) / max(1.0, dur * 0.7)))
        d.line([(W - 260, 560), (W - 260, ry)], fill=hx("#1a120a"), width=46)
        y = lerp(ry - 40, 520, k)
        d.rounded_rectangle([W - 290, y - 70, W - 230, y + 70], 25, fill=hx("#ffffff"), outline=hx("#111111"), width=4)
        d.rectangle([W - 290, y - 20, W - 230, y + 20], fill=hx("#d52b1e"))
    texto_centrado(d, 150, 1500, "700 m", 54, "#ffffff", borde=6, color_borde="#111111") if a.get("prof", True) else None
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 660), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_campamento(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#101830", 200))
    estrellas(d, 70)
    d.rectangle([0, 1400, W, H], fill=hx("#8a5a3a"))
    for i, x in enumerate((180, 440, 700, 940)):
        d.polygon([(x - 110, 1400), (x, 1240), (x + 110, 1400)], fill=hx(["#3f6bff", "#e2544a", "#2fbf71", "#ffb02e"][i]), outline=hx("#111111"))
        d.line([(x + 80, 1400), (x + 80, 1200)], fill=hx("#dddddd"), width=5)
        d.rectangle([x + 80, 1200, x + 160, 1250], fill=hx("#ffffff"), outline=hx("#111111"))
        d.rectangle([x + 80, 1225, x + 160, 1250], fill=hx("#d52b1e"))
        d.rectangle([x + 80, 1200, x + 105, 1225], fill=hx("#0039a6"))
    f = 1 + 0.15 * math.sin(t * 9)
    d.polygon([(W / 2 - 50, 1460), (W / 2, 1460 - 120 * f), (W / 2 + 50, 1460)], fill=hx("#ff8a1a"))
    for i, x in enumerate((360, 470, 640, 740)):
        figura(d, x, 1560, 0.55, brazos=1.0, color=["#9b59b6", "#3f6bff", "#2fbf71", "#e2544a"][i])
    if a.get("grande"):
        texto_centrado(d, W / 2, 900, a["grande"], 110 * max(pop(t, 0.3), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_nota(d, t, dur, P, a):
    """Papel con el mensaje escrito a mano."""
    s = pop(t, 0.2, 0.5)
    ang = math.sin(t * 1.5) * 2
    cx, cy = W / 2, 1050
    w, h = 820 * s, 380 * s
    if s > 0.02:
        d.rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], fill=hx("#fbf6e4"), outline=hx("#111111"), width=5)
        for i in range(1, 6):
            d.line([(cx - w / 2 + 20, cy - h / 2 + i * h / 6), (cx + w / 2 - 20, cy - h / 2 + i * h / 6)], fill=hx("#b9d3ef"), width=2)
        d.line([(cx - w / 2 + 70 * s, cy - h / 2), (cx - w / 2 + 70 * s, cy + h / 2)], fill=hx("#ef9a9a"), width=3)
        lin = a.get("lineas", ["ESTAMOS BIEN", "EN EL REFUGIO", "LOS 33"])
        for i, l in enumerate(lin):
            texto_centrado(d, cx + 20, cy - h / 2 + (i + 1) * h / (len(lin) + 1), l, 64 * s, "#c0392b", ancho_max=700)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_racion(d, t, dur, P, a):
    """Dos cucharadas de atún y un poco de leche cada 48 horas."""
    cx = W / 2
    for i in range(2):
        s = pop(t, 0.2 + i * 0.4)
        x = cx - 200 + i * 160
        d.ellipse([x - 60 * s, 1100 - 40 * s, x + 60 * s, 1100 + 40 * s], fill=hx("#c0c6cc"), outline=hx("#111111"), width=4)
        d.ellipse([x - 40 * s, 1090 - 22 * s, x + 40 * s, 1090 + 22 * s], fill=hx("#d9a47a"))
        d.line([(x + 50 * s, 1100), (x + 190 * s, 1180)], fill=hx("#c0c6cc"), width=max(2, int(14 * s)))
    s = pop(t, 1.0)
    if s > 0.02:
        x = cx + 230
        d.polygon([(x - 50 * s, 1000), (x + 50 * s, 1000), (x + 40 * s, 1180), (x - 40 * s, 1180)], fill=hx("#ffffff", 120), outline=hx("#111111"))
        d.rectangle([x - 42 * s, 1130, x + 42 * s, 1178], fill=hx("#ffffff"))
    texto_centrado(d, cx, 1360, a.get("grande", "CADA 48 HORAS"), 80 * max(pop(t, 1.3), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: calamar volador
def calamar(d, cx, cy, s, t, ang=0.0, abierto=0.0, color="#e2675a"):
    """Calamar visto de lado; ang en radianes (0 = cabeza a la derecha). abierto 0..1 aletas y brazos extendidos."""
    if s <= 0.02:
        return
    ca, sa = math.cos(ang), math.sin(ang)
    def Q(x, y):
        return (cx + (x * ca - y * sa) * s, cy + (x * sa + y * ca) * s)
    lw = max(2, int(4 * s))
    # brazos (delante de la cabeza, hacia la derecha)
    for i in range(6):
        ab = (i - 2.5) * lerp(6, 22, abierto)
        ond = math.sin(t * 6 + i) * 6
        d.line([Q(120, (i - 2.5) * 8), Q(200, ab + ond), Q(260, ab * 1.4 + ond)], fill=hx(color), width=max(2, int(9 * s)))
    if abierto > 0.3:
        d.polygon([Q(130, -20), Q(250, -35 * abierto - 20), Q(250, 35 * abierto + 20), Q(130, 20)], fill=hx(color, 110))
    # manto
    d.polygon([Q(-230, 0), Q(-120, -55), Q(100, -45), Q(130, 0), Q(100, 45), Q(-120, 55)], fill=hx(color), outline=hx("#111111"))
    # aletas en la punta
    ex = lerp(40, 90, abierto)
    d.polygon([Q(-230, 0), Q(-150, -ex), Q(-120, -30)], fill=hx(color), outline=hx("#111111"))
    d.polygon([Q(-230, 0), Q(-150, ex), Q(-120, 30)], fill=hx(color), outline=hx("#111111"))
    for i in range(6):
        p = Q(-80 + i * 30, -10 + (i % 2) * 20)
        d.ellipse([p[0] - 6 * s, p[1] - 6 * s, p[0] + 6 * s, p[1] + 6 * s], fill=hx("#a8372e"))
    e = Q(95, -12)
    d.ellipse([e[0] - 18 * s, e[1] - 18 * s, e[0] + 18 * s, e[1] + 18 * s], fill=hx("#ffffff"), outline=hx("#111111"), width=lw)
    d.ellipse([e[0] - 8 * s, e[1] - 8 * s, e[0] + 8 * s, e[1] + 8 * s], fill=hx("#111111"))


def mar_superficie(d, y=1150, t=0.0):
    d.rectangle([0, y, W, H], fill=hx("#0b4f86", 200))
    pts = [(x, y + math.sin(x / 70 + t * 2) * 10) for x in range(0, W + 20, 20)]
    d.line(pts, fill=hx("#bfe6ff"), width=6)


def esc_calamar_vuela(d, t, dur, P, a):
    d.rectangle([0, 0, W, 1150], fill=hx("#3a6ea8"))
    d.ellipse([90, 820, 240, 970], fill=hx("#ffe08a"))
    mar_superficie(d, 1150, t)
    ciclo = a.get("k")
    k = ciclo if ciclo is not None else ((t * 0.45) % 1.15)
    k = min(k, 1.0)
    x = lerp(120, W - 120, k)
    y = 1150 - math.sin(k * math.pi) * a.get("altura", 380)
    ang = -math.cos(k * math.pi) * 0.5 + math.pi  # vuela con el manto por delante
    # chorro de agua al salir
    if k < 0.35:
        for i in range(8):
            q = i / 8
            d.ellipse([x - 240 * (1 + q) - 10, y + 40 * q - 10, x - 240 * (1 + q) + 10, y + 40 * q + 10], fill=hx("#dff3ff", int(200 * (1 - q))))
    if a.get("estela", True):
        for i in range(1, 12):
            kk = k - i * 0.03
            if kk <= 0:
                break
            xx = lerp(120, W - 120, kk); yy = 1150 - math.sin(kk * math.pi) * a.get("altura", 380)
            d.ellipse([xx - 5, yy - 5, xx + 5, yy + 5], fill=hx("#ffffff", 150 - i * 12))
    calamar(d, x, y, a.get("s", 0.8), t, ang=ang, abierto=clamp((k - 0.15) / 0.2) if k < 0.9 else 0.4)
    if a.get("medida"):
        d.line([(120, 1230), (W - 120, 1230)], fill=hx("#ffffff"), width=5)
        for xx in (120, W - 120):
            d.line([(xx, 1205), (xx, 1255)], fill=hx("#ffffff"), width=5)
        texto_centrado(d, W / 2, 1300, a["medida"], 70, P["dato"], borde=7, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_calamar_chorro(d, t, dur, P, a):
    """Bajo el agua: el calamar se impulsa expulsando agua por su sifón."""
    d.rectangle([0, 0, W, H], fill=hx("#0a4a7a", 140))
    particulas(d, t, 30)
    pulso = (math.sin(t * 4) + 1) / 2
    x = W / 2 + 80 + pulso * 60
    calamar(d, x, 1150, 1.0 * pop(t, 0.05), t, ang=math.pi, abierto=0.0)
    for i in range(10):
        q = ((t * 1.5 + i / 10) % 1)
        d.ellipse([x - 120 - q * 420 - 14, 1170 + math.sin(i) * 20 * q - 14, x - 120 - q * 420 + 14, 1170 + math.sin(i) * 20 * q + 14], fill=hx("#dff3ff", int(210 * (1 - q))))
    texto_centrado(d, W / 2, 1480, a.get("grande", "CHORRO DE AGUA"), 70 * max(pop(t, 0.4), 0.01), "#ffffff", borde=7, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: rana congelada
def rana(d, cx, cy, s, t, hielo=0.0, color="#8a6a3a", salta=False):
    if s <= 0.02:
        return
    lw = max(2, int(4 * s))
    col = lerp_color(color, "#cfe8ff", hielo * 0.7)
    dy = -abs(math.sin(t * 3)) * 60 * s if salta else 0
    cy = cy + dy
    for sg in (-1, 1):  # patas traseras
        d.ellipse([cx + sg * 90 * s - 70 * s, cy + 10 * s, cx + sg * 90 * s + 70 * s, cy + 90 * s], fill=hx(col), outline=hx("#111111"), width=lw)
        d.ellipse([cx + sg * 150 * s - 50 * s, cy + 70 * s, cx + sg * 150 * s + 40 * s, cy + 100 * s], fill=hx(col), outline=hx("#111111"), width=lw)
    d.ellipse([cx - 120 * s, cy - 70 * s, cx + 120 * s, cy + 80 * s], fill=hx(col), outline=hx("#111111"), width=lw)
    # antifaz típico de la rana de bosque
    d.polygon([(cx - 100 * s, cy - 40 * s), (cx - 40 * s, cy - 55 * s), (cx - 30 * s, cy - 20 * s), (cx - 95 * s, cy - 10 * s)], fill=hx("#3a2a18"))
    d.polygon([(cx + 100 * s, cy - 40 * s), (cx + 40 * s, cy - 55 * s), (cx + 30 * s, cy - 20 * s), (cx + 95 * s, cy - 10 * s)], fill=hx("#3a2a18"))
    for sg in (-1, 1):
        ex, ey = cx + sg * 60 * s, cy - 70 * s
        d.ellipse([ex - 30 * s, ey - 30 * s, ex + 30 * s, ey + 30 * s], fill=hx(col), outline=hx("#111111"), width=lw)
        if hielo > 0.7:
            d.line([(ex - 14 * s, ey), (ex + 14 * s, ey)], fill=hx("#111111"), width=lw)
        else:
            d.ellipse([ex - 13 * s, ey - 13 * s, ex + 13 * s, ey + 13 * s], fill=hx("#111111"))
    d.arc([cx - 60 * s, cy - 20 * s, cx + 60 * s, cy + 30 * s], 20, 160, fill=hx("#111111"), width=lw)
    if hielo > 0.05:
        rnd = random.Random(5)
        for i in range(int(18 * hielo)):
            x = cx + rnd.uniform(-130, 130) * s; y = cy + rnd.uniform(-90, 90) * s
            r = rnd.uniform(6, 14) * s
            for k in range(3):
                an = k * math.pi / 3
                d.line([(x - math.cos(an) * r, y - math.sin(an) * r), (x + math.cos(an) * r, y + math.sin(an) * r)], fill=hx("#ffffff", 220), width=max(1, int(3 * s)))


def esc_rana(d, t, dur, P, a):
    hielo = a.get("hielo", None)
    if hielo is None:
        hielo = clamp((t - 0.3) / max(0.5, dur * 0.6)) if a.get("congela") else (1 - clamp((t - 0.3) / max(0.5, dur * 0.6)) if a.get("descongela") else 0.0)
    fondo = lerp_color("#2f5a2a", "#9fc6e8", hielo)
    d.rectangle([0, 1300, W, H], fill=hx(fondo, 180))
    for i in range(14):  # hojas en el suelo
        x = 60 + i * 75
        d.ellipse([x - 40, 1300 + (i % 3) * 20, x + 40, 1340 + (i % 3) * 20], fill=hx(lerp_color("#8a5a2a", "#d8ecff", hielo)))
    if hielo > 0.3:
        rnd = random.Random(2)
        for i in range(40):
            x = rnd.uniform(0, W); y = (rnd.uniform(0, 1300) + t * 60) % 1300
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=hx("#ffffff", 180))
    rana(d, W / 2, 1180, a.get("s", 1.4) * pop(t, 0.05, 0.5), t, hielo=hielo, salta=a.get("salta", False))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1480), a["grande"], 84 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_latido(d, t, dur, P, a):
    """Monitor de corazón: late, se detiene o vuelve a latir."""
    modo = a.get("modo", "late")  # late | para | vuelve
    x0, x1, yb = 100, W - 100, 1100
    d.rounded_rectangle([x0 - 30, yb - 300, x1 + 30, yb + 300], 30, fill=hx("#06120a"), outline=hx("#2fdc5a"), width=6)
    pts = []
    for i in range(240):
        x = lerp(x0, x1, i / 239)
        ph = (i / 40 - t * 1.2) % 1
        activo = modo == "late" or (modo == "vuelve" and i / 239 < clamp(t / max(1.0, dur * 0.8))) or (modo == "para" and i / 239 > clamp(t / max(1.0, dur * 0.6)))
        y = yb
        if activo and 0.0 < ph < 0.12:
            y = yb - math.sin(ph / 0.12 * math.pi * 2) * 180
        pts.append((x, y))
    d.line(pts, fill=hx("#2fdc5a"), width=6)
    r = 70 + (10 * math.sin(t * 8) if modo != "para" else 0)
    texto_centrado(d, W / 2, yb + 400, {"late": "♥ LATE", "para": "SE DETIENE", "vuelve": "♥ VUELVE A LATIR"}[modo], 70, P["rojo"] if modo == "para" else "#2fdc5a", borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_glucosa(d, t, dur, P, a):
    """El hígado manda azúcar a los órganos: protege las células del hielo."""
    hx_, hy = W / 2, 1250
    d.ellipse([hx_ - 200, hy - 90, hx_ + 120, hy + 90], fill=hx("#9b3b2f"), outline=hx("#111111"), width=5)
    texto_centrado(d, hx_ - 40, hy, "HÍGADO", 44, "#ffffff", borde=4, color_borde="#111111")
    organos = [(250, 820, "CORAZÓN"), (W - 250, 820, "CÉLULAS")]
    for (ox, oy, txt) in organos:
        d.ellipse([ox - 110, oy - 80, ox + 110, oy + 80], fill=hx("#e2544a", 220), outline=hx("#111111"), width=5)
        texto_centrado(d, ox, oy, txt, 38, "#ffffff", borde=4, color_borde="#111111")
        for i in range(6):
            q = ((t * 0.7 + i / 6) % 1)
            x = lerp(hx_ - 40, ox, q); y = lerp(hy - 90, oy + 80, q)
            d.rectangle([x - 12, y - 12, x + 12, y + 12], fill=hx("#ffffff"), outline=hx("#c8c8c8"), width=2)
    texto_centrado(d, W / 2, 1460, a.get("grande", "AZÚCAR = ANTICONGELANTE"), 60 * max(pop(t, 0.4), 0.01), P["dato"], borde=6, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: Amazonas sin puentes
def selva(d, y0, y1, t=0.0, seed=3):
    rnd = random.Random(seed)
    for i in range(int((y1 - y0) / 18)):
        x = rnd.uniform(-40, W + 40); y = rnd.uniform(y0, y1)
        r = rnd.uniform(40, 90)
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx(rnd.choice(["#1f6b34", "#2a8a43", "#18592b", "#2f9a4c"])))


def esc_rio_selva(d, t, dur, P, a):
    """Río ancho cruzando la selva; botes; nivel del agua opcional."""
    d.rectangle([0, 0, W, H], fill=hx("#1d4d2a", 200))
    nivel = a.get("nivel", 0.0)
    if nivel is None:
        nivel = 0.0
    if a.get("crece"):
        nivel = clamp((t - 0.3) / max(0.5, dur * 0.6))
    ancho = lerp(300, 620, nivel)
    yc = 1150
    selva(d, 500, yc - ancho / 2 + 60, seed=3)
    selva(d, yc + ancho / 2 - 60, 1900, seed=7)
    d.rectangle([0, yc - ancho / 2, W, yc + ancho / 2], fill=hx("#a8773a"))
    for i in range(6):
        y = yc - ancho / 2 + 30 + i * (ancho - 60) / 5
        xs = [(x, y + math.sin(x / 90 + t * 2 + i) * 6) for x in range(0, W + 20, 30)]
        d.line(xs, fill=hx("#c99a5a"), width=3)
    if a.get("botes", True):
        for i, v in enumerate((90, -70)):
            x = (W / 2 + t * v + i * 400) % (W + 300) - 150
            y = yc + (i - 0.5) * ancho * 0.4
            d.polygon([(x - 90, y - 15), (x + 90, y - 15), (x + 60, y + 20), (x - 60, y + 20)], fill=hx("#f2efe6"), outline=hx("#111111"))
            d.rectangle([x - 30, y - 55, x + 30, y - 15], fill=hx("#3f6bff"), outline=hx("#111111"))
    if a.get("puente"):
        d.rectangle([W / 2 - 50, yc - ancho / 2 - 80, W / 2 + 50, yc + ancho / 2 + 80], fill=hx("#d0d0d0"), outline=hx("#111111"), width=5)
        d.line([(W / 2, yc - ancho / 2 - 80), (W / 2, yc + ancho / 2 + 80)], fill=hx("#ffd23d"), width=4)
    if a.get("tachado"):
        d.line([(160, yc - 220), (W - 160, yc + 220)], fill=hx(P["rojo"]), width=24)
        d.line([(160, yc + 220), (W - 160, yc - 220)], fill=hx(P["rojo"]), width=24)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1520), a["grande"], 86 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_mapa_amazonas(d, t, dur, P, a):
    """Mapa simple: el río cruza de oeste a este, con pocas ciudades y casi sin carreteras."""
    d.rectangle([0, 0, W, H], fill=hx("#123a22", 160))
    d.polygon([(80, 760), (W - 60, 700), (W - 40, 1500), (120, 1560)], fill=hx("#2a8a43"), outline=hx("#111111"))
    k = ease_out(clamp((t - 0.2) / 1.4))
    pts = [(lerp(120, W - 60, i / 30), 1130 + math.sin(i / 3.0) * 60 + (i - 15) * 2) for i in range(31)]
    n = max(2, int(31 * k))
    d.line(pts[:n], fill=hx("#5aa0ff"), width=18)
    for (i, nom) in a.get("ciudades", [(6, "IQUITOS"), (16, "MANAOS"), (29, "MACAPÁ")]):
        if i < n:
            x, y = pts[i]
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=hx("#ffd23d"), outline=hx("#111111"), width=3)
            texto_centrado(d, clamp(x, 120, W - 120), y - 50, nom, 34, "#ffffff", borde=4, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1460), a["grande"], 76 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: hormiga que cae
def edificio_alto(d, x, y_base, ancho, alto, color="#4a5a7a"):
    d.rectangle([x, y_base - alto, x + ancho, y_base], fill=hx(color), outline=hx("#111111"), width=4)
    for yy in range(int(y_base - alto + 30), int(y_base) - 20, 60):
        for xx in range(int(x) + 20, int(x + ancho) - 30, 55):
            d.rectangle([xx, yy, xx + 28, yy + 30], fill=hx("#ffd36b"))


def esc_hormiga_cae(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#6fa8dc", 140))
    edificio_alto(d, 60, 1600, 360, 1200)
    d.rectangle([0, 1600, W, H], fill=hx("#5a7a3a"))
    k = clamp((t - 0.2) / max(1.0, dur * 0.85))
    x = 600 + math.sin(t * 3) * 40
    y = lerp(420, 1560, k) if a.get("cae", True) else 1560
    hormiga(d, x, y, a.get("s", 0.9), t, ang=t * 2 if a.get("gira", True) and y < 1560 else 0.0)
    if a.get("viento"):
        for i in range(6):
            yy = y + 60 + i * 35
            d.line([(x - 60, yy + (t * 200 % 30)), (x - 60, yy + 20 + (t * 200 % 30))], fill=hx("#ffffff", 160), width=4)
            d.line([(x + 60, yy + (t * 200 % 30)), (x + 60, yy + 20 + (t * 200 % 30))], fill=hx("#ffffff", 160), width=4)
    if a.get("vel"):
        texto_centrado(d, 780, 1000, a["vel"], 64, P["dato"], borde=7, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1720), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2 + 160, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=44, sub=a.get("sub"))


def esc_peso_aire(d, t, dur, P, a):
    """Balanza: el peso empuja hacia abajo, el aire frena. En la hormiga, casi empatan."""
    tipo = a.get("quien", "hormiga")
    cx, cy = W / 2, 1150
    if tipo == "hormiga":
        hormiga(d, cx, cy, 1.4 * pop(t, 0.1), t)
        abajo, arriba = 140, 130
    else:
        figura(d, cx, cy + 160, 1.1 * pop(t, 0.1), brazos=1.0)
        abajo, arriba = 380, 90
    k = pop(t, 0.4)
    d.line([(cx, cy + 120), (cx, cy + 120 + abajo * k)], fill=hx(P["rojo"]), width=22)
    d.polygon([(cx - 40, cy + 120 + abajo * k), (cx + 40, cy + 120 + abajo * k), (cx, cy + 180 + abajo * k)], fill=hx(P["rojo"]))
    d.line([(cx + 230, cy + 60), (cx + 230, cy + 60 - arriba * k)], fill=hx("#bfe6ff"), width=22)
    d.polygon([(cx + 190, cy + 60 - arriba * k), (cx + 270, cy + 60 - arriba * k), (cx + 230, cy - arriba * k)], fill=hx("#bfe6ff"))
    texto_centrado(d, cx - 200, cy + 200, "PESO", 46, P["rojo"], borde=5, color_borde="#111111")
    texto_centrado(d, cx + 230, cy + 120, "AIRE", 46, "#bfe6ff", borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_tamanos_caida(d, t, dur, P, a):
    """Del más chico al más grande: velocidad al caer."""
    filas = a.get("filas", [["HORMIGA", "LENTA", "hormiga"], ["RATÓN", "SE LEVANTA", "raton"], ["PERSONA", "PELIGRO", "persona"]])
    for i, (txt, val, ic) in enumerate(filas):
        s = pop(t, 0.2 + i * 0.4)
        if s <= 0.02:
            continue
        y = 800 + i * 230
        d.rounded_rectangle([110, y - 95, W - 110, y + 95], 20, fill=hx("#f2efe6"), outline=hx("#111111"), width=5)
        if ic == "hormiga":
            hormiga(d, 230, y, 0.45 * s, t)
        elif ic == "raton":
            d.ellipse([170, y - 40, 300, y + 40], fill=hx("#9a9a9a"), outline=hx("#111111"), width=4)
            d.ellipse([260, y - 55, 300, y - 15], fill=hx("#c0c0c0"), outline=hx("#111111"), width=3)
            d.line([(170, y), (120, y + 30)], fill=hx("#9a9a9a"), width=5)
        else:
            figura(d, 235, y + 85, 0.55 * s, brazos=1.0)
        texto_centrado(d, 520, y, txt, 50 * s, "#111111", ancho_max=360)
        texto_centrado(d, W - 260, y, val, 46 * s, P["rojo"] if i == len(filas) - 1 else "#2a7a3a", ancho_max=320)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.2), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: pingüino
def pinguino(d, cx, base, s, t, inclina=0.0, pies=True):
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    ang = inclina
    def Q(x, y):
        return (cx + (x * math.cos(ang) - y * math.sin(ang)) * s, base + (x * math.sin(ang) + y * math.cos(ang)) * s)
    pts = [Q(x, y) for x, y in ((-110, -40), (-130, -220), (-90, -360), (0, -400), (90, -360), (130, -220), (110, -40), (0, 0))]
    d.polygon(pts, fill=hx("#1b1f2a"), outline=hx("#111111"))
    pz = [Q(x, y) for x, y in ((-80, -50), (-95, -220), (-55, -330), (55, -330), (95, -220), (80, -50), (0, -15))]
    d.polygon(pz, fill=hx("#f4f1ea"))
    d.polygon([Q(-55, -330), Q(-90, -300), Q(-60, -250)], fill=hx("#ffb02e"))
    d.polygon([Q(55, -330), Q(90, -300), Q(60, -250)], fill=hx("#ffb02e"))
    for sg in (-1, 1):
        e = Q(sg * 32, -350)
        d.ellipse([e[0] - 10 * s, e[1] - 10 * s, e[0] + 10 * s, e[1] + 10 * s], fill=hx("#111111"))
    d.polygon([Q(-15, -330), Q(15, -330), Q(0, -290)], fill=hx("#ff8a1a"), outline=hx("#111111"))
    ala = math.sin(t * 3) * 0.1
    d.polygon([Q(-120, -260), Q(-170, -110 + ala * 100), Q(-115, -120)], fill=hx("#1b1f2a"), outline=hx("#111111"))
    d.polygon([Q(120, -260), Q(170, -110 - ala * 100), Q(115, -120)], fill=hx("#1b1f2a"), outline=hx("#111111"))
    if pies:
        for sg in (-1, 1):
            f = Q(sg * 45, 0)
            d.ellipse([f[0] - 45 * s, f[1] - 14 * s, f[0] + 45 * s, f[1] + 14 * s], fill=hx("#ff8a1a"), outline=hx("#111111"), width=lw)


def esc_pinguino_hielo(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#1a2a4a", 150))
    d.rectangle([0, 1450, W, H], fill=hx("#e8f4ff"))
    rnd = random.Random(4)
    for i in range(50):
        x = rnd.uniform(0, W); y = (rnd.uniform(0, 1450) + t * 90) % 1450
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=hx("#ffffff", 200))
    n = a.get("n", 1)
    for i in range(n):
        x = W / 2 if n == 1 else 200 + i * (W - 400) / max(1, n - 1)
        pinguino(d, x, 1460, a.get("s", 1.2 if n == 1 else 0.6) * pop(t, 0.05 + i * 0.1), t + i, inclina=a.get("inclina", 0.0))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1620), a["grande"], 84 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 650), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_contracorriente(d, t, dur, P, a):
    """Arteria caliente baja, vena fría sube: el calor pasa de una a otra."""
    xa, xv, y0, y1 = W / 2 - 70, W / 2 + 70, 700, 1450
    for yy in range(y0, y1, 10):
        f = (yy - y0) / (y1 - y0)
        d.rectangle([xa - 35, yy, xa + 35, yy + 10], fill=hx(lerp_color("#e8322a", "#8a6ad0", f)))
        d.rectangle([xv - 35, yy, xv + 35, yy + 10], fill=hx(lerp_color("#c07ad0", "#3d6bd8", f)))
    d.rectangle([xa - 35, y0, xa + 35, y1], outline=hx("#111111"), width=4)
    d.rectangle([xv - 35, y0, xv + 35, y1], outline=hx("#111111"), width=4)
    d.ellipse([W / 2 - 160, y1 - 20, W / 2 + 160, y1 + 70], fill=hx("#ff8a1a"), outline=hx("#111111"), width=5)
    for i in range(5):  # flechas de calor
        yy = y0 + 80 + i * 140
        k = (t * 1.5 + i * 0.2) % 1
        x = lerp(xa + 35, xv - 35, k)
        d.ellipse([x - 9, yy - 9, x + 9, yy + 9], fill=hx("#ffd23d"))
    for i in range(4):  # flujo
        q = ((t * 0.6 + i / 4) % 1)
        ya = lerp(y0, y1, q); yv = lerp(y1, y0, q)
        d.polygon([(xa - 14, ya), (xa + 14, ya), (xa, ya + 24)], fill=hx("#ffffff"))
        d.polygon([(xv - 14, yv), (xv + 14, yv), (xv, yv - 24)], fill=hx("#ffffff"))
    texto_centrado(d, xa - 210, 820, "CALIENTE", 40, "#ff6a5a", borde=4, color_borde="#111111")
    texto_centrado(d, xv + 200, 820, "SE CALIENTA", 38, "#c9a2ff", borde=4, color_borde="#111111")
    texto_centrado(d, xa - 210, 1360, "SE ENFRÍA", 38, "#c9a2ff", borde=4, color_borde="#111111")
    texto_centrado(d, xv + 200, 1360, "FRÍA", 40, "#7fa8ff", borde=4, color_borde="#111111")
    texto_centrado(d, W / 2, y1 + 140, "PIE", 46, "#ffffff", borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: ballena gris
def esc_ballena_gris(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#0a3050", 120))
    particulas(d, t, 25)
    ballena_azul(d, W / 2 + math.sin(t * 0.6) * 60, a.get("y", 1150), a.get("s", 0.95) * pop(t, 0.05, 0.6), t, color="#7b8794", manchas=True)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1450), a["grande"], 100 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_mapa_ballena(d, t, dur, P, a):
    """Mapa del hemisferio norte: Pacífico a la izquierda, Atlántico a la derecha, Ártico arriba."""
    d.rectangle([0, 0, W, H], fill=hx("#0d3a5c", 150))
    tierra = "#3f7a4a"
    d.polygon([(200, 900), (420, 820), (640, 860), (700, 1000), (620, 1150), (520, 1250), (470, 1450), (380, 1380), (300, 1150), (230, 1020)], fill=hx(tierra), outline=hx("#111111"))  # Norteamérica
    d.polygon([(780, 820), (1000, 800), (1060, 1000), (980, 1250), (860, 1220), (800, 1050)], fill=hx(tierra), outline=hx("#111111"))  # Europa/África
    d.polygon([(330, 780), (460, 720), (560, 760), (480, 810)], fill=hx("#e8f4ff"), outline=hx("#111111"))  # hielo ártico
    texto_centrado(d, 120, 1200, "PACÍFICO", 34, "#bfe6ff", borde=4, color_borde="#111111")
    texto_centrado(d, 740, 1350, "ATLÁNTICO", 34, "#bfe6ff", borde=4, color_borde="#111111")
    texto_centrado(d, 520, 640, "ÁRTICO", 34, "#ffffff", borde=4, color_borde="#111111")
    if a.get("ruta"):
        pts = [(140, 1000), (200, 800), (420, 700), (640, 740), (740, 900), (700, 1150), (660, 1260)]
        k = ease_out(clamp((t - 0.2) / max(1.0, dur * 0.6)))
        n = max(2, int(len(pts) * 8 * k))
        fine = []
        for i in range(len(pts) - 1):
            for j in range(8):
                f = j / 8
                fine.append((lerp(pts[i][0], pts[i + 1][0], f), lerp(pts[i][1], pts[i + 1][1], f)))
        seg = fine[:n]
        for i in range(0, len(seg) - 1, 2):
            d.line([seg[i], seg[i + 1]], fill=hx(P["dato"]), width=10)
    for i, (txt, x, y) in enumerate(a.get("pins", [])):
        s = pop(t, 0.3 + i * 0.35)
        if s <= 0.02:
            continue
        d.ellipse([x - 16 * s, y - 16 * s, x + 16 * s, y + 16 * s], fill=hx(P["dato"]), outline=hx("#111111"), width=3)
        texto_centrado(d, clamp(x, 140, W - 140), y - 44, txt, 32, "#ffffff", borde=4, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1520), a["grande"], 76 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: madera que no se derrite
def tronco(d, cx, cy, s, quemado=0.0, color="#9a6234"):
    if s <= 0.02:
        return
    c = lerp_color(color, "#1e1a18", quemado)
    w, h = 300 * s, 110 * s
    d.rounded_rectangle([cx - w, cy - h, cx + w, cy + h], int(h), fill=hx(c), outline=hx("#111111"), width=max(2, int(5 * s)))
    d.ellipse([cx + w - h * 0.9, cy - h, cx + w + h * 0.9, cy + h], fill=hx(lerp_color("#e0b57a", "#2a2420", quemado)), outline=hx("#111111"), width=max(2, int(5 * s)))
    for r in (0.6, 0.35):
        d.ellipse([cx + w - h * 0.9 * r, cy - h * r, cx + w + h * 0.9 * r, cy + h * r], outline=hx(lerp_color("#8a5a2a", "#111111", quemado)), width=max(2, int(4 * s)))
    if quemado > 0.3:
        rnd = random.Random(5)
        for i in range(int(14 * quemado)):
            x = cx + rnd.uniform(-w * 0.9, w * 0.6); y = cy + rnd.uniform(-h * 0.7, h * 0.7)
            d.line([(x, y), (x + 40 * s, y + rnd.uniform(-10, 10) * s)], fill=hx("#ff6a2a", 200), width=max(2, int(4 * s)))


def llama(d, cx, base, s, t, k=1.0):
    if s * k <= 0.02:
        return
    for i, (c, f) in enumerate((("#ff4d1a", 1.0), ("#ff9a1a", 0.7), ("#ffe14d", 0.4))):
        hh = 260 * s * k * f * (1 + 0.08 * math.sin(t * 9 + i))
        ww = 130 * s * f
        pts = [(cx - ww, base), (cx - ww * 0.6, base - hh * 0.5), (cx + math.sin(t * 6 + i) * 20 * s, base - hh), (cx + ww * 0.6, base - hh * 0.5), (cx + ww, base)]
        d.polygon(pts, fill=hx(c))


def humo(d, cx, cy, t, n=8, color="#b8b8b8"):
    for i in range(n):
        q = (t * 0.5 + i / n) % 1
        x = cx + math.sin(q * 6 + i) * 60
        y = cy - q * 420
        r = 30 + q * 60
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx(color, int(170 * (1 - q))))


def esc_madera_fuego(d, t, dur, P, a):
    """Tronco sobre el fuego: 'etapa' madera / humo / carbon."""
    etapa = a.get("etapa", "madera")
    q = {"madera": 0.0, "humo": 0.4, "carbon": 1.0}[etapa]
    if a.get("quema"):
        q = ease_out(clamp(t / max(1.0, dur * 0.8)))
    cy = a.get("y", 1130)
    if a.get("fuego", True):
        llama(d, W / 2, cy + 230, 1.0, t, pop(t, 0.1))
    if q > 0.15:
        humo(d, W / 2, cy - 120, t, color="#9a9a9a")
    tronco(d, W / 2 - 40, cy, pop(t, 0.05, 0.4), quemado=q)
    if a.get("temp"):
        texto_centrado(d, W / 2, cy - 330, a["temp"], 90 * max(pop(t, 0.3), 0.01), P["rojo"], borde=9, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1560), a["grande"], 84 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_hielo_vs_madera(d, t, dur, P, a):
    """Izquierda: hielo -> agua. Derecha: madera -> humo + carbón."""
    k = ease_out(clamp((t - 0.3) / max(1.0, dur * 0.6)))
    xl, xr, y = W / 4 + 10, 3 * W / 4 - 10, 1080
    # hielo
    lado = 140 * (1 - 0.7 * k)
    d.rounded_rectangle([xl - lado, y + 140 - 2 * lado, xl + lado, y + 140], 20, fill=hx("#bfe6ff"), outline=hx("#111111"), width=5)
    d.ellipse([xl - 60 - 120 * k, y + 120, xl + 60 + 120 * k, y + 170], fill=hx("#3fa9ff", 220))
    # madera
    tronco(d, xr, y + 60, 0.5, quemado=k)
    if k > 0.1:
        humo(d, xr, y - 40, t, n=6)
    d.line([(W / 2, 760), (W / 2, 1420)], fill=hx("#ffffff", 120), width=4)
    texto_centrado(d, xl, 800, "HIELO", 56, "#bfe6ff", borde=6, color_borde="#111111")
    texto_centrado(d, xr, 800, "MADERA", 56, "#e0b57a", borde=6, color_borde="#111111")
    if k > 0.5:
        texto_centrado(d, xl, 1320, "LÍQUIDO", 48, "#3fa9ff", borde=5, color_borde="#111111")
        texto_centrado(d, xr, 1320, "GAS + CARBÓN", 46, P["rojo"], borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_cadenas(d, t, dur, P, a):
    """Cadenas largas de moléculas que el calor rompe en pedacitos que se escapan."""
    rompe = a.get("rompe", False)
    k = ease_out(clamp((t - 0.4) / max(1.0, dur * 0.6))) if rompe else 0.0
    cols = ["#e0b57a", "#c98a4a", "#f2d29a"]
    rnd = random.Random(2)
    for fila in range(5):
        y0 = 820 + fila * 130
        for j in range(9):
            x = 170 + j * 95
            y = y0 + math.sin(j * 0.9 + t * 2) * 14
            dx = dy = 0
            if rompe and (j + fila) % 3 == 0:
                dx = rnd.uniform(-80, 80) * k; dy = -rnd.uniform(200, 500) * k
            if j < 8 and not (rompe and k > 0.3 and (j + fila) % 3 in (0, 2)):
                d.line([(x, y), (x + 95, y0 + math.sin((j + 1) * 0.9 + t * 2) * 14)], fill=hx("#ffffff", 180), width=6)
            d.ellipse([x + dx - 24, y + dy - 24, x + dx + 24, y + dy + 24], fill=hx(cols[(j + fila) % 3]), outline=hx("#111111"), width=3)
    if rompe:
        llama(d, W / 2, 1560, 0.8, t, pop(t, 0.1))
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: camarón pistola
def camaron(d, cx, cy, s, t, abre=0.6, mira=1, color="#e8643a"):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    # cuerpo segmentado
    for i in range(6):
        x = cx - m * (i * 55) * s
        r = (70 - i * 8) * s
        d.ellipse([x - r, cy - r * 0.8 + i * 6 * s, x + r, cy + r * 0.8 + i * 6 * s], fill=hx(lerp_color(color, "#b84a2a", i / 6)), outline=hx("#111111"), width=lw)
    xc = cx - m * 330 * s
    d.polygon([(xc, cy + 30 * s), (xc - m * 70 * s, cy - 20 * s), (xc - m * 70 * s, cy + 90 * s)], fill=hx("#b84a2a"), outline=hx("#111111"))
    # ojo y antenas
    d.ellipse([cx + m * 40 * s - 10 * s, cy - 50 * s, cx + m * 40 * s + 10 * s, cy - 30 * s], fill=hx("#111111"))
    for k in (0, 1):
        d.line([(cx + m * 60 * s, cy - 40 * s), (cx + m * (260 + k * 60) * s, cy - (180 - k * 60) * s + math.sin(t * 3 + k) * 15 * s)], fill=hx(color), width=max(1, int(3 * s)))
    # patitas
    for i in range(5):
        x = cx - m * (i * 50 + 20) * s
        d.line([(x, cy + 45 * s), (x + m * 10 * s, cy + 100 * s + math.sin(t * 8 + i) * 6 * s)], fill=hx("#b84a2a"), width=lw)
    # pinza gigante
    bx, by = cx + m * 120 * s, cy + 30 * s
    d.ellipse([bx - 20 * s, by - 60 * s, bx + m * 210 * s if m > 0 else bx + 20 * s, by + 50 * s] if m > 0 else [bx + m * 210 * s, by - 60 * s, bx + 20 * s, by + 50 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    px = bx + m * 200 * s
    ang = abre * 0.9
    d.polygon([(px, by - 20 * s), (px + m * 120 * s, by - 20 * s - math.sin(ang) * 110 * s), (px + m * 140 * s, by - 40 * s - math.sin(ang) * 90 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(px, by + 10 * s), (px + m * 130 * s, by + 20 * s), (px + m * 110 * s, by + 50 * s)], fill=hx(color), outline=hx("#111111"))


def esc_camaron(d, t, dur, P, a):
    """Camarón pistola. dispara=True: cierra la pinza, chorro, burbuja que crece y revienta."""
    fondo_mar(d, t)
    cx, cy, s = a.get("x", 330), a.get("y", 1150), a.get("s", 0.85)
    tc = a.get("t_disparo", 1.0)
    abre = 0.8
    if a.get("dispara"):
        abre = 0.8 if t < tc else 0.0
    camaron(d, cx, cy, s * pop(t, 0.05, 0.5), t, abre=abre)
    if a.get("dispara") and t >= tc:
        q = t - tc
        px = cx + (120 + 200 + 130) * s
        largo = min(1.0, q / 0.25) * 170
        d.line([(px, cy + 30 * s), (px + largo, cy + 30 * s)], fill=hx("#dff3ff", 200), width=10)
        bx = px + 200
        if q < 0.6:
            r = 90 * math.sin(q / 0.6 * math.pi) + 10
            d.ellipse([bx - r, cy + 30 * s - r, bx + r, cy + 30 * s + r], outline=hx("#ffffff"), width=6, fill=hx("#bfe6ff", 90))
        elif q < 0.9:
            f = (q - 0.6) / 0.3
            d.ellipse([bx - 40, cy + 30 * s - 40, bx + 40, cy + 30 * s + 40], fill=hx("#fff6b0", int(255 * (1 - f))))
            for rr in (80, 160, 240):
                R = rr + f * 200
                d.ellipse([bx - R, cy + 30 * s - R, bx + R, cy + 30 * s + R], outline=hx("#ffffff", int(200 * (1 - f))), width=6)
        else:
            f = ((q - 0.9) % 1.2) / 1.2
            for rr in (60, 160):
                R = rr + f * 300
                d.ellipse([bx - R, cy + 30 * s - R, bx + R, cy + 30 * s + R], outline=hx("#ffffff", int(120 * (1 - f))), width=5)
        if a.get("pez") and q > 0.7:
            fx, fy = bx - 20, cy - 200
            d.ellipse([fx - 60, fy - 30, fx + 60, fy + 30], fill=hx("#8fd16a"), outline=hx("#111111"), width=3)
            d.polygon([(fx + 60, fy), (fx + 110, fy - 35), (fx + 110, fy + 35)], fill=hx("#8fd16a"), outline=hx("#111111"))
            d.line([(fx - 40, fy - 12), (fx - 24, fy + 4)], fill=hx("#111111"), width=4)
            d.line([(fx - 24, fy - 12), (fx - 40, fy + 4)], fill=hx("#111111"), width=4)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1500), a["grande"], 96 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_burbuja(d, t, dur, P, a):
    """Zoom a la burbuja: crece, colapsa en un destello. modo: crece / colapsa."""
    fondo_mar(d, t)
    cx, cy = W / 2, 1120
    ciclo = 2.4
    q = (t % ciclo) / ciclo
    if q < 0.6:
        r = 260 * math.sin(q / 0.6 * math.pi * 0.5) if a.get("modo") == "crece" else 260 * math.cos((q / 0.6) * math.pi * 0.5)
        r = max(r, 12)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx("#bfe6ff", 80), outline=hx("#ffffff"), width=8)
        d.ellipse([cx - r * 0.5, cy - r * 0.6, cx - r * 0.2, cy - r * 0.3], fill=hx("#ffffff", 160))
    else:
        f = (q - 0.6) / 0.4
        g = int(255 * (1 - f))
        d.ellipse([cx - 70, cy - 70, cx + 70, cy + 70], fill=hx("#fff6b0", g))
        for rr in (120, 240, 360):
            R = rr + f * 260
            d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=hx("#ffffff", int(200 * (1 - f))), width=7)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1500), a["valor"], 96 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_submarino(d, t, dur, P, a):
    """Submarino escuchando; si 'ruido', el fondo marino se llena de chasquidos."""
    fondo_mar(d, t)
    d.rectangle([0, 1480, W, H], fill=hx("#2a3a40"))
    sx, sy = W / 2 + 60 + math.sin(t * 0.5) * 30, 980
    d.rounded_rectangle([sx - 300, sy - 70, sx + 300, sy + 70], 70, fill=hx("#4a5560"), outline=hx("#111111"), width=6)
    d.rounded_rectangle([sx - 60, sy - 150, sx + 80, sy - 60], 20, fill=hx("#4a5560"), outline=hx("#111111"), width=6)
    for i in range(4):
        d.ellipse([sx - 200 + i * 110, sy - 20, sx - 170 + i * 110, sy + 10], fill=hx("#ffd36b"))
    if a.get("ruido"):
        rnd = random.Random(int(t * 6))
        for i in range(6):
            x = 120 + i * 168 + rnd.uniform(-30, 30); y = 1440
            r = rnd.uniform(20, 60)
            d.ellipse([x - r, y - r, x + r, y + r], outline=hx("#ffffff", 170), width=4)
            if i % 2 == int(t * 6) % 2:
                texto_centrado(d, x, 1300, "¡CLIC!", 40, "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: todos venimos de África
def esc_salida_africa(d, t, dur, P, a):
    """Mapa del Viejo Mundo con flechas que salen de África."""
    esc_mapa_humanos(d, t, dur, P, {"pins": a.get("pins", [])})
    rutas = a.get("rutas", [])
    k = ease_out(clamp((t - 0.3) / max(1.0, dur * 0.6)))
    destinos = {"europa": [(500, 1000), (600, 880), (460, 720)], "asia": [(500, 1000), (640, 880), (820, 720)], "oceania": [(500, 1000), (660, 920), (900, 1060), (990, 1150)]}
    for nombre in rutas:
        pts = destinos[nombre]
        fine = []
        for i in range(len(pts) - 1):
            for j in range(10):
                f = j / 10
                fine.append((lerp(pts[i][0], pts[i + 1][0], f), lerp(pts[i][1], pts[i + 1][1], f)))
        fine.append(pts[-1])
        n = max(2, int(len(fine) * k))
        seg = fine[:n]
        d.line(seg, fill=hx(P["dato"]), width=12)
        x1, y1 = seg[-1]; x0, y0 = seg[-2]
        ang = math.atan2(y1 - y0, x1 - x0)
        d.polygon([(x1 + 30 * math.cos(ang), y1 + 30 * math.sin(ang)), (x1 + 22 * math.cos(ang + 2.3), y1 + 22 * math.sin(ang + 2.3)), (x1 + 22 * math.cos(ang - 2.3), y1 + 22 * math.sin(ang - 2.3))], fill=hx(P["dato"]))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 640), a["grande"], 96 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 1500), a["etiqueta"], pop(t, 0.4), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_fosil(d, t, dur, P, a):
    """Cráneo genérico (dibujo simple) excavado en la tierra, con año."""
    d.rectangle([0, 0, W, H], fill=hx("#6b4a2a", 120))
    rnd = random.Random(8)
    for i in range(40):
        x, y = rnd.uniform(0, W), rnd.uniform(700, 1500)
        r = rnd.uniform(6, 18)
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#5a3c20"))
    s = pop(t, 0.1, 0.6)
    cx, cy = W / 2, 1100
    if s > 0.02:
        d.ellipse([cx - 220 * s, cy - 230 * s, cx + 220 * s, cy + 140 * s], fill=hx("#eadfc4"), outline=hx("#111111"), width=6)
        d.rounded_rectangle([cx - 120 * s, cy + 60 * s, cx + 120 * s, cy + 210 * s], int(30 * s), fill=hx("#eadfc4"), outline=hx("#111111"), width=6)
        for sg in (-1, 1):
            d.ellipse([cx + sg * 95 * s - 60 * s, cy - 40 * s, cx + sg * 95 * s + 60 * s, cy + 60 * s], fill=hx("#2a1e14"))
        d.polygon([(cx, cy + 50 * s), (cx - 25 * s, cy + 110 * s), (cx + 25 * s, cy + 110 * s)], fill=hx("#2a1e14"))
        for i in range(6):
            x = cx - 90 * s + i * 36 * s
            d.line([(x, cy + 150 * s), (x, cy + 205 * s)], fill=hx("#111111"), width=3)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1450), a["valor"], 100 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: pez de las profundidades
def pez_caracol(d, cx, cy, s, t, mira=1, color="#f2c6c0"):
    """Pez caracol (snailfish): cabeza grande, cuerpo que se adelgaza como renacuajo, translúcido."""
    if s <= 0.02:
        return
    m = mira
    ond = math.sin(t * 3)
    pts = [(cx + m * 120 * s, cy - 70 * s), (cx + m * 170 * s, cy), (cx + m * 120 * s, cy + 70 * s)]
    for i in range(8):
        x = cx - m * (i * 45) * s
        w = (70 - i * 8) * s
        y = cy + math.sin(t * 3 - i * 0.6) * i * 4 * s
        pts.append((x, y + w))
    for i in reversed(range(8)):
        x = cx - m * (i * 45) * s
        w = (70 - i * 8) * s
        y = cy + math.sin(t * 3 - i * 0.6) * i * 4 * s
        pts.append((x, y - w))
    d.polygon(pts, fill=hx(color, 220), outline=hx("#111111"))
    d.ellipse([cx + m * 95 * s - 14 * s, cy - 30 * s, cx + m * 95 * s + 14 * s, cy - 2 * s], fill=hx("#111111"))
    d.polygon([(cx + m * 20 * s, cy + 50 * s), (cx - m * 20 * s, cy + 110 * s + ond * 8 * s), (cx + m * 50 * s, cy + 70 * s)], fill=hx(color, 200), outline=hx("#111111"))


def esc_profundidad(d, t, dur, P, a):
    """Regla de profundidad a la izquierda; el pez baja hasta 'hasta' metros."""
    top, bot, maxm = 600, 1500, 11000
    for i in range(30):
        y = top + i * (bot - top) / 30
        d.rectangle([0, y, W, y + (bot - top) / 30 + 1], fill=hx(lerp_color("#0d3a5c", "#01040a", i / 30)))
    d.line([(150, top), (150, bot)], fill=hx("#ffffff"), width=5)
    for mtr in (0, 2000, 4000, 6000, 8000, 10000):
        y = lerp(top, bot, mtr / maxm)
        d.line([(130, y), (170, y)], fill=hx("#ffffff"), width=4)
        texto_centrado(d, 100, y, f"{mtr // 1000}", 30, "#ffffff", borde=3, color_borde="#111111")
    texto_centrado(d, 110, top - 40, "KM", 30, "#ffffff", borde=3, color_borde="#111111")
    hasta = a.get("hasta", 8336)
    k = ease_out(clamp((t - 0.2) / max(1.0, dur * 0.6))) if a.get("baja", True) else 1.0
    y = lerp(top + 60, lerp(top, bot, hasta / maxm), k)
    if a.get("limite"):
        yl = lerp(top, bot, 8300 / maxm)
        for x in range(180, W - 40, 40):
            d.line([(x, yl), (x + 22, yl)], fill=hx(P["rojo"]), width=6)
        texto_centrado(d, W - 230, yl + 40, "LÍMITE", 40, P["rojo"], borde=5, color_borde="#111111")
    pez_caracol(d, 560, y, a.get("s", 0.8) * pop(t, 0.05), t)
    if a.get("valor"):
        texto_centrado(d, 760, y - 120, a["valor"], 64 * max(pop(t, 0.4), 0.01), P["dato"], borde=7, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 540), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_proteina(d, t, dur, P, a):
    """Proteína como cadena plegada; 'presion' la deforma; 'tmao' añade moléculas que la sostienen."""
    d.rectangle([0, 0, W, H], fill=hx("#020a16", 120))
    presion = a.get("presion", 0.0)
    if a.get("aplasta"):
        presion = ease_out(clamp(t / max(1.0, dur * 0.7)))
    tmao = a.get("tmao", False)
    if tmao:
        presion *= 0.25
    cx, cy = W / 2, 1100
    pts = []
    for i in range(40):
        ang = i * 0.55
        r = 200 * (1 - presion * 0.6) + 40 * math.sin(i * 1.3)
        pts.append((cx + math.cos(ang) * r * (1 + presion * 0.5), cy + math.sin(ang) * r * (1 - presion * 0.6) + (i - 20) * 6 * (1 - presion)))
    d.line(pts, fill=hx("#ffb02e"), width=16, joint="curve")
    for p in pts[::4]:
        d.ellipse([p[0] - 14, p[1] - 14, p[0] + 14, p[1] + 14], fill=hx("#ff7a2e"), outline=hx("#111111"), width=3)
    if presion > 0.05:
        for sg in (-1, 1):
            y = cy + sg * 360
            for x in (W / 2 - 200, W / 2, W / 2 + 200):
                d.line([(x, y), (x, y - sg * 80)], fill=hx("#ffffff"), width=10)
                d.polygon([(x - 24, y - sg * 70), (x + 24, y - sg * 70), (x, y - sg * 110)], fill=hx("#ffffff"))
    if tmao:
        rnd = random.Random(6)
        for i in range(14):
            ang = rnd.uniform(0, 6.28); r = rnd.uniform(240, 330)
            x = cx + math.cos(ang + t * 0.3) * r; y = cy + math.sin(ang + t * 0.3) * r * 0.8
            d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=hx("#7fd3ff"), outline=hx("#111111"), width=3)
        texto_centrado(d, W / 2, cy + 440, "TMAO", 56, "#7fd3ff", borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_osmosis(d, t, dur, P, a):
    """El pez con demasiado TMAO: el agua de afuera entra a su cuerpo."""
    d.rectangle([0, 0, W, H], fill=hx("#01040a", 150))
    hincha = 1.0 + 0.25 * ease_out(clamp(t / max(1.0, dur * 0.8))) if a.get("hincha") else 1.0
    pez_caracol(d, W / 2 + 40, 1100, 1.3 * hincha * pop(t, 0.05), t)
    for i in range(8):
        ang = i / 8 * 6.28
        q = (t * 0.8 + i / 8) % 1
        r = lerp(460, 260, q)
        x = W / 2 + math.cos(ang) * r; y = 1100 + math.sin(ang) * r * 0.7
        d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=hx("#3fa9ff"))
    texto_centrado(d, W / 2, 1450, "EL AGUA ENTRA", 52, "#7fd3ff", borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: tiburón de Groenlandia
def esc_tiburon_hielo(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#06121e", 150))
    d.rectangle([0, 0, W, 560], fill=hx("#dfeef8", 60))
    for x in range(0, W, 180):
        d.polygon([(x, 560), (x + 90, 640 + (x % 360) / 6), (x + 180, 560)], fill=hx("#e8f4ff", 180))
    particulas(d, t, 30, color="#cfe6ff")
    x = W / 2 + math.sin(t * 0.25) * 80 + (t * 12 if a.get("avanza") else 0)
    tiburon(d, x, a.get("y", 1150), a.get("s", 1.3) * pop(t, 0.05, 0.8), t * 0.3)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1450), a["grande"], 110 * max(pop(t, 0.4), 0.01), P["dato"], borde=10, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 760), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ojo_lente(d, t, dur, P, a):
    """Ojo con el cristalino; el centro brilla: se formó antes de nacer."""
    cx, cy = W / 2, 1100
    d.ellipse([cx - 360, cy - 230, cx + 360, cy + 230], fill=hx("#e8eef2"), outline=hx("#111111"), width=8)
    d.ellipse([cx - 200, cy - 200, cx + 200, cy + 200], fill=hx("#2a5a6a"), outline=hx("#111111"), width=6)
    d.ellipse([cx - 120, cy - 120, cx + 120, cy + 120], fill=hx("#8fc8d8", 200), outline=hx("#111111"), width=5)
    s = pop(t, 0.5)
    pulso = 1 + 0.1 * math.sin(t * 4)
    r = 45 * s * pulso
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hx(P["dato"]))
    if a.get("c14"):
        texto_centrado(d, cx + 280, cy - 300, "CARBONO 14", 50, P["dato"], borde=6, color_borde="#111111")
    if s > 0.5:
        d.line([(cx + 40, cy - 30), (cx + 220, cy - 260)], fill=hx(P["dato"]), width=5)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_linea_tiempo(d, t, dur, P, a):
    """Línea de tiempo con una barra de rango (de..a) y marcas."""
    x0, x1, y = 120, W - 120, 1150
    desde, hasta = a.get("desde", 1500), a.get("hasta", 2025)
    def X(an):
        return lerp(x0, x1, (an - desde) / (hasta - desde))
    d.line([(x0, y), (x1, y)], fill=hx("#ffffff"), width=8)
    for an in a.get("marcas", [1500, 1600, 1700, 1800, 1900, 2000]):
        d.line([(X(an), y - 20), (X(an), y + 20)], fill=hx("#ffffff"), width=5)
        texto_centrado(d, X(an), y + 60, str(an), 34, "#ffffff", borde=4, color_borde="#111111")
    k = ease_out(clamp((t - 0.2) / 1.2))
    for i, (txt, an) in enumerate(a.get("eventos", [])):
        s = pop(t, 0.4 + i * 0.4)
        if s <= 0.02:
            continue
        yy = y - 120 - (i % 2) * 110
        d.line([(X(an), y), (X(an), yy + 30)], fill=hx(P["dato"]), width=4)
        texto_centrado(d, clamp(X(an), 170, W - 170), yy, txt, 36 * s, P["dato"], borde=4, color_borde="#111111", ancho_max=320)
    if a.get("rango"):
        r0, r1 = a["rango"]
        d.rounded_rectangle([X(r0), y + 120, lerp(X(r0), X(r1), k), y + 170], 20, fill=hx(P["rojo"], 200))
        texto_centrado(d, (X(r0) + X(r1)) / 2, y + 220, a.get("rango_txt", ""), 40, P["rojo"], borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: la cola perdida
def mono(d, cx, base, s, t, cola=True, color="#8a5a34"):
    """Primate genérico dibujado; con o sin cola."""
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    if cola:
        pts = [(cx - 60 * s + math.sin(k / 6 + t * 2) * 10 * s - k * 12 * s, base - 120 * s - math.sin(k / 3) * 80 * s - k * 6 * s) for k in range(16)]
        d.line(pts, fill=hx(color), width=int(18 * s), joint="curve")
    d.ellipse([cx - 90 * s, base - 260 * s, cx + 90 * s, base - 60 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    for sg in (-1, 1):
        d.line([(cx + sg * 50 * s, base - 80 * s), (cx + sg * 60 * s, base)], fill=hx(color), width=int(26 * s))
        d.line([(cx + sg * 80 * s, base - 210 * s), (cx + sg * 120 * s, base - 110 * s)], fill=hx(color), width=int(22 * s))
    d.ellipse([cx - 75 * s, base - 390 * s, cx + 75 * s, base - 240 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    d.ellipse([cx - 50 * s, base - 350 * s, cx + 50 * s, base - 265 * s], fill=hx("#e0b58a"))
    for ex in (-20, 20):
        d.ellipse([cx + (ex - 7) * s, base - 335 * s, cx + (ex + 7) * s, base - 321 * s], fill=hx("#111111"))
    for sg in (-1, 1):
        d.ellipse([cx + sg * 80 * s - 22 * s, base - 345 * s, cx + sg * 80 * s + 22 * s, base - 300 * s], fill=hx("#e0b58a"), outline=hx("#111111"), width=lw)


def esc_monos(d, t, dur, P, a):
    """Mono con cola (izq) y simio sin cola (der)."""
    mono(d, W / 4 + 20, 1400, 1.1 * pop(t, 0.1), t, cola=True)
    mono(d, 3 * W / 4 - 20, 1400, 1.3 * pop(t, 0.4), t, cola=False, color="#4a3a30")
    texto_centrado(d, W / 4 + 20, 900, a.get("izq", "MONO"), 50, "#ffffff", borde=6, color_borde="#111111")
    texto_centrado(d, 3 * W / 4 - 20, 900, a.get("der", "SIMIO"), 50, "#ffffff", borde=6, color_borde="#111111")
    texto_centrado(d, W / 4 + 20, 1470, "CON COLA", 40, P["dato"], borde=5, color_borde="#111111")
    texto_centrado(d, 3 * W / 4 - 20, 1470, "SIN COLA", 40, P["rojo"], borde=5, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 780), a["grande"], 80 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_embrion(d, t, dur, P, a):
    """Embrión simplificado en forma de C con colita que se encoge ('encoge')."""
    cx, cy = W / 2, 1100
    d.ellipse([cx - 380, cy - 380, cx + 380, cy + 380], fill=hx("#3a1a2a", 160), outline=hx("#ffb0c8", 120), width=6)
    k = ease_out(clamp((t - 0.4) / max(1.0, dur * 0.6))) if a.get("encoge") else 0.0
    col = "#f5c0b0"
    d.ellipse([cx - 60, cy - 260, cx + 180, cy - 30], fill=hx(col), outline=hx("#111111"), width=5)  # cabeza
    pts = [(cx + 60 + math.cos(ang) * 150, cy + 20 + math.sin(ang) * 170) for ang in [i * 0.15 - 1.4 for i in range(26)]]
    d.line(pts, fill=hx(col), width=120, joint="curve")
    largo = 1 - k * 0.9
    tail = [(pts[-1][0] - i * 12 * largo, pts[-1][1] - i * 9 * largo) for i in range(12)]
    d.line(tail, fill=hx(col), width=int(48 * (1 - k * 0.4)), joint="curve")
    d.ellipse([cx + 90, cy - 170, cx + 120, cy - 140], fill=hx("#3a1a1a"))
    if k < 0.5:
        x, y = tail[-1]
        d.line([(x - 10, y), (x - 150, y - 100)], fill=hx(P["dato"]), width=5)
        texto_centrado(d, x - 220, y - 140, "COLITA", 44, P["dato"], borde=5, color_borde="#111111")
    if a.get("semanas"):
        texto_centrado(d, W / 2, 1560 if a.get("abajo", True) else 700, a["semanas"], 70 * max(pop(t, 0.4), 0.01), P["dato"], borde=7, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_coxis(d, t, dur, P, a):
    """Columna vertebral; la última parte (coxis) se ilumina."""
    cx = W / 2
    n = 20
    for i in range(n):
        y = 640 + i * 42
        w = 90 - abs(i - 8) * 2 if i < 16 else 60 - (i - 16) * 12
        es_cox = i >= 16
        c = P["dato"] if es_cox and pop(t, 0.6) > 0.5 else "#eadfc4"
        d.rounded_rectangle([cx - w / 2 + math.sin(i / 3) * 20, y, cx + w / 2 + math.sin(i / 3) * 20, y + 32], 10, fill=hx(c), outline=hx("#111111"), width=4)
    d.ellipse([cx - 250, 1240, cx + 250, 1420], outline=hx("#eadfc4"), width=18)
    if pop(t, 0.6) > 0.5:
        d.line([(cx + 80, 1370), (cx + 260, 1480)], fill=hx(P["dato"]), width=5)
        texto_centrado(d, cx + 300, 1520, "CÓCCIX", 52, P["dato"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: ballena azul, la más grande
def dino_cuello(d, cx, base, s, color="#7a8a5a"):
    """Dinosaurio genérico de cuello largo (silueta simple)."""
    if s <= 0.02:
        return
    d.ellipse([cx - 160 * s, base - 200 * s, cx + 160 * s, base - 60 * s], fill=hx(color), outline=hx("#111111"), width=4)
    d.line([(cx + 120 * s, base - 150 * s), (cx + 220 * s, base - 380 * s)], fill=hx(color), width=int(40 * s))
    d.ellipse([cx + 195 * s, base - 410 * s, cx + 265 * s, base - 365 * s], fill=hx(color), outline=hx("#111111"), width=3)
    d.line([(cx - 140 * s, base - 130 * s), (cx - 330 * s, base - 90 * s)], fill=hx(color), width=int(30 * s))
    for x in (-100, -40, 60, 120):
        d.rectangle([cx + (x - 18) * s, base - 90 * s, cx + (x + 18) * s, base], fill=hx(color), outline=hx("#111111"), width=3)


def esc_comparar_tamano(d, t, dur, P, a):
    """Filas: animal + barra de largo."""
    filas = a.get("filas", [["BALLENA AZUL", 30, "ballena"], ["DINOSAURIO GRANDE", 25, "dino"], ["BUS", 12, "bus"], ["PERSONA", 1.7, "persona"]])
    maxv = max(f[1] for f in filas)
    for i, fila in enumerate(filas):
        txt, val = fila[0], fila[1]
        lbl = fila[3] if len(fila) > 3 else f"{val:g} m".replace(".", ",")
        s = pop(t, 0.2 + i * 0.35)
        if s <= 0.02:
            continue
        y = 760 + i * 190
        largo = (W - 260) * val / maxv * ease_out(clamp((t - 0.2 - i * 0.35) / 0.8))
        d.rounded_rectangle([130, y, 130 + max(largo, 20), y + 50], 18, fill=hx(P["dato"] if i == 0 else "#7fd3ff"), outline=hx("#111111"), width=4)
        texto_centrado(d, 130 + 200, y - 40, txt, 40 * s, "#ffffff", borde=5, color_borde="#111111", ancho_max=500)
        if a.get("valores", True):
            texto_centrado(d, W - 170, y - 40, lbl, 42 * s, P["dato"] if i == 0 else "#ffffff", borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.2), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_bocado(d, t, dur, P, a):
    """La ballena abre la boca y traga una nube de krill."""
    d.rectangle([0, 0, W, H], fill=hx("#0a3a5a", 120))
    particulas(d, t, 20)
    k = ease_out(clamp((t - 0.3) / max(1.0, dur * 0.7)))
    rnd = random.Random(3)
    nube_x = lerp(W - 200, W / 2 + 150, k)
    ballena_azul(d, W / 2 - 200, 1150, 0.75 * pop(t, 0.05, 0.5), t)
    for i in range(80):
        x = nube_x + rnd.uniform(-170, 170) * (1 - 0.6 * k)
        y = 1120 + rnd.uniform(-200, 200) * (1 - 0.6 * k)
        d.ellipse([x - 13, y - 8, x + 13, y + 8], fill=hx("#ff7a5a"), outline=hx("#111111"), width=2)
    boca = 0.5 * math.sin(clamp(k * 1.2) * math.pi)
    if boca > 0.05:
        x0 = W / 2 - 160 + 0.75 * 300
        d.polygon([(x0, 1140), (x0 + 200, 1140 - 140 * boca), (x0 + 200, 1140 + 160 * boca)], fill=hx("#2a1a24"), outline=hx("#111111"))
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1480), a["valor"], 80 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_energia(d, t, dur, P, a):
    """Dos barras: energía que gana comiendo vs. la que gasta. 'gana' y 'gasta' de 0 a 1."""
    gana, gasta = a.get("gana", 0.9), a.get("gasta", 0.4)
    base, alto = 1450, 650
    for i, (txt, v, c) in enumerate((("COME", gana, "#7be07b"), ("GASTA", gasta, P["rojo"]))):
        x = W / 2 - 220 + i * 440
        k = ease_out(clamp((t - 0.2 - i * 0.3) / 1.0))
        h = alto * v * k
        d.rounded_rectangle([x - 110, base - max(h, 10), x + 110, base], 20, fill=hx(c), outline=hx("#111111"), width=5)
        texto_centrado(d, x, base + 60, txt, 50, c, borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: pájaros en los cables
def poste(d, x, y_top, y_bot):
    d.rectangle([x - 22, y_top, x + 22, y_bot], fill=hx("#7a5a3a"), outline=hx("#111111"), width=4)
    d.rectangle([x - 260, y_top + 40, x + 260, y_top + 70], fill=hx("#7a5a3a"), outline=hx("#111111"), width=4)


def esc_cable(d, t, dur, P, a):
    """Un cable (o dos) con pájaros; electrones que corren por el cable. 'chispa': ave grande toca dos cables."""
    d.rectangle([0, 0, W, H], fill=hx("#8fc4ea", 90))
    dos = a.get("dos", False)
    ys = [1000, 1180] if dos else [1050]
    for y in ys:
        pts = [(x, y + 40 * math.sin(x / W * math.pi)) for x in range(-20, W + 40, 40)]
        d.line(pts, fill=hx("#222222"), width=10)
        if a.get("flujo", True):
            for i in range(12):
                x = ((t * 260 + i * W / 12) % (W + 40)) - 20
                yy = y + 40 * math.sin(x / W * math.pi)
                d.ellipse([x - 9, yy - 9, x + 9, yy + 9], fill=hx("#ffe14d"))
    n = a.get("n", 3)
    for i in range(n):
        x = 240 + i * 300
        y = ys[0] + 40 * math.sin(x / W * math.pi)
        pajaro(d, x, y - 75, 0.55 * pop(t, 0.1 + i * 0.2), t, aleteo=False)
    if a.get("chispa"):
        cx = W / 2
        y0 = ys[0] + 40 * math.sin(cx / W * math.pi); y1 = ys[1] + 40 * math.sin(cx / W * math.pi)
        d.ellipse([cx - 90, (y0 + y1) / 2 - 70, cx + 90, (y0 + y1) / 2 + 70], fill=hx("#6a4a2a"), outline=hx("#111111"), width=4)
        d.polygon([(cx - 80, (y0 + y1) / 2 - 20), (cx - 330, y0 - 30), (cx - 300, y0 + 10)], fill=hx("#5a3a20"), outline=hx("#111111"))
        d.polygon([(cx + 80, (y0 + y1) / 2 + 20), (cx + 330, y1 + 10), (cx + 300, y1 - 30)], fill=hx("#5a3a20"), outline=hx("#111111"))
        if int(t * 8) % 2 == 0 and t > 0.6:
            for (sx, sy) in ((cx - 315, y0), (cx + 315, y1)):
                for k in range(6):
                    ang = k * 1.05
                    d.line([(sx, sy), (sx + math.cos(ang) * 50, sy + math.sin(ang) * 50)], fill=hx("#fff27a"), width=6)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1450), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_tobogan(d, t, dur, P, a):
    """Analogía: el agua (corriente) solo baja si hay desnivel. Igual altura = no fluye."""
    desnivel = a.get("desnivel", False)
    y0, y1 = 1000, (1300 if desnivel else 1000)
    d.rectangle([140, y0 - 120, 360, y0 + 60], fill=hx("#5a6a7a"), outline=hx("#111111"), width=5)
    d.rectangle([W - 360, y1 - 120, W - 140, y1 + 60], fill=hx("#5a6a7a"), outline=hx("#111111"), width=5)
    d.line([(360, y0), (W - 360, y1)], fill=hx("#8a8a8a"), width=30)
    if desnivel:
        for i in range(8):
            q = (t * 0.8 + i / 8) % 1
            x = lerp(360, W - 360, q); y = lerp(y0, y1, q)
            d.ellipse([x - 14, y - 30, x + 14, y - 2], fill=hx("#ffe14d"))
        texto_centrado(d, W / 2, 1450, "HAY DESNIVEL: FLUYE", 50, P["dato"], borde=6, color_borde="#111111")
    else:
        for i in range(5):
            x = lerp(400, W - 400, i / 4)
            d.ellipse([x - 14, y0 - 30, x + 14, y0 - 2], fill=hx("#ffe14d"))
        texto_centrado(d, W / 2, 1300, "MISMO NIVEL: NO FLUYE", 50, P["rojo"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: el nacimiento del tiburón blanco
def tiburon_blanco(d, cx, cy, s, t, mira=1, color="#6f7f8f", panza="#f2f2f2"):
    if s <= 0.02:
        return
    m = mira
    def R(x, y):
        return (cx + m * x * s, cy + y * s + math.sin(t * 2 + x / 200) * 6 * s)
    d.polygon([R(-300, 0), R(-150, -80), R(140, -90), R(300, -20), R(320, 20), R(140, 80), R(-150, 50)], fill=hx(color), outline=hx("#111111"))
    d.polygon([R(-300, 0), R(-150, 50), R(140, 80), R(320, 20), R(260, 30), R(0, 30)], fill=hx(panza), outline=hx("#111111"))
    d.polygon([R(-40, -85), R(30, -210), R(80, -88)], fill=hx(color), outline=hx("#111111"))
    d.polygon([R(-290, 0), R(-400, -130), R(-360, 0), R(-400, 110)], fill=hx(color), outline=hx("#111111"))
    d.polygon([R(60, 60), R(-10, 170), R(140, 70)], fill=hx(color), outline=hx("#111111"))
    e = R(230, -25)
    d.ellipse([e[0] - 11 * s, e[1] - 11 * s, e[0] + 11 * s, e[1] + 11 * s], fill=hx("#111111"))
    for i in range(4):
        g = R(150 - i * 22, -10)
        d.line([g, (g[0], g[1] + 45 * s)], fill=hx("#3a4a5a"), width=max(1, int(3 * s)))


def esc_tiburon_blanco(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#0a3a5a", 120))
    particulas(d, t, 25)
    if a.get("cria"):
        tiburon_blanco(d, W / 2 - 120, 980, 0.9 * pop(t, 0.05, 0.6), t)
        tiburon_blanco(d, W / 2 + 200, 1330, 0.32 * pop(t, 0.5), t * 1.4, color="#c9d3dc", panza="#ffffff")
    else:
        tiburon_blanco(d, W / 2 + math.sin(t * 0.4) * 60, a.get("y", 1150), a.get("s", 1.1) * pop(t, 0.05, 0.6), t)
    if a.get("pregunta"):
        texto_centrado(d, W / 2 + 230, 1180, "?", 220 * max(pop(t, 0.6), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1480), a["grande"], 90 * max(pop(t, 0.4), 0.01), P["dato"], borde=9, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_vista_dron(d, t, dur, P, a):
    """Vista desde arriba: mar azul, orilla con arena, una pequeña silueta blanca."""
    d.rectangle([0, 0, W, H], fill=hx("#1f6f9a"))
    for i in range(10):
        y = 560 + i * 120 + (t * 30) % 120
        d.line([(0, y), (W, y + 30)], fill=hx("#3a8ab2", 140), width=6)
    d.polygon([(0, 560), (W, 560), (W, 700), (0, 820)], fill=hx("#e8d49a"))
    x = W / 2 + math.sin(t * 0.8) * 120; y = 1150 + math.cos(t * 0.6) * 60
    ang = math.cos(t * 0.8) * 0.6
    pts = []
    for k in range(9):
        f = k / 8
        px = x + math.cos(ang) * lerp(-110, 110, f) + math.sin(t * 5 + f * 4) * 8
        py = y + math.sin(ang) * lerp(-110, 110, f)
        pts.append((px, py))
    d.line(pts, fill=hx("#f2f6f8"), width=34, joint="curve")
    k = pop(t, 0.6)
    if k > 0.02:
        d.rectangle([x - 190, y - 140, x + 190, y + 140], outline=hx(P["dato"]), width=6)
    texto_centrado(d, W - 220, 640, "VISTA DE DRON", 34, "#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1450), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 900), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_dentro_madre(d, t, dur, P, a):
    """Esquema: dentro de la madre las crías crecen y comen huevitos."""
    cx, cy = W / 2, 1100
    d.ellipse([cx - 400, cy - 260, cx + 400, cy + 260], fill=hx("#5a3a4a", 160), outline=hx("#ffb0c8"), width=8)
    for i, (dx, dy) in enumerate(((-150, -70), (150, 80))):
        tiburon_blanco(d, cx + dx, cy + dy, 0.3 * pop(t, 0.2 + i * 0.2), t, mira=1 if i == 0 else -1, color="#c9d3dc", panza="#ffffff")
    if a.get("huevos"):
        huevos(d, cx + 40, cy - 10, 1.6 * pop(t, 0.5), t, n=12)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1480), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 700), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: osos polares y pingüinos
def oso_polar(d, cx, base, s, t, mira=1):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(5 * s))
    c = "#f4f1ea"
    paso = math.sin(t * 3) * 12 * s
    for i, dx in enumerate((-150, -80, 90, 160)):
        d.rounded_rectangle([cx + m * dx * s - 28 * s, base - 120 * s + (paso if i % 2 else -paso) * 0.3, cx + m * dx * s + 28 * s, base], int(14 * s), fill=hx(c), outline=hx("#111111"), width=lw)
    d.ellipse([cx - 230 * s, base - 300 * s, cx + 200 * s, base - 90 * s], fill=hx(c), outline=hx("#111111"), width=lw)
    hx1 = cx + m * 230 * s
    d.ellipse([hx1 - 90 * s, base - 300 * s, hx1 + 90 * s, base - 160 * s], fill=hx(c), outline=hx("#111111"), width=lw)
    d.ellipse([hx1 + m * 60 * s - 35 * s, base - 255 * s, hx1 + m * 60 * s + 35 * s, base - 195 * s], fill=hx("#ebe6da"), outline=hx("#111111"), width=lw)
    d.ellipse([hx1 + m * 85 * s - 12 * s, base - 240 * s, hx1 + m * 85 * s + 12 * s, base - 220 * s], fill=hx("#111111"))
    d.ellipse([hx1 + m * 20 * s - 9 * s, base - 270 * s, hx1 + m * 20 * s + 9 * s, base - 252 * s], fill=hx("#111111"))
    for sg in (-30, 20):
        x = hx1 + m * sg * s
        d.ellipse([x - 25 * s, base - 320 * s, x + 25 * s, base - 275 * s], fill=hx(c), outline=hx("#111111"), width=lw)


def esc_oso_hielo(d, t, dur, P, a):
    d.rectangle([0, 0, W, H], fill=hx("#1a2a4a", 130))
    d.rectangle([0, 1450, W, H], fill=hx("#e8f4ff"))
    rnd = random.Random(7)
    for i in range(40):
        x = rnd.uniform(0, W); y = (rnd.uniform(0, 1450) + t * 80) % 1450
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=hx("#ffffff", 200))
    oso_polar(d, W / 2 - 30, 1460, a.get("s", 1.15) * pop(t, 0.05, 0.6), t)
    if a.get("pregunta"):
        texto_centrado(d, W / 2 + 300, 960, "?", 200 * max(pop(t, 0.6), 0.01), P["dato"], borde=12, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1600), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 680), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_globo_polos(d, t, dur, P, a):
    """Planeta con el Ártico arriba (oso) y la Antártida abajo (pingüino). 'ecuador': línea y Galápagos."""
    cx, cy, R = W / 2, 1120, 400
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=hx("#1f5f8a"), outline=hx("#111111"), width=6)
    d.polygon([(cx - 260, cy - 120), (cx - 120, cy - 260), (cx + 20, cy - 200), (cx - 40, cy - 40), (cx - 200, cy + 40)], fill=hx("#3f7a4a"), outline=hx("#111111"))
    d.polygon([(cx - 60, cy + 40), (cx + 60, cy + 20), (cx + 40, cy + 200), (cx - 20, cy + 300), (cx - 60, cy + 180)], fill=hx("#3f7a4a"), outline=hx("#111111"))
    d.polygon([(cx + 120, cy - 260), (cx + 330, cy - 200), (cx + 300, cy + 60), (cx + 160, cy + 120), (cx + 120, cy - 60)], fill=hx("#3f7a4a"), outline=hx("#111111"))
    d.chord([cx - R, cy - R, cx + R, cy + R], 235, 305, fill=hx("#eef6ff"), outline=hx("#111111"))
    d.chord([cx - R, cy - R, cx + R, cy + R], 55, 125, fill=hx("#eef6ff"), outline=hx("#111111"))
    oso_polar(d, cx - 30, cy - R + 70, 0.32 * pop(t, 0.3), t)
    pinguino(d, cx, cy + R - 25, 0.3 * pop(t, 0.6), t)
    texto_centrado(d, cx + R - 40, cy - R + 20, "ÁRTICO", 40, "#ffffff", borde=5, color_borde="#111111")
    texto_centrado(d, cx + R - 60, cy + R - 20, "ANTÁRTIDA", 40, "#ffffff", borde=5, color_borde="#111111")
    if a.get("distancia"):
        k = ease_out(clamp((t - 0.5) / 1.0))
        d.line([(cx + R + 30, cy - R + 60), (cx + R + 30, lerp(cy - R + 60, cy + R - 60, k))], fill=hx(P["dato"]), width=8)
        texto_centrado(d, W / 2, cy + R + 90, a["distancia"], 56 * max(pop(t, 0.6), 0.01), P["dato"], borde=6, color_borde="#111111")
    if a.get("ecuador"):
        d.line([(cx - R, cy), (cx + R, cy)], fill=hx("#ffd23d"), width=5)
        texto_centrado(d, cx - R + 130, cy - 30, "LÍNEA EQUINOCCIAL", 30, "#ffd23d", borde=4, color_borde="#111111")
        gx, gy = cx - 250, cy + 5
        s = pop(t, 0.5)
        d.ellipse([gx - 14 * s, gy - 14 * s, gx + 14 * s, gy + 14 * s], fill=hx(P["dato"]), outline=hx("#111111"), width=3)
        texto_centrado(d, gx, gy + 50, "GALÁPAGOS", 36 * s + 1, P["dato"], borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_pinguinos_lugares(d, t, dur, P, a):
    """Lista de lugares con pingüinos (todos al sur)."""
    filas = a.get("filas", ["ANTÁRTIDA", "SUDAMÉRICA", "SUDÁFRICA", "AUSTRALIA Y N. ZELANDA", "GALÁPAGOS (ECUADOR)"])
    for i, txt in enumerate(filas):
        s = pop(t, 0.2 + i * 0.3)
        if s <= 0.02:
            continue
        y = 760 + i * 150
        d.rounded_rectangle([140, y - 55, W - 140, y + 55], 20, fill=hx("#f2efe6"), outline=hx("#111111"), width=5)
        pinguino(d, 220, y + 45, 0.2 * s, t + i)
        texto_centrado(d, W / 2 + 60, y, txt, 46 * s, "#111111", ancho_max=700)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.2), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: el agua y el fuego
def esc_triangulo_fuego(d, t, dur, P, a):
    """Triángulo: CALOR, COMBUSTIBLE, OXÍGENO; 'quita' tacha uno."""
    cx, cy = W / 2, 1120
    pts = [(cx, cy - 330), (cx - 360, cy + 260), (cx + 360, cy + 260)]
    d.polygon(pts, outline=hx("#ffffff"), width=10)
    llama(d, cx, cy + 140, 0.9, t, 0.0 if a.get("quita") and pop(t, 0.8) > 0.5 else 1.0)
    nombres = [("CALOR", pts[0], (0, -60)), ("COMBUSTIBLE", pts[1], (40, 80)), ("OXÍGENO", pts[2], (-40, 80))]
    for nom, p, (dx, dy) in nombres:
        tachado = a.get("quita") == nom and pop(t, 0.8) > 0.5
        c = "#777777" if tachado else P["dato"]
        texto_centrado(d, p[0] + dx, p[1] + dy, nom, 50, c, borde=6, color_borde="#111111")
        if tachado:
            d.line([(p[0] + dx - 170, p[1] + dy), (p[0] + dx + 170, p[1] + dy)], fill=hx(P["rojo"]), width=10)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_molecula_agua(d, t, dur, P, a):
    """H2 + O2 -> H2O (ya 'quemado'). 'paso' 0: separados, 1: unidos."""
    une = a.get("une", True)
    k = ease_out(clamp((t - 0.4) / 1.0)) if une else 0.0
    if a.get("unido"):
        k = 1.0
    cx, cy = W / 2, 1100
    def atomo(x, y, r, c, txt):
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx(c), outline=hx("#111111"), width=5)
        texto_centrado(d, x, y, txt, int(r * 0.9), "#111111")
    ox, oy = cx, cy
    h1 = (lerp(cx - 360, cx - 120, k), lerp(cy - 200, cy + 90, k))
    h2 = (lerp(cx + 360, cx + 120, k), lerp(cy - 200, cy + 90, k))
    if k > 0.6:
        d.line([(ox, oy), h1], fill=hx("#ffffff"), width=14)
        d.line([(ox, oy), h2], fill=hx("#ffffff"), width=14)
    atomo(ox, oy, 120, "#ff5a4a", "O")
    atomo(h1[0], h1[1], 75, "#f2f2f2", "H")
    atomo(h2[0], h2[1], 75, "#f2f2f2", "H")
    if k > 0.6 and a.get("chispa", True):
        for i in range(10):
            ang = i * 0.63 + t
            r = 200 + 40 * math.sin(t * 8 + i)
            d.line([(cx + math.cos(ang) * r, cy + math.sin(ang) * r), (cx + math.cos(ang) * (r + 50), cy + math.sin(ang) * (r + 50))], fill=hx("#ffd23d", int(200 * (1 - k * 0.5))), width=6)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1460), a["valor"], 80 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_agua_fuego(d, t, dur, P, a):
    """Chorro de agua sobre una fogata; vapor; el fuego se achica."""
    k = ease_out(clamp((t - 0.3) / max(1.0, dur * 0.8))) if a.get("apaga", True) else 0.0
    tronco(d, W / 2, 1360, 0.6, quemado=0.4)
    llama(d, W / 2, 1300, 1.3, t, 1 - 0.85 * k)
    if a.get("apaga", True):
        for i in range(30):
            q = (t * 1.5 + i / 30) % 1
            x = lerp(80, W / 2 + rnd_offset(i) * 80, q)
            y = lerp(650, 1180, q) - math.sin(q * math.pi) * 120
            d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=hx("#3fa9ff"))
        humo(d, W / 2, 1100, t, n=8, color="#e0e8ee")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1560), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def rnd_offset(i):
    return ((i * 37) % 11 - 5) / 5


def esc_sarten(d, t, dur, P, a):
    """Sartén con aceite en llamas y una señal de NO al agua."""
    cx, cy = W / 2, 1200
    d.ellipse([cx - 300, cy - 60, cx + 300, cy + 80], fill=hx("#333333"), outline=hx("#111111"), width=6)
    d.rectangle([cx + 280, cy - 10, cx + 520, cy + 30], fill=hx("#333333"), outline=hx("#111111"), width=5)
    if a.get("tapa"):
        k = ease_out(clamp((t - 0.3) / 0.8))
        y = lerp(cy - 400, cy - 70, k)
        llama(d, cx, cy - 20, 1.1, t, 1.0 - k)
        d.chord([cx - 310, y - 90, cx + 310, y + 60], 180, 360, fill=hx("#9aa4ae"), outline=hx("#111111"), width=6)
        d.ellipse([cx - 40, y - 120, cx + 40, y - 70], fill=hx("#555555"), outline=hx("#111111"), width=4)
        texto_centrado(d, W / 2, cy - 520, a.get("txt", "TAPA LA SARTÉN"), 54, P["dato"], borde=6, color_borde="#111111")
        if a.get("etiqueta"):
            etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))
        return
    llama(d, cx, cy - 20, 1.1, t, 1.0)
    s = pop(t, 0.5)
    if s > 0.02:
        r = 120 * s
        x, y = cx - 300, cy - 420
        d.ellipse([x - r, y - r, x + r, y + r], fill=hx("#3fa9ff"), outline=hx(P["rojo"]), width=16)
        d.line([(x - r * 0.7, y - r * 0.7), (x + r * 0.7, y + r * 0.7)], fill=hx(P["rojo"]), width=16)
    texto_centrado(d, W / 2 + 140, cy - 420, a.get("txt", "NUNCA AGUA"), 54, P["rojo"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: el maíz y el teocintle
def mazorca(d, cx, cy, s, granos=True):
    if s <= 0.02:
        return
    d.ellipse([cx - 70 * s, cy - 230 * s, cx + 70 * s, cy + 230 * s], fill=hx("#f5c542"), outline=hx("#111111"), width=max(2, int(5 * s)))
    if granos:
        for row in range(14):
            for col in range(-2, 3):
                y = cy - 200 * s + row * 30 * s
                w = 70 * s * math.sqrt(max(0, 1 - ((y - cy) / (230 * s)) ** 2))
                x = cx + col * w * 0.38
                d.ellipse([x - 11 * s, y - 11 * s, x + 11 * s, y + 11 * s], fill=hx("#ffd84a"), outline=hx("#b88a1a"), width=max(1, int(2 * s)))
    for sg in (-1, 1):
        d.polygon([(cx, cy + 230 * s), (cx + sg * 120 * s, cy - 60 * s), (cx + sg * 40 * s, cy + 120 * s)], fill=hx("#7bbf4a"), outline=hx("#111111"))


def teocintle(d, cx, cy, s):
    """Espiga de teocintle: una fila de pocos granos duros, en zigzag."""
    if s <= 0.02:
        return
    for i in range(8):
        x = cx + (12 if i % 2 else -12) * s
        y = cy - 140 * s + i * 38 * s
        d.polygon([(x, y - 22 * s), (x + 18 * s, y), (x, y + 22 * s), (x - 18 * s, y)], fill=hx("#8a6a3a"), outline=hx("#111111"))
    d.line([(cx, cy + 170 * s), (cx, cy + 300 * s)], fill=hx("#7bbf4a"), width=max(2, int(8 * s)))


def esc_maiz_vs_teocintle(d, t, dur, P, a):
    """Izquierda: teocintle chiquito. Derecha: mazorca de hoy."""
    d.rectangle([0, 1500, W, H], fill=hx("#6b4a2a", 200))
    teocintle(d, W / 4 + 20, 1150, 1.0 * pop(t, 0.1))
    if a.get("ambos", True):
        mazorca(d, 3 * W / 4 - 20, 1150, 1.1 * pop(t, 0.5))
        texto_centrado(d, 3 * W / 4 - 20, 820, "MAÍZ", 56, P["dato"], borde=6, color_borde="#111111")
    texto_centrado(d, W / 4 + 20, 900, "TEOCINTLE", 50, "#e0b57a", borde=6, color_borde="#111111")
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1600), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 660), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_seleccion(d, t, dur, P, a):
    """Generaciones: el teocintle se convierte poco a poco en mazorca (5 pasos)."""
    for i in range(5):
        x = 150 + i * 195
        s = pop(t, 0.2 + i * 0.35)
        if s <= 0.02:
            continue
        f = i / 4
        if i == 0:
            teocintle(d, x, 1150, 0.7 * s)
        else:
            mazorca(d, x, 1150, (0.35 + 0.45 * f) * s, granos=i >= 2)
        if i < 4 and s > 0.5:
            d.polygon([(x + 70, 1150), (x + 110, 1130), (x + 110, 1170)], fill=hx(P["dato"]))
    texto_centrado(d, W / 2, 1520, a.get("txt", "MILES DE AÑOS ESCOGIENDO LAS MEJORES"), 44, P["dato"], borde=5, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 660), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_mapa_mexico(d, t, dur, P, a):
    """Silueta simple de México con un pin en el valle del río Balsas."""
    d.polygon([(140, 760), (520, 720), (720, 860), (820, 1000), (900, 1080), (980, 1060), (1000, 1160), (880, 1240), (760, 1260), (640, 1200), (520, 1120), (400, 980), (260, 900)], fill=hx("#3f7a4a"), outline=hx("#111111"))
    d.polygon([(160, 800), (220, 820), (300, 1000), (260, 1020), (200, 900)], fill=hx("#3f7a4a"), outline=hx("#111111"))
    s = pop(t, 0.5)
    x, y = 600, 1130
    if s > 0.02:
        d.ellipse([x - 20 * s, y - 20 * s, x + 20 * s, y + 20 * s], fill=hx(P["dato"]), outline=hx("#111111"), width=4)
        texto_centrado(d, x, y + 60, "RÍO BALSAS", 40 * s + 1, P["dato"], borde=5, color_borde="#111111")
    texto_centrado(d, 480, 680, "MÉXICO", 56, "#ffffff", borde=6, color_borde="#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1450), a["valor"], 84 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: cachalotes que duermen parados
def cachalote_vertical(d, cx, cy, s, t, color="#4a5f9e"):
    """Cachalote en vertical, cabeza arriba (dibujado de lado y rotado a mano)."""
    if s <= 0.02:
        return
    lw = max(2, int(5 * s))
    sway = math.sin(t * 0.8) * 6 * s
    # cuerpo: cabeza cuadrada arriba, se afina hacia abajo
    top = cy - 330 * s
    d.rounded_rectangle([cx - 95 * s + sway, top, cx + 95 * s + sway, cy + 40 * s], int(60 * s), fill=hx(color), outline=hx("#111111"), width=lw)
    d.polygon([(cx - 90 * s + sway, cy + 20 * s), (cx + 90 * s + sway, cy + 20 * s), (cx + 35 * s, cy + 300 * s), (cx - 35 * s, cy + 300 * s)], fill=hx(color), outline=hx("#111111"))
    d.polygon([(cx, cy + 290 * s), (cx - 110 * s, cy + 360 * s), (cx, cy + 330 * s), (cx + 110 * s, cy + 360 * s)], fill=hx(color), outline=hx("#111111"))
    d.ellipse([cx + 40 * s + sway, top + 130 * s, cx + 62 * s + sway, top + 152 * s], fill=hx("#111111"))
    d.line([(cx + 60 * s + sway, top + 220 * s), (cx + 95 * s + sway, top + 200 * s)], fill=hx("#111111"), width=lw)


def esc_cachalotes_parados(d, t, dur, P, a):
    agua(d, 620, t, "#174d80", 230)
    n = a.get("n", 4)
    for i in range(n):
        x = W / 2 + (i - (n - 1) / 2) * 240
        y = 1160 + (i % 2) * 90
        cachalote_vertical(d, x, y + math.sin(t + i) * 8, 0.62 * pop(t, 0.1 + i * 0.2), t + i)
    if a.get("zzz"):
        for i in range(3):
            q = (t * 0.6 + i / 3) % 1
            texto_centrado(d, W / 2 + 260 + q * 60, 760 - q * 160, "Z", int(50 + 30 * i), "#ffffff", borde=5, color_borde="#111111")
    if a.get("barco"):
        bx = lerp(-200, W / 2 - 60, ease_out(clamp(t / 2.5)))
        bote(d, bx, 620, 1.0, t)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1640), a["grande"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 530), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_sensor(d, t, dur, P, a):
    """Cachalote con una ventosa-sensor y una gráfica de profundidad."""
    agua(d, 620, t, "#174d80", 230)
    cachalote(d, W / 2, 900, 0.9 * pop(t, 0.05), t)
    s = pop(t, 0.5)
    if s > 0.02:
        x, y = W / 2 - 40, 830
        d.rounded_rectangle([x - 30 * s, y - 22 * s, x + 30 * s, y + 22 * s], int(8 * s), fill=hx(P["dato"]), outline=hx("#111111"), width=4)
        for i in range(3):
            r = 50 + i * 35 + (t * 60) % 35
            d.arc([x - r, y - r, x + r, y + r], 220, 320, fill=hx("#ffffff", 150), width=4)
    # gráfica
    gx0, gx1, gy0 = 140, W - 140, 1250
    d.rounded_rectangle([gx0 - 20, gy0 - 30, gx1 + 20, gy0 + 380], 20, fill=hx("#0d1a2c", 220), outline=hx("#ffffff"), width=3)
    k = ease_out(clamp((t - 0.6) / 2.0))
    pts = []
    for i in range(61):
        q = i / 60
        if q > k:
            break
        x = lerp(gx0, gx1, q)
        if 0.35 < q < 0.6:
            y = gy0 + 60  # deriva quieta cerca de la superficie
        else:
            y = gy0 + 60 + 270 * abs(math.sin(q * 9))
        pts.append((x, y))
    if len(pts) > 1:
        d.line(pts, fill=hx(P["dato"]), width=6)
    if k > 0.6:
        texto_centrado(d, W / 2, gy0 + 20, "QUIETOS Y PARADOS", 36, P["dato"], borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 530), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_reloj_sueno(d, t, dur, P, a):
    """Rueda del día con una tajada pequeña de sueño."""
    cx, cy, R = W / 2, 1100, 330
    k = ease_out(clamp((t - 0.3) / 1.2))
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=hx("#1d3554"), outline=hx("#ffffff"), width=6)
    pct = a.get("pct", 7)
    d.pieslice([cx - R, cy - R, cx + R, cy + R], -90, -90 + 360 * pct / 100 * k, fill=hx(P["dato"]), outline=hx("#111111"), width=4)
    texto_centrado(d, cx, cy, a.get("valor", "≈ 7%"), 110 * max(pop(t, 0.6), 0.01), "#ffffff", borde=8, color_borde="#111111")
    texto_centrado(d, cx, cy + R + 80, a.get("txt", "DEL TIEMPO DURMIENDO"), 50, P["dato"], borde=6, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: la libélula cazadora
def libelula(d, cx, cy, s, t, mira=1, color="#2fb7a8"):
    if s <= 0.02:
        return
    m = mira
    lw = max(2, int(4 * s))
    ale = math.sin(t * 40) * 0.5 + 0.5
    for dx, dy in ((-10, -1), (25, -1)):
        for sg in (-1, 1):
            w = 200 * s
            h = (40 + 20 * ale) * s
            x = cx + m * dx * s
            d.ellipse([x - 30 * s, cy + sg * 10 * s - (h if sg < 0 else 0), x + w * 0.0 + 30 * s + 0, cy + sg * 10 * s + (h if sg > 0 else 0)], fill=None)
            d.polygon([(x, cy), (x - m * 20 * s, cy + sg * (h + 120 * s)), (x + m * 40 * s, cy + sg * (h + 130 * s)), (x + m * 30 * s, cy + sg * 10 * s)], fill=hx("#cfefff", 140), outline=hx("#ffffff", 200))
    d.rounded_rectangle([cx - m * 260 * s if m > 0 else cx + 10 * s, cy - 12 * s, cx - 10 * s if m > 0 else cx + m * -260 * s + 0, cy + 12 * s], int(10 * s), fill=hx(color), outline=hx("#111111"), width=lw)
    d.ellipse([cx - 40 * s, cy - 30 * s, cx + 40 * s, cy + 30 * s], fill=hx(color), outline=hx("#111111"), width=lw)
    hx1 = cx + m * 70 * s
    d.ellipse([hx1 - 42 * s, cy - 40 * s, hx1 + 42 * s, cy + 40 * s], fill=hx("#2a5a8a"), outline=hx("#111111"), width=lw)
    d.ellipse([hx1 - 20 * s, cy - 28 * s, hx1 + 5 * s, cy - 8 * s], fill=hx("#ffffff", 160))


def mosca(d, cx, cy, s, t):
    if s <= 0.02:
        return
    a = math.sin(t * 50) * 0.5 + 0.5
    d.ellipse([cx - 18 * s, cy - 24 * s - 10 * a * s, cx + 6 * s, cy - 2 * s], fill=hx("#ffffff", 150))
    d.ellipse([cx - 6 * s, cy - 24 * s - 10 * a * s, cx + 18 * s, cy - 2 * s], fill=hx("#ffffff", 150))
    d.ellipse([cx - 14 * s, cy - 10 * s, cx + 14 * s, cy + 10 * s], fill=hx("#333333"), outline=hx("#111111"))
    d.ellipse([cx + 8 * s, cy - 7 * s, cx + 20 * s, cy + 5 * s], fill=hx("#aa2222"))


def esc_libelula_caza(d, t, dur, P, a):
    """La libélula intercepta a la mosca: vuela hacia donde VA a estar."""
    k = clamp((t - 0.3) / 2.0)
    mx, my = lerp(W - 100, 560, k), 900 + math.sin(k * 6) * 60
    if a.get("atrapa", True) and k >= 1:
        lx, ly = 560 + 60, my
    else:
        px, py = lerp(W - 100, 560, min(1, k + 0.35)), 900
        lx, ly = lerp(420, px, ease_out(k)), lerp(1500, py, ease_out(k))
    if a.get("ruta", True):
        fx, fy = 560, 900
        for i in range(12):
            q = i / 11
            d.ellipse([lerp(420, fx, q) - 5, lerp(1500, fy, q) - 5, lerp(420, fx, q) + 5, lerp(1500, fy, q) + 5], fill=hx(P["dato"], 160))
        d.ellipse([fx - 30, fy - 30, fx + 30, fy + 30], outline=hx(P["dato"]), width=5)
    if not (a.get("atrapa", True) and k >= 1):
        mosca(d, mx, my, 1.6, t)
    libelula(d, lx, ly, 1.3, t, mira=1)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1640), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_marcador_caza(d, t, dur, P, a):
    """10 intentos por animal: verdes = atrapó, grises = falló."""
    filas = a.get("filas", [["LIBÉLULA", 9], ["LEÓN", 3]])
    for j, (nom, ok) in enumerate(filas):
        y = 880 + j * 380
        texto_centrado(d, W / 2, y - 120, nom, 60 * max(pop(t, 0.2 + j * 0.8), 0.01), "#ffffff", borde=6, color_borde="#111111")
        for i in range(10):
            s = pop(t, 0.4 + j * 0.8 + i * 0.06)
            if s <= 0.02:
                continue
            x = 150 + i * 87
            c = P["dato"] if i < ok else "#555555"
            d.ellipse([x - 32 * s, y - 32 * s, x + 32 * s, y + 32 * s], fill=hx(c), outline=hx("#111111"), width=4)
        if pop(t, 1.2 + j * 0.8) > 0.5:
            texto_centrado(d, W / 2, y + 90, a.get("txts", ["MÁS DE 9 DE CADA 10", "UNOS 3 DE CADA 10"])[j], 46, P["dato"] if j == 0 else "#ff7a5a", borde=5, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_ojo_libelula(d, t, dur, P, a):
    """Ojo compuesto: miles de lentecitos hexagonales."""
    cx, cy, R = W / 2, 1100, 380
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=hx("#1f4d7a"), outline=hx("#111111"), width=8)
    k = ease_out(clamp((t - 0.2) / 1.5))
    r = 26
    rows = int(2 * R / (r * 1.5))
    for i in range(rows):
        for j in range(int(2 * R / (r * 1.73)) + 1):
            x = cx - R + j * r * 1.73 + (i % 2) * r * 0.86
            y = cy - R + i * r * 1.5
            if (x - cx) ** 2 + (y - cy) ** 2 > (R - 20) ** 2:
                continue
            if ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 > R * k:
                continue
            pts = [(x + r * 0.85 * math.cos(math.pi / 3 * q + math.pi / 6), y + r * 0.85 * math.sin(math.pi / 3 * q + math.pi / 6)) for q in range(6)]
            d.polygon(pts, fill=hx("#3f86c4"), outline=hx("#9fd0ff"))
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1620), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: la bomba y el aire
def esc_desierto_prueba(d, t, dur, P, a):
    """Desierto de noche, torre de prueba y, si 'boom', destello y hongo genérico."""
    d.rectangle([0, 0, W, 1400], fill=hx("#101428"))
    estrellas(d)
    d.rectangle([0, 1400, W, H], fill=hx("#8a6a44"))
    for x in (180, 820):
        d.polygon([(x - 60, 1400), (x, 1300), (x + 60, 1400)], fill=hx("#5d4a30"))
    tx = W / 2
    d.line([(tx - 60, 1400), (tx, 1000)], fill=hx("#999999"), width=6)
    d.line([(tx + 60, 1400), (tx, 1000)], fill=hx("#999999"), width=6)
    for i in range(6):
        y = 1400 - i * 65
        w = 60 * (1 - i / 6.2)
        d.line([(tx - w, y), (tx + w, y)], fill=hx("#999999"), width=4)
    d.rectangle([tx - 30, 970, tx + 30, 1010], fill=hx("#cccccc"), outline=hx("#111111"), width=3)
    if a.get("boom"):
        k = ease_out(clamp((t - 0.4) / 1.6))
        if k > 0:
            d.rectangle([0, 0, W, H], fill=hx("#ffffff", int(200 * (1 - k))))
            r = 120 + 260 * k
            cy = lerp(1000, 760, k)
            d.rectangle([tx - 50 * k - 20, cy, tx + 50 * k + 20, 1400], fill=hx("#ff9a3a", 220))
            d.ellipse([tx - r * 1.3, cy - r * 0.8, tx + r * 1.3, cy + r * 0.6], fill=hx("#ffb84a", 240), outline=hx("#ff6a1a"), width=6)
            d.ellipse([tx - r * 0.8, cy - r * 0.5, tx + r * 0.8, cy + r * 0.3], fill=hx("#fff1a8", 230))
    if a.get("fecha"):
        texto_centrado(d, W / 2, 1600, a["fecha"], 80 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_aire_arde(d, t, dur, P, a):
    """Planeta con atmósfera; 'miedo': el aire se pone naranja; 'no': se apaga solo."""
    cx, cy, R = W / 2, 1100, 330
    modo = a.get("modo", "miedo")
    k = ease_out(clamp((t - 0.4) / 1.5))
    atm = "#5aa9ff"
    if modo == "miedo":
        atm = lerp_color("#5aa9ff", "#ff6a1a", k)
    elif modo == "no":
        atm = lerp_color("#ff6a1a", "#5aa9ff", k)
    d.ellipse([cx - R - 60, cy - R - 60, cx + R + 60, cy + R + 60], fill=hx(atm, 120))
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=hx("#1f5f8a"), outline=hx("#111111"), width=6)
    d.polygon([(cx - 200, cy - 100), (cx - 60, cy - 220), (cx + 40, cy - 120), (cx - 60, cy + 40)], fill=hx("#3f7a4a"))
    d.polygon([(cx + 80, cy + 20), (cx + 230, cy - 40), (cx + 200, cy + 180), (cx + 90, cy + 220)], fill=hx("#3f7a4a"))
    if modo == "miedo" and k > 0.3:
        for i in range(14):
            ang = i / 14 * math.tau + t
            r1 = R + 40 + 20 * math.sin(t * 6 + i)
            d.polygon([(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1), (cx + math.cos(ang + 0.12) * (r1 + 70 * k), cy + math.sin(ang + 0.12) * (r1 + 70 * k)), (cx + math.cos(ang + 0.24) * r1, cy + math.sin(ang + 0.24) * r1)], fill=hx("#ffb84a", 200))
        texto_centrado(d, cx, cy + R + 140, "?", 160, P["dato"], borde=10, color_borde="#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1620), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_calculos(d, t, dur, P, a):
    """Pizarra con cuentas y una balanza: calor que se pierde vs calor que se gana."""
    d.rounded_rectangle([100, 700, W - 100, 1500], 20, fill=hx("#1e3a2a"), outline=hx("#6b4a2a"), width=18)
    rnd = random.Random(5)
    lineas = ["N + N → ?", "E = mc²", "T ≈ ...", "pierde > gana", "σT⁴", "∫ dE/dt"]
    for i, l in enumerate(lineas):
        if pop(t, 0.2 + i * 0.25) > 0.5:
            texto_centrado(d, 300 + (i % 2) * 480, 800 + (i // 2) * 160, l, 52, "#e8f0e8")
    if a.get("balanza"):
        k = ease_out(clamp((t - 0.6) / 1.0))
        cx, cy = W / 2, 1320
        ang = 0.25 * k
        x1, y1 = cx - 260 * math.cos(ang), cy - 260 * math.sin(ang)
        x2, y2 = cx + 260 * math.cos(ang), cy + 260 * math.sin(ang)
        d.line([(x1, y1), (x2, y2)], fill=hx("#ffffff"), width=8)
        d.polygon([(cx - 30, cy + 60), (cx + 30, cy + 60), (cx, cy)], fill=hx("#ffffff"))
        texto_centrado(d, x1, y1 + 60, "SE GANA", 40, "#ff9a3a", borde=4, color_borde="#111111")
        texto_centrado(d, x2, y2 + 60, "SE PIERDE", 40, "#5aa9ff", borde=4, color_borde="#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1620), a["valor"], 70 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: la hormiga que se va sola
def hormiguero(d, cx, base, s=1.0):
    d.chord([cx - 330 * s, base - 260 * s, cx + 330 * s, base + 260 * s], 180, 360, fill=hx("#9a6a3a"), outline=hx("#111111"), width=5)
    d.ellipse([cx - 45 * s, base - 70 * s, cx + 45 * s, base - 10 * s], fill=hx("#2a1a0a"))
    rnd = random.Random(3)
    for i in range(40):
        x = cx + rnd.uniform(-280, 280) * s
        y = base - rnd.uniform(5, 200) * s
        if ((x - cx) / (330 * s)) ** 2 + ((base - y) / (260 * s)) ** 2 < 0.9:
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=hx("#7a4f28"))


def esc_hormiga_sola(d, t, dur, P, a):
    """Hormiguero; varias hormigas cerca; una (gris/débil) se aleja sola."""
    d.rectangle([0, 1350, W, H], fill=hx("#5b3d22"))
    hormiguero(d, W / 2 - 150, 1360)
    for i in range(5):
        ang = t * 0.8 + i * 1.25
        x = W / 2 - 150 + math.cos(ang) * 230
        y = 1420 + math.sin(ang) * 40
        hormiga(d, x, y, 1.0, t + i, ang=ang + math.pi / 2)
    if a.get("sale", True):
        k = ease_out(clamp((t - 0.4) / max(1.0, dur * 0.8)))
        x = lerp(W / 2 + 80, W - 260, k)
        hormiga(d, x, 1560 + math.sin(t * 6) * 4, 2.2, t * 0.5, ang=0.0, color=a.get("color", "#8a7a6a"))
        if a.get("contagio"):
            for j in range(6):
                q = (t * 0.7 + j / 6) % 1
                d.ellipse([x - 30 + j * 10, 1460 - q * 60, x - 20 + j * 10, 1470 - q * 60], fill=hx("#9be34a", int(220 * (1 - q))))
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1700), a["grande"], 76 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_hormigas_estudio(d, t, dur, P, a):
    """Cajitas de laboratorio con colonias y contador."""
    for i in range(6):
        x = 220 + (i % 3) * 320
        y = 900 + (i // 3) * 330
        s = pop(t, 0.1 + i * 0.12)
        if s <= 0.02:
            continue
        d.rounded_rectangle([x - 130 * s, y - 110 * s, x + 130 * s, y + 110 * s], int(18 * s), fill=hx("#f0ead8", 230), outline=hx("#111111"), width=4)
        for j in range(4):
            hormiga(d, x - 70 * s + j * 45 * s, y + math.sin(t * 2 + j + i) * 20 * s, 0.28 * s, t + j, ang=j)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1560), a["valor"], 80 * max(pop(t, 0.6), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 620), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_porcentaje(d, t, dur, P, a):
    """Número grande de porcentaje con 10 iconitos de hormiga (9 se van)."""
    texto_centrado(d, W / 2, 900, a.get("valor", "92%"), 300 * max(pop(t, 0.1), 0.01), P["dato"], borde=14, color_borde="#111111")
    for i in range(10):
        s = pop(t, 0.5 + i * 0.07)
        x = 150 + i * 87
        hormiga(d, x, 1260, 0.9 * s, t + i, ang=0.0, color="#8a7a6a" if i < a.get("n", 9) else "#d9822b")
    texto_centrado(d, W / 2, 1400, a.get("txt", "SE FUERON ANTES DE MORIR"), 48, "#ffffff", borde=6, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: el diamante y el martillo
def diamante(d, cx, cy, s, rotura=0.0):
    if s <= 0.02:
        return
    top = [(cx - 150 * s, cy - 60 * s), (cx - 80 * s, cy - 130 * s), (cx + 80 * s, cy - 130 * s), (cx + 150 * s, cy - 60 * s)]
    tip = (cx, cy + 170 * s)
    if rotura <= 0:
        d.polygon(top + [tip], fill=hx("#bfe9ff"), outline=hx("#111111"), width=max(2, int(5 * s)))
        d.polygon([(cx - 150 * s, cy - 60 * s), (cx + 150 * s, cy - 60 * s), tip], fill=hx("#9fd8f5"), outline=hx("#111111"))
        for x in (-80, 0, 80):
            d.line([(cx + x * s, cy - 60 * s), tip], fill=hx("#ffffff", 160), width=max(1, int(3 * s)))
        d.polygon([(cx - 60 * s, cy - 120 * s), (cx - 20 * s, cy - 120 * s), (cx - 40 * s, cy - 70 * s)], fill=hx("#ffffff", 200))
    else:
        rnd = random.Random(9)
        for i in range(14):
            ang = rnd.uniform(0, math.tau)
            r = rotura * rnd.uniform(80, 360) * s
            x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r * 0.6
            q = rnd.uniform(18, 45) * s
            d.polygon([(x, y - q), (x + q * 0.8, y), (x, y + q * 0.7), (x - q * 0.9, y + q * 0.1)], fill=hx("#bfe9ff"), outline=hx("#111111"), width=3)


def esc_diamante(d, t, dur, P, a):
    """Diamante brillando; 'raya': una punta de acero no lo raya; 'martillo': golpe y se rompe."""
    cx, cy = W / 2, 1100
    modo = a.get("modo", "brilla")
    rot = 0.0
    if modo == "martillo":
        kh = clamp((t - 0.3) / 0.6)
        ang = lerp(-1.2, 0.0, ease_out(kh))
        hx0, hy0 = cx + 260, cy - 430
        L = 380
        ex, ey = hx0 - math.sin(ang + 0.9) * L * 0.0, hy0
        # mango
        tipx = cx + 40 * (1 - kh) + 0
        tipy = lerp(cy - 520, cy - 150, ease_out(kh))
        d.line([(tipx + 40, tipy - 20), (tipx + 340, tipy - 260)], fill=hx("#8a5a2a"), width=26)
        d.rounded_rectangle([tipx - 110, tipy - 80, tipx + 110, tipy + 10], 14, fill=hx("#777777"), outline=hx("#111111"), width=5)
        if kh >= 1:
            rot = ease_out(clamp((t - 0.9) / 0.6))
            if rot < 0.5:
                estallido(d, cx, cy, 200 * rot * 2, "#ffffff", rot * 2)
    diamante(d, cx, cy, 1.4 * pop(t, 0.05), rotura=rot)
    if modo == "brilla":
        for i in range(4):
            q = (t * 0.8 + i / 4) % 1
            r = 20 * math.sin(q * math.pi)
            x, y = cx + (-1) ** i * (120 + 40 * i), cy - 200 + i * 60
            d.line([(x - r, y), (x + r, y)], fill=hx("#ffffff"), width=4)
            d.line([(x, y - r), (x, y + r)], fill=hx("#ffffff"), width=4)
    if modo == "raya":
        k = ease_out(clamp((t - 0.3) / 1.2))
        x = lerp(cx - 300, cx + 60, k)
        d.polygon([(x - 200, cy - 300), (x - 180, cy - 320), (x + 10, cy - 110), (x - 5, cy - 100)], fill=hx("#b0b0b0"), outline=hx("#111111"))
        if k > 0.8:
            texto_centrado(d, cx + 260, cy - 260, "NI UN RASGUÑO", 44, P["dato"], borde=5, color_borde="#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1560), a["valor"], 76 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_dureza_tenacidad(d, t, dur, P, a):
    """Dos barras: DUREZA (diamante gana) y TENACIDAD (acero gana)."""
    filas = [("DUREZA", "no se raya", [("DIAMANTE", 1.0, "#bfe9ff"), ("ACERO", 0.45, "#9a9a9a")]),
             ("TENACIDAD", "aguanta golpes", [("DIAMANTE", 0.3, "#bfe9ff"), ("ACERO", 0.9, "#9a9a9a")])]
    hasta = a.get("hasta", 2)
    for j, (tit, sub, barras) in enumerate(filas[:hasta]):
        y0 = 820 + j * 430
        s = pop(t, 0.2 + j * 0.9)
        if s <= 0.02:
            continue
        texto_centrado(d, W / 2, y0, tit, 62 * s, P["dato"], borde=6, color_borde="#111111")
        texto_centrado(d, W / 2, y0 + 60, f"({sub})", 36 * s, "#ffffff", borde=4, color_borde="#111111")
        for i, (nom, v, c) in enumerate(barras):
            k = ease_out(clamp((t - 0.4 - j * 0.9) / 0.9))
            y = y0 + 140 + i * 110
            texto_centrado(d, 230, y, nom, 40, "#ffffff", borde=4, color_borde="#111111")
            d.rounded_rectangle([380, y - 32, 380 + 560 * v * k + 4, y + 32], 14, fill=hx(c), outline=hx("#111111"), width=4)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_red_cristal(d, t, dur, P, a):
    """Red de átomos de carbono; 'plano': línea de corte por donde se parte."""
    cx, cy = W / 2, 1100
    pts = []
    for i in range(-4, 5):
        for j in range(-4, 5):
            x = cx + i * 100 + (j % 2) * 50
            y = cy + j * 90
            pts.append((x, y))
    for (x, y) in pts:
        for (x2, y2) in pts:
            if 0 < (x - x2) ** 2 + (y - y2) ** 2 <= 110 ** 2 and x < x2 + 0.1:
                d.line([(x, y), (x2, y2)], fill=hx("#7fb7d9"), width=4)
    for (x, y) in pts:
        d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=hx("#2b2b2b"), outline=hx("#9fd8f5"), width=3)
    if a.get("plano"):
        k = ease_out(clamp((t - 0.5) / 1.0))
        d.line([(cx - 470, cy + 430), (lerp(cx - 470, cx + 470, k), lerp(cy + 430, cy - 430, k))], fill=hx(P["rojo"]), width=12)
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1620), a["valor"], 70 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


# ---------------------------------------------------------------- escenas: el televisor encendido
def televisor(d, cx, cy, s, t, encendida=True):
    d.rounded_rectangle([cx - 210 * s, cy - 150 * s, cx + 210 * s, cy + 150 * s], int(20 * s), fill=hx("#222222"), outline=hx("#111111"), width=6)
    if encendida:
        g = 150 + int(60 * math.sin(t * 7))
        d.rectangle([cx - 180 * s, cy - 120 * s, cx + 180 * s, cy + 120 * s], fill=hx("#3a6aa0"))
        rnd = random.Random(int(t * 12))
        for i in range(40):
            y = cy - 120 * s + rnd.uniform(0, 240 * s)
            d.line([(cx - 180 * s, y), (cx + 180 * s, y)], fill=hx("#ffffff", rnd.randint(10, 70)), width=2)
    else:
        d.rectangle([cx - 180 * s, cy - 120 * s, cx + 180 * s, cy + 120 * s], fill=hx("#111111"))
    d.line([(cx - 60 * s, cy + 150 * s), (cx - 100 * s, cy + 220 * s)], fill=hx("#111111"), width=8)
    d.line([(cx + 60 * s, cy + 150 * s), (cx + 100 * s, cy + 220 * s)], fill=hx("#111111"), width=8)


def esc_sala_tele(d, t, dur, P, a):
    """Sala a oscuras con la tele prendida y un sillón vacío (sin personas)."""
    d.rectangle([0, 0, W, H], fill=hx("#0c0e16", 180))
    d.rectangle([0, 1450, W, H], fill=hx("#2a2422"))
    tx, ty = W / 2 + 180, 1120
    # brillo
    for r in range(5):
        d.ellipse([tx - 400 - r * 60, ty - 300 - r * 40, tx + 300 + r * 60, ty + 400 + r * 40], fill=hx("#3a6aa0", 12))
    televisor(d, tx, ty, 1.0, t, a.get("prendida", True))
    sx, sy = W / 2 - 250, 1450
    d.rounded_rectangle([sx - 170, sy - 330, sx + 170, sy - 120], 40, fill=hx("#5a3a3a"), outline=hx("#111111"), width=5)
    d.rounded_rectangle([sx - 200, sy - 170, sx + 200, sy - 40], 30, fill=hx("#6a4646"), outline=hx("#111111"), width=5)
    if a.get("cartas"):
        rnd = random.Random(4)
        n = int(lerp(3, 26, ease_out(clamp(t / 2.5))))
        for i in range(n):
            x = 120 + rnd.uniform(0, 360)
            y = 1690 - i * 9
            d.rectangle([x - 60, y - 30, x + 60, y + 30], fill=hx("#efe9da"), outline=hx("#111111"), width=2)
    if a.get("grande"):
        texto_centrado(d, W / 2, a.get("y_grande", 1600), a["grande"], 76 * max(pop(t, 0.4), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_calendario(d, t, dur, P, a):
    """Calendario que pasa de 'desde' a 'hasta'."""
    desde, hasta = a.get("desde", 2003), a.get("hasta", 2006)
    k = ease_out(clamp((t - 0.3) / max(1.0, dur * 0.7)))
    anio = int(round(lerp(desde, hasta, k)))
    cx, cy = W / 2, 1080
    d.rounded_rectangle([cx - 260, cy - 260, cx + 260, cy + 240], 24, fill=hx("#f5f2ea"), outline=hx("#111111"), width=6)
    d.rectangle([cx - 260, cy - 260, cx + 260, cy - 140], fill=hx(P["rojo"]), outline=hx("#111111"), width=6)
    for x in (cx - 140, cx + 140):
        d.rounded_rectangle([x - 14, cy - 300, x + 14, cy - 220], 8, fill=hx("#555555"))
    texto_centrado(d, cx, cy + 40, str(anio), 170, "#111111")
    if a.get("valor"):
        texto_centrado(d, W / 2, a.get("y_valor", 1520), a["valor"], 70 * max(pop(t, 0.5), 0.01), P["dato"], borde=8, color_borde="#111111", ancho_max=980)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 600), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_edificio_ruido(d, t, dur, P, a):
    """Edificio con muchas ventanas; ruido de todos lados; una ventana azul (la tele)."""
    d.rectangle([180, 640, W - 180, 1700], fill=hx("#3a3a48"), outline=hx("#111111"), width=6)
    for r in range(8):
        for c in range(5):
            x = 260 + c * 140
            y = 700 + r * 120
            col = "#3a6aa0" if (r, c) == (4, 2) else ("#f2d27a" if (r * 5 + c) % 3 else "#1a1a22")
            d.rectangle([x, y, x + 90, y + 80], fill=hx(col), outline=hx("#111111"), width=3)
    for i in range(6):
        q = (t * 0.8 + i / 6) % 1
        x = 140 if i % 2 else W - 140
        texto_centrado(d, x, 1500 - q * 700, "♪" if i % 3 else "!", 60, "#ffffff", borde=4, color_borde="#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_amigos(d, t, dur, P, a):
    """Varias figuras genéricas, cada una con un globo '¿la habrá llamado alguien?'."""
    for i in range(3):
        x = 220 + i * 320
        figura(d, x, 1500, 1.0 * pop(t, 0.1 + i * 0.25), color=("#3f6bff", "#e0603a", "#3aa86b")[i])
        s = pop(t, 0.6 + i * 0.25)
        if s > 0.1:
            d.rounded_rectangle([x - 120 * s, 900 - 70 * s, x + 120 * s, 900 + 70 * s], int(30 * s), fill=hx("#ffffff"), outline=hx("#111111"), width=4)
            for k2, linea in enumerate(a.get("dice", ["SEGURO OTRO", "LA LLAMÓ"])):
                texto_centrado(d, x, 880 + k2 * 40, linea, int(30 * s) + 1, "#111111", ancho_max=220 * s + 10)
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 640), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


def esc_telefono(d, t, dur, P, a):
    """Celular con un mensaje: 'Escríbele hoy a alguien'."""
    cx, cy = W / 2, 1100
    s = pop(t, 0.1)
    d.rounded_rectangle([cx - 230 * s, cy - 420 * s, cx + 230 * s, cy + 420 * s], int(50 * s), fill=hx("#1a1a1a"), outline=hx("#111111"), width=6)
    d.rounded_rectangle([cx - 200 * s, cy - 370 * s, cx + 200 * s, cy + 370 * s], int(30 * s), fill=hx("#eef3f8"))
    if pop(t, 0.6) > 0.3:
        d.rounded_rectangle([cx - 170, cy - 60, cx + 150, cy + 60], 30, fill=hx(P["dato"]), outline=hx("#111111"), width=3)
        texto_centrado(d, cx - 10, cy, a.get("txt", "¿CÓMO ESTÁS?"), 40, "#111111")
    if a.get("etiqueta"):
        etiqueta(d, W / 2, a.get("y_etiqueta", 560), a["etiqueta"], pop(t, 0.3), fondo_c=P["dato"], tam=46, sub=a.get("sub"))


ESCENAS = {k[4:]: v for k, v in globals().items() if k.startswith("esc_")}


# ---------------------------------------------------------------- subtítulos
def agrupar(palabras, maximo):
    grupos, actual = [], []
    for p in palabras:
        actual.append(p)
        if len(actual) >= maximo or p.get("corte"):
            grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    return grupos


def color_palabra(p, P, resaltar):
    limpio = p["texto"].lower().strip(PUNT)
    if limpio in resaltar:
        return P[resaltar[limpio]]
    if any(ch.isdigit() for ch in limpio):
        return P["dato"]
    return P["texto"]


PUNT = ",.:;?!…\"¿¡'"


def dibujar_sub(d, t, grupos, P, estilo, resaltar):
    g = next((g for i, g in enumerate(grupos) if g[0]["ini"] - 0.05 <= t < (grupos[i + 1][0]["ini"] - 0.05 if i + 1 < len(grupos) else g[-1]["fin"] + 0.5)), None)
    if not g:
        return
    visibles = [p for p in g if p["ini"] - 0.05 <= t]
    if estilo == "arriba":
        f = fuente(74)
        lineas, linea = [], []
        for p in visibles:
            prueba = " ".join(q["texto"].upper() for q in linea + [p])
            if d.textlength(prueba, font=f) > 900 and linea:
                lineas.append(linea)
                linea = [p]
            else:
                linea.append(p)
        if linea:
            lineas.append(linea)
        y = 250
        for ln in lineas:
            total = d.textlength(" ".join(q["texto"].upper() for q in ln), font=f)
            x = W / 2 - total / 2
            for q in ln:
                txt = q["texto"].upper()
                d.text((x, y), txt, font=f, fill=hx(color_palabra(q, P, resaltar)), anchor="lm",
                       stroke_width=4, stroke_fill=hx("#0b0b0b"))
                x += d.textlength(txt + " ", font=f)
            y += 90
    else:  # centro, palabra por palabra grande con rebote
        p = visibles[-1]
        s = 0.75 + 0.25 * ease_back((t - p["ini"] + 0.05) / 0.18)
        txt = " ".join(q["texto"].upper() for q in visibles[-2:])
        f = fuente(118 * s)
        while d.textlength(txt, font=f) > 960:
            f = fuente(f.size - 6)
        d.text((W / 2, 1640), txt, font=f, fill=hx(color_palabra(p, P, resaltar)), anchor="mm",
               stroke_width=10, stroke_fill=hx("#0b0b0b"))


# ---------------------------------------------------------------- audio
def leer_wav(ruta):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768


def escribir_wav(ruta, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def musica(dur, bpm, tono):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    base = 220 * 2 ** (tono / 12)
    acordes = [[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]]  # i - VI - III - VII
    compas = beat * 4
    for k in range(int(dur / compas) + 1):
        ac = acordes[k % 4]
        a0, a1 = int(k * compas * SR), min(n, int((k + 1) * compas * SR))
        if a0 >= n:
            break
        tt = t[a0:a1] - k * compas
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (compas - tt) / 0.3)
        for semi in ac:
            f = base / 2 * 2 ** (semi / 12)
            out[a0:a1] += 0.05 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt))
        for e in range(8):  # arpegio
            s0 = a0 + int(e * beat / 2 * SR)
            if s0 >= n:
                break
            L = min(int(0.35 * SR), n - s0)
            te = np.arange(L) / SR
            f = base * 2 ** (ac[e % 3] / 12) * (2 if e % 4 == 3 else 1)
            out[s0:s0 + L] += 0.06 * np.exp(-te * 9) * np.sin(2 * np.pi * f * te) * (np.sin(np.pi * 2 * f * te * 2) * 0.2 + 1)
        for b in range(4):  # bombo y hi-hat
            s0 = a0 + int(b * beat * SR)
            if s0 >= n:
                break
            L = min(int(0.25 * SR), n - s0)
            te = np.arange(L) / SR
            if b in (0, 2):
                fk = 50 + 90 * np.exp(-te * 30)
                out[s0:s0 + L] += 0.35 * np.exp(-te * 14) * np.sin(2 * np.pi * np.cumsum(fk) / SR)
            h0 = s0 + int(beat / 2 * SR)
            if h0 < n:
                Lh = min(int(0.05 * SR), n - h0)
                ruido = np.random.default_rng(b + k).standard_normal(Lh)
                ruido = np.diff(ruido, prepend=0)
                out[h0:h0 + Lh] += 0.03 * np.exp(-np.arange(Lh) / SR * 80) * ruido
    fade = np.minimum(1, t / 1.0) * np.minimum(1, (dur - t) / 1.5)
    return out * fade


def sfx_pop(f0=700, f1=1300, L=0.07):
    te = np.arange(int(L * SR)) / SR
    f = np.linspace(f0, f1, len(te))
    return 0.35 * np.exp(-te * 40) * np.sin(2 * np.pi * np.cumsum(f) / SR)


def sfx_whoosh(L=0.3, seed=0):
    n = int(L * SR)
    r = np.random.default_rng(seed).standard_normal(n)
    k = 40
    suave = np.convolve(r, np.ones(k) / k, mode="same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return 0.5 * env * (r - suave) * 0.5


def mezclar(voz_wav, dur, cortes, dings, cfg):
    v = leer_wav(voz_wav)
    n = int(dur * SR)
    v = np.pad(v, (0, max(0, n - len(v))))[:n]
    m = musica(dur, cfg.get("bpm", 100), cfg.get("tono", 0))
    # ducking: baja la música cuando hay voz
    win = int(0.15 * SR)
    env = np.sqrt(np.convolve(v ** 2, np.ones(win) / win, mode="same"))
    env = env / (env.max() + 1e-9)
    gm = cfg.get("vol_musica", 0.55) * (1 - 0.6 * np.clip(env * 3, 0, 1))
    fx = np.zeros(n, np.float32)
    for i, c in enumerate(cortes):
        w_ = sfx_whoosh(seed=i)
        s0 = int(max(0, c - 0.18) * SR)
        fx[s0:s0 + len(w_)] += w_[:max(0, n - s0)] * cfg.get("vol_fx", 0.5)
    for c in dings:
        p = sfx_pop(900, 1600, 0.09)
        s0 = int(c * SR)
        fx[s0:s0 + len(p)] += p[:max(0, n - s0)] * cfg.get("vol_fx", 0.5)
    return v * 1.0 + m * gm + fx, m, fx


# ---------------------------------------------------------------- principal
def main():
    ruta_guion, salida = Path(sys.argv[1]), Path(sys.argv[2])
    g = json.loads(ruta_guion.read_text(encoding="utf-8"))
    P = g["paleta"]
    tmp = ruta_guion.parent / "_temp" / ruta_guion.stem
    tmp.mkdir(parents=True, exist_ok=True)
    salida.parent.mkdir(parents=True, exist_ok=True)

    print("1/4 Voz…")
    inicios, palabras, entradas, filtros = [], [], [], []
    t = g.get("inicio_voz", 0.25)
    pausa = g.get("pausa", 0.15)
    for i, frase in enumerate(g["guion"]):
        mp3 = tmp / f"frase-{i}.mp3"
        pals, d = voz.generar(frase, g, mp3)
        inicios.append(t)
        palabras += [{**p, "ini": p["ini"] + t, "fin": p["fin"] + t} for p in pals]
        entradas += ["-i", str(mp3)]
        filtros.append(f"[{i}:a]aresample={SR},apad=pad_dur={pausa}[a{i}]")
        t += d + pausa
    dur = t + g.get("cola", 1.2)
    n = len(g["guion"])
    voz_wav = tmp / "voz.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex",
                    ";".join(filtros) + ";" + "".join(f"[a{i}]" for i in range(n)) +
                    f"concat=n={n}:v=0:a=1,adelay={int(g.get('inicio_voz', 0.25) * 1000)},loudnorm=I=-16:TP=-1.5[o]",
                    "-map", "[o]", "-ac", "1", "-ar", str(SR), str(voz_wav)], check=True)

    escenas = g["escenas"]
    tiempos = []
    for k, e in enumerate(escenas):
        ini = 0.0 if k == 0 else inicios[e["frases"][0]] - 0.08
        fin = (inicios[escenas[k + 1]["frases"][0]] - 0.08) if k + 1 < len(escenas) else dur
        tiempos.append((ini, fin))

    print("2/4 Audio (música + efectos)…")
    dings = [ini + 0.3 for (ini, _), e in zip(tiempos, escenas) if e["tipo"] in ("contador", "revelar", "numero")]
    mezcla, m, fx = mezclar(voz_wav, dur, [a for a, _ in tiempos[1:]], dings, g.get("audio", {}))
    escribir_wav(tmp / "mezcla.wav", mezcla)
    escribir_wav(tmp / "musica.wav", m * 0.8)
    escribir_wav(tmp / "efectos.wav", fx)

    print("3/4 Animación…")
    grupos = agrupar(palabras, g.get("palabras_sub", 4))
    resaltar = {k.lower(): v for k, v in g.get("resaltar", {}).items()}
    total = int(dur * FPS)
    video_tmp = tmp / "video.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                             "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", str(video_tmp)],
                            stdin=subprocess.PIPE)
    portada_t = g.get("portada_t", 1.2)
    for fr in range(total):
        tt = fr / FPS
        k = next(i for i, (a, b) in enumerate(tiempos) if tt < b or i == len(tiempos) - 1)
        a, b = tiempos[k]
        e = escenas[k]
        fondo_par = e.get("fondo") or (P["fondo"] if k % 2 == 0 else P["fondo2"])
        img = fondo(*fondo_par).copy()
        d = ImageDraw.Draw(img, "RGBA")
        ESCENAS[e["tipo"]](d, tt - a, b - a, P, e)
        # cámara: zoom suave dentro de la escena + golpe al entrar
        z = 1 + 0.035 * (tt - a) / max(b - a, 0.1) + 0.06 * (1 - ease_out((tt - a) / 0.25))
        if z > 1.001:
            cw, ch = int(W / z), int(H / z)
            img = img.crop(((W - cw) // 2, (H - ch) // 2, (W - cw) // 2 + cw, (H - ch) // 2 + ch)).resize((W, H), Image.BILINEAR)
            d = ImageDraw.Draw(img, "RGBA")
        if tt < g.get("gancho_dur", 0) and g.get("gancho"):
            s = pop(tt, 0.0, 0.3)
            etiqueta(d, W / 2, 560, g["gancho"], s, fondo_c=P["dato"], texto_c="#111111", tam=56)
        if tt < 3.0 and g.get("aviso_ia"):
            d.text((W / 2, H - 120), g["aviso_ia"], font=fuente(30, True), fill=hx("#ffffff", 200), anchor="mm",
                   stroke_width=3, stroke_fill=hx("#000000"))
        dibujar_sub(d, tt, grupos, P, g.get("estilo_sub", "arriba"), resaltar)
        if fr == int(portada_t * FPS) and not salida.with_name(salida.stem + "-portada.png").exists():
            img.convert("RGB").save(salida.with_name(salida.stem + "-portada.png"))
        proc.stdin.write(img.convert("RGB").tobytes())
        if fr % (FPS * 10) == 0:
            print(f"   {tt:5.1f}/{dur:.1f} s")
    proc.stdin.close()
    proc.wait()

    if g.get("portada"):  # portada diseñada: escena + título grande
        pc = g["portada"]
        img = fondo(*P["fondo"]).copy()
        d = ImageDraw.Draw(img, "RGBA")
        ESCENAS[pc.get("escena", escenas[0]["tipo"])](d, pc.get("t", 2.0), 4.0, P, pc.get("args", escenas[0]))
        texto_centrado(d, W / 2, 250, pc["linea1"], 92, "#ffffff", borde=6, color_borde="#111111")
        texto_centrado(d, W / 2, 390, pc["linea2"], 150, P["dato"], borde=12, color_borde="#111111")
        if pc.get("etiqueta"):
            etiqueta(d, W / 2, 1760, pc["etiqueta"], 1.0, fondo_c="#ffffff", tam=40)
        img.convert("RGB").save(salida.with_name(salida.stem + "-portada.png"))

    print("4/4 Exportando…")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video_tmp), "-i", str(tmp / "mezcla.wav"),
                    "-af", "loudnorm=I=-14:TP=-1.0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", str(SR), "-shortest", "-movflags", "+faststart", str(salida)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(voz_wav), "-b:a", "192k",
                    str(salida.with_name(salida.stem + "-voz.mp3"))], check=True)
    json.dump({"palabras": palabras, "inicios": inicios, "duracion": dur},
              open(tmp / "tiempos.json", "w"), ensure_ascii=False)
    print(f"Listo: {salida} ({voz.duracion(salida):.1f} s)")


if __name__ == "__main__":
    main()
