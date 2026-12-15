"""Fetch the original Poly Haven CC0 assets into a disposable cache."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import urllib.request

cache = Path(__file__).resolve().parents[1] / "Saved" / "Trees"
cache.mkdir(parents=True, exist_ok=True)


def fetch(url):
    headers = {"User-Agent": "NoHesi/1.0 (La Doua environment import)"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=100) as response:
        return response.read()


def download(file):
    target = cache / file["url"].split("/")[-1]
    if not target.exists():
        data = fetch(file["url"])
        if hashlib.md5(data).hexdigest() != file["md5"]:
            raise ValueError(f"Bad checksum on {target.name}")
        target.write_bytes(data)
        print(target.name, len(data), flush=True)


jobs = []
for species in ("tree_small_02", "jacaranda_tree"):
    manifest = cache / f"{species}.json"
    if not manifest.exists():
        manifest.write_bytes(fetch("https://api.polyhaven.com/files/" + species))
    info = json.loads(manifest.read_text())
    model = info["gltf"]["1k"]["gltf"]
    jobs.extend([model, *model["include"].values()])
    jobs.append(info["leaves_alpha"]["1k"]["jpg"])

with concurrent.futures.ThreadPoolExecutor(5) as pool:
    list(pool.map(download, jobs))
