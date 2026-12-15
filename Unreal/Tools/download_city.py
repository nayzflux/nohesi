"""Fetch the original CC0 Poly Haven sources for the editor import."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1] / 'Saved' / 'Source'
root.mkdir(parents=True, exist_ok=True)
models = ['metal_trash_can', 'painted_wooden_bench', 'fire_hydrant', 'street_lamp_01']
surfaces = ['asphalt_02', 'rectangular_paving', 'grass_ground', 'rusty_painted_metal']


def download(url, path, checksum=None):
    if path.exists() and (not checksum or md5(path.read_bytes()).hexdigest() == checksum):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['curl.exe', '-fsSL', '--retry', '3', '-A', 'RhoneRush/1.0', url, '-o', str(path)], check=True)
    if checksum and md5(path.read_bytes()).hexdigest() != checksum:
        raise ValueError(f'Checksum failed for {path.name}')


def fetch(name):
    meta = root / (name + '.json')
    download('https://api.polyhaven.com/files/' + name, meta)
    files = json.loads(meta.read_bytes())
    if name in models:
        main = files['gltf']['1k']['gltf']
        parts = {name + '.gltf': main, **main['include']}
    else:
        size = '2k' if name == 'asphalt_02' else '1k'
        parts = {name + '_' + kind + '.jpg': files[kind][size]['jpg']
                 for kind in ('Diffuse', 'nor_dx', 'arm')}
    for part, file in parts.items():
        path = (root / name / part).resolve()
        if not path.is_relative_to(root / name) or not file['url'].startswith('https://dl.polyhaven.org/'):
            raise ValueError(part)
        download(file['url'], path, file['md5'])
    print(name, 'verified')


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(fetch, models + surfaces))
