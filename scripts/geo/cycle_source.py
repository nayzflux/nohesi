"""Cache the full Grand Lyon WFS, including non-validated records for counts.

The map generator is offline. Run this downloader explicitly for a new snapshot.
Licence Ouverte 2.0. https://www.data.gouv.fr/datasets/amenagements-cyclables-de-la-metropole-de-lyon
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import requests

CACHE = Path(os.environ.get("LYON_CYCLES", "F:/lyon-work/cycles"))
FILE = CACHE / "pvoamenagementcyclable.json"
URL = "https://data.grandlyon.com/geoserver/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=metropole-de-lyon:pvo_patrimoine_voirie.pvoamenagementcyclable&outputFormat=application/json&srsName=EPSG:2154"


def verify(data):
    features = data["features"]
    if not data["crs"]["properties"]["name"].endswith("::2154"):
        raise ValueError("Unexpected projection for cycling facilities")
    if not len(features) == int(data["numberMatched"]) == len(
            {f["properties"]["gid"] for f in features}) or not features:
        raise ValueError("Incomplete or duplicated WFS snapshot")
    for f in features:
        p = f["properties"]
        if not {"validite", "typeamenagement", "nom", "positionnement"} <= p.keys():
            raise ValueError("Unexpected cycle WFS schema")
    return data


def fetch(refresh=False):
    if not FILE.exists() or refresh:
        r = requests.get(URL, timeout=100)
        r.raise_for_status()
        verify(json.loads(r.content))
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.replace(FILE)
    blob = FILE.read_bytes()
    data = verify(json.loads(blob))
    print(FILE, data["timeStamp"], len(data["features"]), "records",
          len(blob), "bytes", hashlib.sha256(blob).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    fetch(parser.parse_args().refresh)
