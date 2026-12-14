#!/usr/bin/env python3
"""Revisa los perfiles de competencia y lista sus videos más vistos que aún no usamos.

Uso: python3 scripts/investigar.py [AAAA-MM-DD]
Lee los @perfiles de investigacion/cuentas-competencia.md, baja SOLO la lista de videos
(título y vistas, sin descargar videos) y escribe investigacion/virales-<fecha>.md.
Los temas ya usados se anotan en investigacion/temas-usados.txt (un id de video por línea).
"""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
POR_PERFIL = 30


def perfiles():
    texto = (RAIZ / "investigacion/cuentas-competencia.md").read_text(encoding="utf-8")
    vistos = []
    for h in re.findall(r"tiktok\.com/@([\w.]+)", texto):
        if h not in vistos:
            vistos.append(h)
    return vistos


def videos(handle):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "--playlist-end", str(POR_PERFIL), "-J",
                        f"https://www.tiktok.com/@{handle}"], capture_output=True, text=True, timeout=240)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return json.loads(r.stdout).get("entries", [])


def main():
    fecha = sys.argv[1] if len(sys.argv) > 1 else dt.date.today().isoformat()
    usados_f = RAIZ / "investigacion/temas-usados.txt"
    usados = set(usados_f.read_text().split()) if usados_f.exists() else set()
    filas, fallos = [], []
    for h in perfiles():
        es = videos(h)
        if es is None:
            fallos.append(h)
            continue
        vistas = [e.get("view_count") or 0 for e in es]
        mediana = sorted(vistas)[len(vistas) // 2] if vistas else 0
        for e in es:
            v = e.get("view_count") or 0
            filas.append({"perfil": h, "id": str(e.get("id")), "vistas": v,
                          "x_mediana": round(v / mediana, 1) if mediana else 0,
                          "titulo": (e.get("title") or e.get("description") or "").replace("\n", " ")[:140],
                          "url": e.get("url") or f"https://www.tiktok.com/@{h}/video/{e.get('id')}"})
    nuevos = [f for f in filas if f["id"] not in usados]
    # viral = muchas vistas Y muy por encima de lo normal de su propio perfil
    nuevos.sort(key=lambda f: (f["x_mediana"] >= 2, f["vistas"]), reverse=True)
    sal = RAIZ / f"investigacion/virales-{fecha}.md"
    with open(sal, "w", encoding="utf-8") as o:
        o.write(f"# Videos virales de la competencia — {fecha}\n\n")
        o.write("Solo títulos y vistas (no se descargó ningún video). `x mediana` = cuántas veces "
                "supera lo normal de ese perfil.\n\n| # | Perfil | Vistas | x mediana | Tema (título original) | id |\n|---|---|---|---|---|---|\n")
        for i, f in enumerate(nuevos[:25], 1):
            o.write(f"| {i} | @{f['perfil']} | {f['vistas']:,} | {f['x_mediana']} | {f['titulo'].replace('|', '/')} | {f['id']} |\n")
        if fallos:
            o.write(f"\nNo se pudieron leer: {', '.join('@' + h for h in fallos)}\n")
    print(f"{len(filas)} videos revisados en {len(perfiles()) - len(fallos)} perfiles → {sal}")
    for f in nuevos[:12]:
        print(f"{f['vistas']:>10,}  x{f['x_mediana']:<5} @{f['perfil']:<22} {f['id']}  {f['titulo'][:70]}")


if __name__ == "__main__":
    main()
