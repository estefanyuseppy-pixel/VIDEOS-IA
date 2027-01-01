"""Sube videos al sitio público de Netlify sin borrar los que ya están.
Uso: python3 scripts/netlify_subir.py archivo1.mp4 [archivo2.mp4 ...]
Quedan en https://video-viral-ia-giuseppe.netlify.app/v/<nombre>.mp4
La clave la pone el proxy (Network secret de api.netlify.com); aquí va un valor de relleno."""
import hashlib, json, os, subprocess, sys
SITE = '73ae6359-898c-4e95-af94-08b91c5e1934'
API = 'https://api.netlify.com/api/v1'
BASE = 'https://video-viral-ia-giuseppe.netlify.app'
def curl(*a):
    return subprocess.run(['curl', '-s', '-H', 'Authorization: Bearer relleno', *a], capture_output=True, text=True).stdout
actuales = {f['path']: f['sha'] for f in json.loads(curl(f'{API}/sites/{SITE}/files'))}
nuevos = {}
for p in sys.argv[1:]:
    nuevos['/v/' + os.path.basename(p)] = p
files = dict(actuales)
for ruta, p in nuevos.items():
    files[ruta] = hashlib.sha1(open(p, 'rb').read()).hexdigest()
d = json.loads(curl('-H', 'Content-Type: application/json', '-d', json.dumps({'files': files}), f'{API}/sites/{SITE}/deploys'))
dep, req = d['id'], set(d.get('required', []))
for ruta, p in nuevos.items():
    if files[ruta] in req:
        curl('-X', 'PUT', '-H', 'Content-Type: application/octet-stream', '--data-binary', '@' + p, f'{API}/deploys/{dep}/files{ruta}')
import time
for _ in range(30):
    st = json.loads(curl(f'{API}/deploys/{dep}')).get('state')
    if st in ('ready', 'error'): break
    time.sleep(3)
print('estado:', st)
for ruta in nuevos: print(BASE + ruta)
