"""Licensed ambientCG masters for Lyon. Offline by default. See Documentation/matieres.md."""
from pathlib import Path
import argparse
import hashlib
import json
import random
import time
import zipfile
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Donnees" / "matieres"
CACHE = ROOT / "Cache" / "matieres"
MANIFEST = Path(__file__).with_name("sources.json")
API = "https://ambientcg.com/api/v3/assets"
LICENSE = "https://docs.ambientcg.com/license/"
CHOICES = {
 "asphalt": "Asphalt033", "concrete": "Concrete040", "stone": "Tiles143", "metal": "Metal052C",
 "brick": "Bricks092", "wood": "Wood092", "roof": "RoofingTiles014B", "bark": "Bark016",
 "grass": "Grass004", "earth": "Ground106",
}
EXTRA = {"paving": "PavingStones151", "smoothroad": "Asphalt020L", "planebark":"Bark009", "ardoise":"RoofingTiles003"}
HD = {"asphalt4k":"Asphalt033", "smoothroad4k":"Asphalt020L", "ardoise4k":"RoofingTiles003"}
CAP = 1_820_000_000

def write(path, data):
    part = path.with_suffix(path.suffix+".part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    part.replace(path)

def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()

def validate(file, desc):
    if file.stat().st_size != desc["bytes"]:
        raise ValueError(f"Taille incorrecte {file}")
    checksum = sha(file)
    if desc.get("sha256") and desc["sha256"] != checksum:
        raise ValueError(f"Empreinte inattendue {file}")
    if not desc.get("sha256"):
        with zipfile.ZipFile(file) as z:
            if z.testzip() is not None:
                raise ValueError(f"ZIP corrompu {file}")
            for name in ("Color","NormalDX","Roughness"):
                if not any(n.endswith("_"+name+".png") for n in z.namelist()):
                    raise ValueError(f"{name} manque {file}")
    return checksum

def descriptor(asset, res):
    file = next(f for f in asset["downloads"] if f["attributes"] == res+"-PNG" and f["extension"]=="zip")
    item = asset["id"]
    result = {
        "id": item, "source": f"https://ambientcg.com/view?id={item}",
        "url":file["url"], "bytes":file["size"], "resolution":res,
        "width_cm":asset["dimensions"]["width"], "height_cm":asset["dimensions"]["height"],
        "technique":asset["technique"], "tags":asset["tags"],
        "license":"CC0-1.0", "license_source":LICENSE
    }
    return result

def get(session, desc, dest):
    expected = f"https://ambientcg.com/get?file={dest.name}"
    if desc["url"] != expected:
        raise ValueError(f"Source différente de {expected}")
    used = sum(p.stat().st_size for p in SOURCE.glob('*.zip'))
    if used+desc["bytes"] > CAP:
        raise ValueError(f"Limite d'archives {CAP} octets")
    part = dest.with_suffix(".zip.part")
    for attempt in range(3):
        try:
            with session.get(desc["url"],stream=True,timeout=(15,100)) as response:
                if response.status_code==429:
                    raise RuntimeError(f"Débit limité. Reprendre plus tard, Retry-After {response.headers.get('Retry-After')}")
                response.raise_for_status()
                host = urlparse(response.url)
                if host.scheme != "https" or host.hostname not in ("acg-download.struffelproductions.com","ambientcg.com"):
                    raise ValueError("Origine inconnue")
                with part.open('wb') as out:
                    for chunk in response.iter_content(262144):
                        if out.tell()+len(chunk) > desc["bytes"]:
                            raise ValueError("Volume inattendu")
                        out.write(chunk)
            if part.stat().st_size < desc["bytes"]:
                raise requests.exceptions.ChunkedEncodingError("Téléchargement incomplet")
            checksum=validate(part,desc)
            part.replace(dest)
            return checksum
        except (requests.Timeout,requests.ConnectionError,requests.exceptions.ChunkedEncodingError,requests.HTTPError) as exc:
            if attempt==2 or (exc.response is not None and exc.response.status_code<500):
                raise
            time.sleep(3*(2**attempt)+random.random())
    raise RuntimeError(dest)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Autorise le téléchargement des seuls fichiers absents.")
    parser.add_argument("--extras",action="store_true")
    parser.add_argument("--hd",action="store_true")
    args=parser.parse_args()
    SOURCE.mkdir(parents=True,exist_ok=True)
    ids = {**CHOICES,**(EXTRA if args.extras else {}),**(HD if args.hd else {})}
    manifest = json.loads(MANIFEST.read_bytes()) if MANIFEST.is_file() else {}
    session = requests.Session()
    session.headers["User-Agent"]="LyonPBR/1.0 (manual local archive; ambientCG CC0)"
    if any(n not in manifest for n in ids):
        if not args.fetch:
            raise SystemExit("Index incomplet, utiliser --fetch")
        result = session.get(API,params={"id":",".join(sorted(set(ids.values()))),"include":"dimensions,technique,tags,downloads"},timeout=30)
        result.raise_for_status()
        assets = {x["id"]:x for x in result.json()["assets"]}
        for n,i in ids.items():
            if n not in manifest:
                manifest[n] = descriptor(assets[i], "4K" if n.endswith("4k") else "2K")
        write(MANIFEST,manifest)
    failures=[]
    for n,key in ids.items():
        desc = manifest[n]
        if desc['id'] != key: raise ValueError(n)
        dest = SOURCE/(key+"_"+desc["resolution"]+"-PNG.zip")
        try:
            if dest.is_file():
                checksum=validate(dest,desc)
            elif args.fetch:
                time.sleep(0.7)
                print("Téléchargement",n,dest.name,desc['bytes'],flush=True)
                checksum=get(session,desc,dest)
            else:
                raise FileNotFoundError(dest)
            if not desc.get('sha256'):
                desc['sha256']=checksum
                desc["retrieved_utc"]=datetime.fromtimestamp(dest.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
                write(MANIFEST,manifest)
            print("OK",n,checksum[:12],flush=True)
        except Exception as exc:
            failures.append((n,str(exc)))
            print("Échec",n,exc,flush=True)
            if "Débit limité" in str(exc):
                break
    if failures: raise SystemExit(str(failures))
if __name__=="__main__":
    main()
