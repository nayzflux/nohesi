#!/usr/bin/env python3
"""Actualisation manuelle de Cache/direct/instantane.json. Sans --fetch, aucune connexion."""
from __future__ import annotations

import argparse
import csv
import getpass
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode
from xml.etree import ElementTree

import requests
from pyproj.exceptions import ProjError
from shapely.errors import GEOSException

import flux


ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "Donnees" / "direct"
OUTPUT = ROOT / "Cache" / "direct" / "instantane.json"
HYDRO = "https://hubeau.eaufrance.fr/api/v2/hydrometrie/"
DIR = "https://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/"
LYON = "https://data.grandlyon.com/"
CITY = "Métropole de Lyon"
HYDRO_CREDIT = "© VIGICRUES, Hub’Eau, Eaufrance"
DIR_CREDIT = "Bison Futé, DIR, ministère chargé des Transports"
OPEN = "Licence Ouverte"
MOBILITY = "Licence Mobilités"
CACHE_VERSION = 1


@dataclass(frozen=True)
class Feed:
    url: str
    parse: Callable
    cooldown: int
    ttl: int | None
    credit: str
    rights: str = OPEN
    limit_mib: int = 4


def feature(code, layer, cooldown, ttl=None, restricted=False):
    params = dict(service="WFS", version="2.0.0", request="GetFeature",
                  typeNames="metropole-de-lyon:" + layer, outputFormat="application/json",
                  srsName="EPSG:2154", count=12000)
    return Feed(LYON + "geoserver/metropole-de-lyon/ows?" + urlencode(params),
                partial(flux.wfs, code=code), cooldown, ttl,
                CITY + (" et JCDecaux" if code == "bikes" else ""),
                MOBILITY if restricted else OPEN, limit_mib=20)


PVO = "pvo_patrimoine_voirie."
FEEDS = {
    "metar": Feed("https://aviationweather.gov/api/data/metar?ids=LFLY,LFLL&format=json",
                  flux.metar, 600, 4500, "NOAA Aviation Weather Center, METAR LFLY et LFLL",
                  "NOAA et producteurs des stations, redistribution à vérifier", 1),
    "gauge": Feed(HYDRO + "referentiel/stations?code_station=" + flux.STATION,
                  flux.gauge, 86400, None, HYDRO_CREDIT),
    "hubeau": Feed(HYDRO + "observations_tr?code_entite=" + flux.STATION + "&grandeur_hydro=H&size=3&sort=desc",
                   partial(flux.water, hub=True), 600, 5400, HYDRO_CREDIT),
    "vigicrues": Feed("https://www.vigicrues.gouv.fr/services/observations.json/index.php?CdStationHydro="
                      + flux.STATION + "&GrdSerie=H&FormatDate=iso", partial(flux.water, hub=False),
                      600, 5400, "© VIGICRUES"),
    "rhone_discharge": Feed(HYDRO + "observations_tr?code_entite=V300002002&grandeur_hydro=Q&size=3&sort=desc",
                             partial(flux.water_point, station="V300002002", quantity="Q",
                                     name="Le Rhône à Lyon - Perrache-CNR"), 1200, 9000, HYDRO_CREDIT),
    "saone": Feed(HYDRO + "observations_tr?code_entite=U472002001&grandeur_hydro=H&size=3&sort=desc",
                  partial(flux.water_point, station="U472002001", quantity="H",
                          name="La Saône à Lyon [Pont La Feuillée]"), 600, 5400, HYDRO_CREDIT),
    "bikes": feature("bikes", "jcd_jcdecaux.jcdvelov", 120, 900),
    "works": feature("works", PVO + "pvochantierperturbant", 3600),
    "lpa": Feed("https://download.data.grandlyon.com/files/rdata/lpa_mobilite.donnees/parking_temps_reel.json",
                flux.lpa, 120, 600, "Lyon Parc Auto et Métropole de Lyon"),
    "parking": feature("parking", PVO + "pvoparking", 86400),
    "traffic_reference": feature("traffic_reference", PVO + "pvocomptagecriter", 86400),
    "reference": Feed(DIR + "QTV-DIR/refDir.csv", flux.reference, 86400, None, DIR_CREDIT),
    "qtv": Feed(DIR + "QTV-DIR/qtvDir.xml", partial(flux.measurements, mode="qtv"), 360, 1200, DIR_CREDIT, limit_mib=8),
    "condition": Feed(DIR + "TRAFICOLOR-DIR/TraficLyon/", partial(flux.measurements, mode="condition"),
                      120, 900, DIR_CREDIT),
    "events": Feed(DIR + "Evenementiel-DIR/grt/RRN/content.xml", flux.road_events, 300, 1800, DIR_CREDIT, limit_mib=20),
    "criter": feature("criter", PVO + "pvotrafic", 120, 300, True),
    "local_events": feature("local_events", PVO + "pvoevenement", 180, 600, True),
    "local_parking": feature("local_parking", "parkings-de-la-metropole-de-lyon-disponibilites-temps-reel-v2", 180, 600, True),
    "tcl": Feed(LYON + "siri-lite/2.0/vehicle-monitoring.json", flux.tcl, 60, 180,
                "SYTRAL Mobilités et Métropole de Lyon", MOBILITY, 24),
}


