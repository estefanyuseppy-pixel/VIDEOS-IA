"""Voz en off: ElevenLabs (si hay clave en el entorno) o voz gratuita de prueba (edge-tts).

Devuelve, por cada frase, el archivo de audio y los tiempos de cada palabra
(para sincronizar subtítulos y escenas).

ElevenLabs: la clave se guarda como "network secret" del entorno para el host
api.elevenlabs.io (encabezado xi-api-key); el proxy la agrega solo. Para usarla:
    VOZ_MOTOR=elevenlabs  y en el guion "voz_elevenlabs": "<voice_id>"
"""
import asyncio
import base64
import json
import os
import subprocess
import urllib.request

import certifi

_CA_PROXY = "/root/.ccr/ca-bundle.crt"
if os.path.exists(_CA_PROXY):
    certifi.where = lambda: _CA_PROXY

import edge_tts  # noqa: E402
import edge_tts.communicate  # noqa: E402

edge_tts.communicate.certifi = certifi
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
PUNTUACION = ",.:;?!…\"¿¡"


def duracion(archivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(archivo)], capture_output=True, text=True)
    return float(r.stdout.strip())


async def _edge(texto, voz, velocidad, salida):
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


def _elevenlabs(texto, voice_id, salida, ajustes):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128"
    cuerpo = {"text": texto, "model_id": ajustes.get("modelo", "eleven_multilingual_v2"),
              "voice_settings": {"stability": ajustes.get("estabilidad", 0.4),
                                 "similarity_boost": 0.8, "style": ajustes.get("estilo", 0.35),
                                 "use_speaker_boost": True}}
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          # valor ficticio: el proxy pone la clave real
                                          "xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "proxy")})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    with open(salida, "wb") as f:
        f.write(base64.b64decode(data["audio_base64"]))
    al = data["alignment"]
    palabras, actual, ini, fin = [], "", None, 0.0
    for ch, a, b in zip(al["characters"], al["character_start_times_seconds"],
                        al["character_end_times_seconds"]):
        if ch.isspace():
            if actual:
                palabras.append({"texto": actual, "ini": ini, "fin": fin})
            actual, ini = "", None
            continue
        if ch in PUNTUACION:
            continue
        if ini is None:
            ini = a
        actual += ch
        fin = b
    if actual:
        palabras.append({"texto": actual, "ini": ini, "fin": fin})
    return palabras


def marcar_cortes(frase, pals):
    """Marca la palabra tras la cual hay puntuación (para cortar subtítulos ahí)."""
    cursor = 0
    for j, p in enumerate(pals):
        k = frase.find(p["texto"], cursor)
        if k >= 0:
            cursor = k + len(p["texto"])
        sig = frase[cursor:cursor + 2].strip()[:1]
        p["corte"] = j == len(pals) - 1 or (sig != "" and sig in PUNTUACION)
    return pals


def generar(frase, g, salida):
    motor = os.environ.get("VOZ_MOTOR", "edge")
    if motor == "elevenlabs":
        pals = _elevenlabs(frase, g["voz_elevenlabs"], salida, g.get("ajustes_elevenlabs", {}))
    else:
        pals = asyncio.run(_edge(frase, g["voz"], g.get("velocidad", "+0%"), salida))
    return marcar_cortes(frase, pals), duracion(salida)
