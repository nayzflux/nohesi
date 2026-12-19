#!/usr/bin/env python3
"""Mesures différées du pont de la Guillotière. Base indépendante, ODbL 1.0."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median
from urllib.parse import urlencode

import requests
from pyproj.exceptions import ProjError

import actualiser as io
import flux

SITE = "300022560"
KEY = "comptages-odbl"
CACHE = io.CACHE / (KEY + ".json")
RETRY = io.CACHE / (KEY + ".next")
OUTPUT = io.OUTPUT.with_name(KEY + ".json")
DAYS = 14
INTERVAL = 21600
BASE = io.LYON + "fr/datapusher/ws/"
LAYER = io.PVO + "pvocomptage"
CREDIT = "Métropole de Lyon, sites, canaux et mesures de comptage"
LICENSE = "https://opendatacommons.org/licenses/odbl/1-0/"


def midnight(day):
    return int(datetime.combine(day, datetime.min.time(), tzinfo=flux.PARIS).timestamp())


def fetch(now):
    sources = []
    end = datetime.fromtimestamp(now, flux.PARIS).date()
    start = end - timedelta(days=DAYS)
    first, last = midnight(start), midnight(end)

    def get(label, base, params, limit=1):
        url = base + "?" + urlencode(params)
        body = io.download(url, limit)
        sources.append(dict(type=label, url=url, raw_sha256=hashlib.sha256(body).hexdigest(),
                            bytes=len(body), fetched_utc=flux.iso(int(time.time()))))
        result = json.loads(body)
        flux.require(not result.get("next"), "réponse paginée")
        return result

    # Les trois jeux de la Métropole restent réunis dans chaque export.
    sites = get("site", io.LYON + "geoserver/metropole-de-lyon/ows",
                dict(service="WFS", version="2.0.0", request="GetFeature",
                     typeNames="metropole-de-lyon:" + LAYER + "site", outputFormat="application/json",
                     count=512, srsName="EPSG:2154", bbox=",".join(map(str, flux.LOCAL)) + ",EPSG:2154"))
    matches = [f for f in sites["features"] if str(f["properties"]["site_id"]) == SITE]
    flux.require(len(matches) == 1, "site de comptage absent ou ambigu")
    p = matches[0]["properties"]
    e, n = matches[0]["geometry"]["coordinates"][:2]
    projected_e, projected_n = flux.project(p["xlong"], p["ylat"])
    flux.require(flux.inside(e, n, flux.LOCAL) and abs(e - projected_e) < 1 and abs(n - projected_n) < 1, "projection du site")
    site = dict(site_id=SITE, e=round(e, 3), n=round(n, 3), name=p["site_name"], insee=p["fr_insee_code"])
    channels = get("channel", BASE + "rdata/" + LAYER + "channel/all.json",
                   dict(site_id__eq=SITE, maxfeatures=200))
    index = {}
    for c in channels["values"]:
        flux.require(c["site_id"] == SITE, "canal hors site")
        if c.get("time_step") != 900 or (flux.stamp(c.get("last_updated_at")) or 0) < first:
            continue
        key = str(c["channel_id"])
        flux.require(key.isdigit() and key not in index, "identifiant de canal")
        index[key] = {k: c.get(k) for k in (
            "site_id", "channel_id", "time_step", "mobility_type", "provider_direction_name",
            "provider_direction_code", "direction", "counter_type", "publication_transmission_type",
            "data_provider_name", "started_at", "ended_at", "last_updated_at")}
    flux.require(0 < len(index) <= 36, "canaux absents ou budget dépassé")
    keys = sorted(index)
    cells = defaultdict(dict)
    rejected = 0
    duplicates = 0
    for i in range(0, len(keys), 6):
        group = keys[i:i + 6]
        data = get("measure", BASE + "timeseries/" + LAYER + "measure/all.json",
                   dict(start_datetime__gte=start.isoformat(), start_datetime__lt=end.isoformat(),
                        channel_id__in=",".join(group), maxfeatures=9500), 3)
        flux.require(len(data["values"]) == data["nb_results"] < 9500, "lot incomplet")
        for record in data["values"]:
            key = record["channel_id"]
            flux.require(key in group, "mesure hors canal")
            a, b = flux.stamp(record["start_datetime"]), flux.stamp(record["end_datetime"])
            count = flux.num(record.get("count"), 0)
            if not (a and b and first <= a < b <= last and b - a == 900 and a % 900 == 0
                    and count is not None and count.is_integer()):
                rejected += 1
                continue
            if a in cells[key]:
                duplicates += 1
                if cells[key][a] != count:
                    cells[key][a] = None  # conflit non résolu, aucune valeur imputée
            else:
                cells[key][a] = int(count)
    rows = []
    for key in keys:
        samples = [[a, n] for a, n in sorted(cells[key].items()) if n is not None]
        if not samples:
            continue
        rows.append(dict(channel=index[key], samples=samples))
    flux.require(rows, "aucune donnée exploitable")
    return dict(name=KEY, fetched_unix=int(time.time()), site=site, sources=sources,
                start_local=start.isoformat(), end_local_exclusive=end.isoformat(),
                first_unix=first, last_unix=last, discarded=rejected, duplicates=duplicates, rows=rows)


def compose(pack, state, now):
    rows = []
    newest = None
    expected = (pack["last_unix"] - pack["first_unix"]) // 900
    for series in pack["rows"]:
        channel, samples = series["channel"], series["samples"]
        profile = defaultdict(list)
        daily = defaultdict(list)
        for start, n in samples:
            local = datetime.fromtimestamp(start, flux.PARIS)
            daily[local.date()].append(n)
            profile[(local.isoweekday(), local.strftime("%H:%M"))].append(n)
        daily_counts = []
        for day, values in sorted(daily.items()):
            # Les changements d'heure valent 92 ou 100 pas, selon la date.
            theoretical = (midnight(day + timedelta(days=1)) - midnight(day)) // 900
            daily_counts.append(dict(date=day.isoformat(), actual_slots=len(values), expected_slots=theoretical,
                                     total_if_complete=sum(values) if len(values) == theoretical else None))
        latest = samples[-1][0] + 900
        newest = max(newest or latest, latest)
        rows.append(dict(channel=channel, actual_slots=len(samples), expected_slots=expected,
                         latest_utc=flux.iso(latest), samples=samples, days=daily_counts,
                         median_by_local_quarter=[[k[0], k[1], median(v), len(v)] for k, v in sorted(profile.items())]))
    return dict(schema="lyon.comptages.v1", crs="EPSG:2154", timezone="Europe/Paris",
                license="ODbL-1.0", license_url=LICENSE, credit=CREDIT, state=state,
                generated_utc=flux.iso(now), fetched_utc=flux.iso(pack["fetched_unix"]),
                latest_interval_end_utc=flux.iso(newest), fresh=False, kind="historic",
                site=pack["site"], sources=pack["sources"], start_local=pack["start_local"],
                end_local_exclusive=pack["end_local_exclusive"], discarded=pack["discarded"],
                duplicates=pack["duplicates"], sample_columns=["start_unix", "count"],
                profile_columns=["iso_weekday", "local_hhmm", "median_count", "n"], series=rows)


def run(online=False):
    now = int(time.time())
    try:
        pack = io.read_cache(CACHE, KEY)
    except (ValueError, KeyError, TypeError, OSError):
        pack = None
    state = "offline"
    if online:
        cooldown = pack["fetched_unix"] + INTERVAL if pack else 0
        if RETRY.exists():
            cooldown = max(cooldown, int(RETRY.read_text("ascii")))
        if now >= cooldown:
            io.atomic(RETRY, str(now + 600).encode("ascii"))
            try:
                next_pack = fetch(now)
                io.write_cache(CACHE, next_pack)
                pack, state = next_pack, "downloaded"
            except (requests.RequestException, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ProjError) as err:
                state = "fallback"
                print("Comptages, récupération impossible", io.failure(err), file=sys.stderr)
        else:
            state = "cooldown"
    if not pack:
        print("Aucune série complète en cache. Export précédent conservé.", file=sys.stderr)
        return 2
    data = compose(pack, state, int(time.time()))
    io.atomic(OUTPUT, io.serialize(data) + b"\n")
    print(state, SITE, len(data["series"]), "canaux,", sum(x["actual_slots"] for x in data["series"]),
          "mesures, dernière fin de créneau", data["latest_interval_end_utc"])
    print(OUTPUT)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="consulter les quarts d’heure publiés au pont")
    raise SystemExit(run(parser.parse_args().fetch))