def serialize(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, prefix=".direct-", suffix=".tmp") as dst:
        tmp = Path(dst.name)
        dst.write(content)
        dst.flush()
        os.fsync(dst.fileno())
    try:
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def write_cache(path, obj):
    digest = hashlib.sha256(serialize(obj)).hexdigest()
    atomic(path, serialize(dict(cache_version=CACHE_VERSION, digest=digest, data=obj)))


def read_cache(path, name):
    if not path.is_file():
        return None
    obj = json.loads(path.read_bytes())
    flux.require(obj["cache_version"] == CACHE_VERSION, "version du cache")
    payload = obj["data"]
    flux.require(hashlib.sha256(serialize(payload)).hexdigest() == obj["digest"], "intégrité du cache")
    if name == "parking" and payload.get("rows"):
        flux.require("operator_id" in payload["rows"][0], "version du cache")
    flux.require(payload["name"] == name and isinstance(payload["rows"], list) and
                 flux.stamp(payload["fetched_unix"]), "cache incohérent")
    return payload


def download(url, limit_mib, auth=None):
    if auth is not None:
        flux.require(url.startswith(LYON), "hôte non autorisé")
    budget = limit_mib * 1024 * 1024
    start = time.monotonic()
    with requests.Session() as session:
        # Pas de lecture implicite de .netrc. Pas de redirection HTTP avec identifiants.
        session.trust_env = False
        session.headers.update({"User-Agent": "LyonDrivingData/1.0 (manual local development)"})
        with session.get(url, timeout=(5, 15), stream=True, auth=auth, allow_redirects=False) as response:
            if response.status_code != 200 and not (response.status_code == 206 and url.startswith(HYDRO)):
                raise requests.HTTPError(response=response)
            content = bytearray()
            for chunk in response.iter_content(65536):
                flux.require(len(content) + len(chunk) <= budget, "réponse trop volumineuse")
                if time.monotonic() - start > 35:
                    raise requests.Timeout()
                content.extend(chunk)
    flux.require(content, "réponse vide")
    return bytes(content)


def acquire(key, feed, auth):
    url = feed.url
    if key == "condition":
        links = re.findall(rb'href="(TraficLyon_DataTRT_[0-9]{8}_[0-9]{6}[.]xml)"', download(url, 1))
        flux.require(links, "liste TraficLyon vide")
        url += max(links).decode("ascii")
    content = download(url, feed.limit_mib, auth if feed.rights == MOBILITY else None)
    normalized = feed.parse(content)
    return dict(name=key, fetched_unix=int(time.time()), raw_sha256=hashlib.sha256(content).hexdigest(),
                url=url, bytes=len(content), **normalized)


def failure(err):
    if isinstance(err, requests.HTTPError) and err.response is not None:
        return "HTTP_" + str(err.response.status_code)
    if type(err) is ValueError and str(err) in ("cache incohérent", "intégrité du cache", "version du cache",
                                                "réponse trop volumineuse", "projection WFS inattendue", "WFS tronqué"):
        return str(err)
    # Ni corps de réponse, ni URL ni identifiants dans les journaux.
    return type(err).__name__


def update(key, feed, fetch, mobility, auth, cache):
    status = dict(url=feed.url, credit=feed.credit, license=feed.rights, ttl_seconds=feed.ttl,
                  min_interval_seconds=feed.cooldown, fetched_unix=None, fetched_utc=None, count=0)
    if feed.rights == MOBILITY and not mobility:
        return None, dict(status, state="requires_authorization")
    path = cache / (key + ".json")
    stop = cache / (key + ".next")
    now = int(time.time())
    source = None
    try:
        source = read_cache(path, key)
    except (ValueError, KeyError, TypeError, OSError):
        status["cache_error"] = True
    next_allowed = 0
    if stop.is_file():
        try:
            next_allowed = int(stop.read_text("ascii"))
        except (ValueError, OSError):
            pass
    if source and source["fetched_unix"] > now + 60:
        source = None
        status["cache_error"] = True
    if source:
        next_allowed = max(source["fetched_unix"] + feed.cooldown, next_allowed)
    state = "offline" if source else "missing"
    if fetch and now < next_allowed:
        state = "cooldown" if source else "retry_later"
    elif fetch:
        try:
            # Persister la limite avant le premier appel, y compris si le serveur échoue.
            next_allowed = now + min(feed.cooldown, 300)
            atomic(stop, str(next_allowed).encode("ascii"))
            incoming = acquire(key, feed, auth)
            if source and source.get("published_unix") and incoming.get("published_unix"):
                flux.require(incoming["published_unix"] >= source["published_unix"], "bulletin plus ancien")
            write_cache(path, incoming)
            source = incoming
            next_allowed = source["fetched_unix"] + feed.cooldown
            state = "downloaded"
        except (requests.RequestException, OSError, ValueError, TypeError, KeyError, IndexError,
                AttributeError, ElementTree.ParseError, OverflowError, csv.Error, ProjError, GEOSException) as err:
            status["error"] = failure(err)
            state = "fallback" if source else "unavailable"
            if isinstance(err, requests.HTTPError) and err.response is not None:
                retry = err.response.headers.get("Retry-After", "")
                if err.response.status_code == 429 or retry.isdigit():
                    next_allowed = now + max(900, int(retry) if retry.isdigit() else 0)
                    atomic(stop, str(next_allowed).encode("ascii"))
    status.update(state=state, next_fetch_unix=next_allowed or None)
    if source is not None:
        status.update(url=source["url"], fetched_unix=source["fetched_unix"], fetched_utc=flux.iso(source["fetched_unix"]),
                      count=len(source["rows"]), bytes=source["bytes"], raw_sha256=source["raw_sha256"],
                      published_utc=flux.iso(source.get("published_unix")))
    return source, status


def run(fetch=False, mobility=False, auth=None, bbox=flux.LOCAL, cache=CACHE, output=OUTPUT, verbose=True):
    available = {}
    sources = {}
    for key, feed in FEEDS.items():
        data, status = update(key, feed, fetch, mobility, auth, cache)
        if data is not None:
            available[key] = data
        sources[key] = status
        if verbose:
            print(f"{key:18} {status['state']:24} {status['count']:5d} {status.get('error', '')}", flush=True)
    out = flux.compose(available, sources, int(time.time()), bbox)
    if output is not None and available:
        atomic(output, serialize(out) + b"\n")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="consulter chaque flux au plus une fois selon sa cadence")
    mode.add_argument("--offline", action="store_true", help="recalculer les expirations sans accès réseau (défaut)")
    area = parser.add_mutually_exclusive_group()
    area.add_argument("--bbox", nargs=4, type=int, metavar=("E0", "N0", "E1", "N1"), help="emprise EPSG:2154 en mètres")
    area.add_argument("--ville", action="store_true", help="étendre la sortie locale à Lyon et son agglomération")
    parser.add_argument("--mobilites", action="store_true", help="inclure les flux sous licence Mobilités, compte requis")
    opts = parser.parse_args()
    bbox = opts.bbox or (flux.METRO if opts.ville else flux.LOCAL)
    if not (bbox[0] < bbox[2] and bbox[1] < bbox[3] and flux.inside(*bbox[:2]) and flux.inside(*bbox[2:])):
        parser.error("emprise lyonnaise EPSG:2154 attendue")
    auth = None
    if opts.mobilites and opts.fetch:
        if not sys.stdin.isatty():
            parser.error("la saisie du compte Mobilités exige un terminal interactif")
        user = input("Compte data.grandlyon.com > ").strip()
        password = getpass.getpass("Mot de passe, saisie masquée > ")
        if not user or not password or ":" in user:
            parser.error("compte manquant ou invalide")
        auth = (user, password)
    out = run(opts.fetch, opts.mobilites, auth, bbox)
    if not any(src["fetched_unix"] for src in out["sources"].values()):
        print("Aucune donnée exploitable, instantané antérieur conservé.", file=sys.stderr)
        return 2
    print(f"{out['generated_utc']}  {OUTPUT}")
    for key in ("weather", "river"):
        item = out[key]
        print(key, item["id"] if item else "-", item["observed_utc"] if item else "-", "fresh" if item and item["fresh"] else "-")
    for key in ("bikes", "works", "parking", "traffic_reference", "traffic", "events", "transit", "regional_traffic"):
        print(key, len(out[key]), "fresh", sum(r["fresh"] for r in out[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
