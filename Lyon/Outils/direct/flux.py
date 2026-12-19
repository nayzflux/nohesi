"""Normalisation des flux publics et des connecteurs optionnels de la Métropole.

Les coordonnées Plan sont des mètres Lambert-93. Les horodatages internes sont
des secondes Unix UTC. Une absence de date reste une absence de date.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from pyproj import Transformer
from shapely import box, make_valid, to_geojson
from shapely.geometry import shape

UTC = timezone.utc
PARIS = ZoneInfo("Europe/Paris")
LOCAL = (842350, 6518650, 843650, 6519550)
METRO = (810000, 6480000, 875000, 6550000)
REGION = (780000, 6460000, 910000, 6580000)
STATION = "V300002001"
PROJ = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def num(value, lower=None, upper=None):
    if value is None or isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if not math.isfinite(n) or (lower is not None and n < lower) or (upper is not None and n > upper):
        return None
    return n


def text(value):
    return str(value).strip()[:250] if value is not None else None


def stamp(value):
    """Les dates sans fuseau et les sentinelles DATEX 1970 restent inconnues."""
    try:
        if isinstance(value, str) and not value.isdigit():
            obj = datetime.fromisoformat(value)
            if obj.utcoffset() is None:
                return None
            value = obj.timestamp()
        return int(num(value, 315532800, 4102444800))
    except (ValueError, TypeError, OverflowError):
        return None


def iso(t):
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="seconds").replace("+00:00", "Z") if t else None


def inside(e, n, bbox=REGION):
    return bbox[0] <= e <= bbox[2] and bbox[1] <= n <= bbox[3]


def project(lon, lat):
    return PROJ.transform(float(lon), float(lat), errcheck=True)


def row(key, e, n, observed=None, **data):
    require(inside(e, n), "hors de la région lyonnaise")
    require(key is not None and str(key), "identifiant manquant")
    return dict(id=str(key), e=round(e, 3), n=round(n, 3), observed_unix=stamp(observed), **data)


def dataset(rows, published=None, **details):
    return dict(rows=rows, published_unix=stamp(published), **details)


def metar(body):
    rows = []
    oktas = {"CLR": (0, 0), "SKC": (0, 0), "FEW": (1, 2), "SCT": (3, 4), "BKN": (5, 7), "OVC": (8, 8)}
    for obs in json.loads(body):
        if obs["icaoId"] not in ("LFLY", "LFLL") or not stamp(obs.get("obsTime")):
            continue
        def wind(k):
            knots = num(obs.get(k), 0, 350)
            return round(knots * 1852 / 3600, 2) if knots is not None else None
        cover = obs.get("cover")
        bounds = oktas.get(cover)
        visibility = str(obs.get("visib") or "") if obs.get("visib") != 0 else "0"
        miles = num(visibility.rstrip("+"), 0, 200)
        vis_m = round(1609.344 * miles) if miles is not None else None
        lower_bound = visibility.endswith("+")
        # Lire le groupe visibilité avant toute prévision TEMPO ou BECMG.
        report = re.split(r"\b(?:TEMPO|BECMG|NOSIG|RMK)\b", obs.get("rawOb") or "")[0]
        if re.search(r"\b(?:9999|CAVOK)\b", report):
            vis_m, lower_bound = 10000, True
        wx = obs.get("wxString") or ""
        precip = "none_reported" if not wx else None
        for codes, kind in [(("TS",), "thunder"), (("SN", "SG"), "snow"), (("RA",), "rain"), (("DZ",), "drizzle")]:
            if any(code in wx for code in codes):
                precip = kind
                break
        rows.append(row(obs["icaoId"], *project(obs["lon"], obs["lat"]), obs["obsTime"],
            kind="station", name=text(obs.get("name")), temperature_c=num(obs.get("temp"), -80, 65),
            dewpoint_c=num(obs.get("dewp"), -100, 65), wind_ms=wind("wspd"), gust_ms=wind("wgst"),
            wind_from_deg=num(obs.get("wdir"), 0, 360), pressure_hpa=num(obs.get("altim"), 850, 1100),
            cloud_code=cover, cloud_cover_range_oktas=bounds,
            cloud_cover_pct=round(sum(bounds) * 100 / 16, 2) if bounds else None,
            precipitation=precip, weather_code=wx or None, visibility_m=vis_m,
            visibility_is_lower_bound=lower_bound, automatic=" AUTO " in report))
    require(rows, "METAR sans station utilisable")
    return dataset(rows)


def gauge(body):
    st = json.loads(body)["data"][0]
    require(st["code_station"] == STATION and st["code_projection"] == 26 and
            st["code_systeme_alti_site"] == 3, "repère du Pont Morand à vérifier")
    e, n = st["coordonnee_x_station"], st["coordonnee_y_station"]
    require(math.dist((e, n), project(st["longitude_station"], st["latitude_station"])) < 3,
            "coordonnées de station incohérentes")
    z = num(st["altitude_ref_alti_station"], 150, 180)
    require(z is not None and abs(z - 161.92) < .001, "zéro d'échelle modifié")
    return dataset([row(STATION, e, n, name=st["libelle_station"], gauge_zero_m=z, vertical_crs="IGN69")],
                   st["date_maj_station"])


def water(body, hub):
    candidates = []
    if hub:
        for x in json.loads(body)["data"]:
            if x["code_station"] != STATION or x["grandeur_hydro"] != "H":
                continue
            value = num(x["resultat_obs"], -10000, 30000)
            if value is not None and (t := stamp(x["date_obs"])):
                candidates.append(dict(observed_unix=t, stage_m=value / 1000, quality=x.get("libelle_qualification_obs"),
                                       validation=x.get("libelle_statut"), method=x.get("libelle_methode_obs")))
    else:
        serie = json.loads(body)["Serie"]
        require(serie["CdStationHydro"] == STATION and serie["GrdSerie"] == "H", "série Vigicrues inattendue")
        for x in serie["ObssHydro"]:
            value = num(x["ResObsHydro"], -10, 30)
            if value is not None and (t := stamp(x["DtObsHydro"])):
                candidates.append(dict(observed_unix=t, stage_m=value, quality=None, validation=None, method=None))
    require(candidates, "aucune hauteur valide")
    return dataset(sorted(candidates, key=lambda x: -x["observed_unix"])[:3])


def water_point(body, station, quantity, name):
    """Stations où l'on ne dispose pas d'un zéro altimétrique vérifié."""
    rows = []
    for x in json.loads(body)["data"]:
        if x["code_station"] != station or x["grandeur_hydro"] != quantity:
            continue
        value = num(x["resultat_obs"], 0, 30_000_000) if quantity == "Q" else num(x["resultat_obs"], -10000, 30000)
        if value is None or not stamp(x.get("date_obs")):
            continue
        rows.append(row(station, *project(x["longitude"], x["latitude"]), x["date_obs"],
                        name=name, kind="station", validation=x.get("libelle_statut"),
                        quality=x.get("libelle_qualification_obs"), method=x.get("libelle_methode_obs"),
                        stage_m=value / 1000 if quantity == "H" else None,
                        discharge_m3s=value / 1000 if quantity == "Q" else None, elevation_m=None,
                        gauge_zero_m=None, vertical_datum="conflicting_references" if quantity == "H" else None))
    require(rows, "mesure complémentaire absente")
    return dataset(sorted(rows, key=lambda x: -x["observed_unix"])[:3])


def compact_geometry(g):
    def rounded(a):
        if isinstance(a, list):
            return [rounded(v) for v in a]
        return round(float(a), 3)
    result = json.loads(to_geojson(g))
    if "coordinates" in result:
        result["coordinates"] = rounded(result["coordinates"])
    return result


def wfs(body, code):
    payload = json.loads(body)
    require(payload["type"] == "FeatureCollection" and
            re.search(r"EPSG[:0-9.]*:2154$", payload["crs"]["properties"]["name"]), "projection WFS inattendue")
    rows = []
    fs = payload["features"]
    if payload.get("numberMatched") not in (None, "unknown"):
        require(int(payload["numberMatched"]) == len(fs), "WFS tronqué")
    for f in fs:
        if not f.get("geometry"):
            continue
        g = shape(f["geometry"])
        if g.is_empty:
            continue
        if not g.is_valid:
            g = make_valid(g)
        pt = g.representative_point()
        e, n = pt.x, pt.y
        if not inside(e, n):
            continue
        p = f["properties"]
        uid = p.get("gid") or f.get("id")
        if code == "works":
            item = row(uid, e, n, kind="schedule", name=text(p["nom"]), title=text(p.get("nomchantier")),
                location=text(p.get("precisionlocalisation")), start=p.get("debutchantier"), end=p.get("finchantier"),
                impact=text(p.get("typeperturbation")), state=text(p.get("avancement")),
                verification=text(p.get("validite")), geometry=compact_geometry(g))
        elif code == "bikes":
            name = text(p["name"])
            name = re.sub(r"^(\d+ - )\1", r"\1", name or "")
            item = row(p["number"], e, n, p.get("last_update"), kind="station", name=name,
                capacity=num(p.get("bike_stands"), 0), available=num(p.get("available_bikes"), 0),
                free_stands=num(p.get("available_bike_stands"), 0), status=text(p.get("status")))
        elif code == "parking":
            item = row(uid, e, n, kind="inventory", name=text(p["nom"]), parking_id=text(p.get("idparking")),
                operator_id=text(p.get("idfournisseur")),
                capacity=num(p.get("capacite"), 0), available=None, clearance_m=num(p.get("gabarit"), 0),
                entrance=text(p.get("voieentree")), state=text(p.get("avancement")))
        elif code == "traffic_reference":
            item = row(uid, e, n, kind="historic", name=text(p["nom"]), meter=p.get("identifiantptm"),
                position=text(p["positionnement"]), vehicle_type=text(p.get("typepostemesure")),
                lanes=num(p.get("nbvoies"), 0), year=num(p.get("anneereference"), 1950, 2100),
                weekday_total=num(p.get("moyennejoursouvrable"), 0), peak_hour=text(p.get("horairedebitmax")),
                peak_hour_total=num(p.get("debithorairemax"), 0))
        else:
            item = mobility_feature(code, uid, p, e, n, g)
        rows.append(item)
    require(rows or code in ("works", "local_events"), "WFS sans repères exploitables")
    return dataset(rows, payload.get("timeStamp"), received=len(fs))


def lpa(body):
    rows = []
    for obs in json.loads(body):
        key = text(obs["Parking_schema:identifier"])
        closed = obs["ferme"]
        require(key and isinstance(closed, bool), "format LPA inattendu")
        rows.append(dict(operator_id=key, observed_unix=stamp(obs.get("dct:date")),
                         operator_name=text(obs.get("Parking_schema:name")),
                         closed=closed, reported_capacity=num(obs.get("mv:currentValue"), 0)))
    require(rows and len(set(r["operator_id"] for r in rows)) == len(rows), "correspondance LPA ambiguë")
    return dataset(rows)


def mobility_feature(code, uid, p, e, n, g):
    """Accès optionnel à valider sur la version de flux autorisée au titulaire."""
    observed = p.get("last_update")
    if code == "criter":
        key = p.get("code") or uid
        color = text(p["etat"])
        return row(key, e, n, observed, kind="traffic_status", code=color, geometry=compact_geometry(g),
                   state={"V": "freeFlow", "O": "heavy", "R": "congested", "N": "closed"}.get(color, "unknown"),
                   current=p.get("est_a_jour") is True)
    if code == "local_parking":
        available = num(p.get("placesdispo", p.get("places_disponibles")), 0)
        return row(p.get("idparking") or uid, e, n, observed, kind="parking_status",
                   name=text(p.get("nom")), capacity=num(p.get("capacite"), 0), available=available)
    if code == "local_events":
        return row(uid, e, n, observed, kind="road_event", name=text(p.get("nom")), geometry=compact_geometry(g),
                   start=text(p.get("debut")), end=text(p.get("fin")), impact=text(p.get("typeperturbation")))
    raise ValueError("flux local inconnu")


def tcl(body):
    def many(obj):
        return obj if isinstance(obj, list) else ([obj] if obj else [])
    def ref(obj):
        return text(obj.get("value") if isinstance(obj, dict) else obj)
    delivery = json.loads(body)["Siri"]["ServiceDelivery"]
    vehicles = {}
    for batch in many(delivery["VehicleMonitoringDelivery"]):
        require(batch.get("Status") is not False and not batch.get("ErrorCondition"), "SIRI indisponible")
        for entry in many(batch.get("VehicleActivity")):
            j = entry.get("MonitoredVehicleJourney") or {}
            pos = j.get("VehicleLocation") or {}
            uid = ref(j.get("VehicleRef")) or ref(entry.get("VehicleMonitoringRef"))
            t = stamp(entry.get("RecordedAtTime"))
            lon, lat = num(pos.get("Longitude"), 3, 6), num(pos.get("Latitude"), 44, 47)
            if not all((uid, lon, lat, t)):
                continue
            e, n = project(lon, lat)
            if not inside(e, n):
                continue
            if uid in vehicles and vehicles[uid]["observed_unix"] >= t:
                continue
            # Identifiant opaque pour dédupliquer sans exporter les références de matériel.
            key = hashlib.sha256(uid.encode("utf-8")).hexdigest()[:16]
            vehicles[uid] = row(key, e, n, t, kind="vehicle", line=ref(j.get("LineRef")),
                                bearing_deg=num(j.get("Bearing"), 0, 360), direction=ref(j.get("DirectionRef")))
    return dataset(list(vehicles.values()), delivery.get("ResponseTimestamp"))


def datex(body):
    require(not re.search(rb"<!\s*(?:doctype|entity)", body, flags=re.I), "déclaration XML inattendue")
    root = ET.fromstring(body)
    if root.tag == "{http://www.w3.org/2003/05/soap-envelope}Envelope":
        root = root.find("{*}Body/{*}d2LogicalModel")
    require(root is not None and root.tag.split("}")[-1] == "d2LogicalModel", "contenu DATEX II absent")
    for flag in root.iterfind(".//{*}informationStatus"):
        require((flag.text or "").strip().lower() == "real", "publication DATEX de test")
    published = stamp(root.findtext(".//{*}publicationTime"))
    require(published, "publication DATEX sans date")
    return root, published


def reference(body):
    reader = csv.reader(io.StringIO(body.decode("latin-1")), delimiter=";")
    header = next(reader)
    # Le CSV 2026 omet source_2 dans les lignes de données, sans retirer le
    # libellé de la première ligne. Les 16 dernières colonnes sont stables.
    require(header[0].endswith("code_pme") and header[-16] == "axe" and
            header[-5:] == ["x_deb", "y_deb", "x_fin", "y_fin", "code_traficolor"], "colonnes DIR modifiées")
    records = []
    for cols in reader:
        if len(cols) not in (19, 20) or cols[1] != "DIRCE" or cols[-1] != "LY69":
            continue
        coords = [num(val) for val in cols[-5:-1]]
        if any(c is None for c in coords):
            continue
        e, n, e2, n2 = coords
        require(inside(e, n) and inside(e2, n2), "position DIR incompatible avec Lambert-93")
        records.append(row(cols[0], e, n, road=cols[-16], direction=cols[-10] or None, e_end=e2, n_end=n2))
    require(records and len({r["id"] for r in records}) == len(records), "référentiel LY69 vide ou ambigu")
    return dataset(records)


def measurements(body, mode):
    root, published = datex(body)
    records = {}
    for site in root.iterfind(".//{*}siteMeasurements"):
        uid = site.find("{*}measurementSiteReference").get("id")
        t = stamp(site.findtext("{*}measurementTimeDefault"))
        if uid in records and (records[uid]["observed_unix"] or 0) >= (t or 0):
            continue
        if mode == "condition":
            status = site.findtext(".//{*}trafficStatusValue")
            require(status, "code trafic absent")
            obj = dict(kind="traffic_status", state=status)
        else:
            samples = num(site.find(".//{*}averageVehicleSpeed").get("numberOfInputValuesUsed"), 0)
            flow_samples = num(site.find(".//{*}vehicleFlow").get("numberOfInputValuesUsed"), 0)
            speed = num(site.findtext(".//{*}speed"), 0, 250) if samples else None
            flow = num(site.findtext(".//{*}vehicleFlowRate"), 0) if flow_samples else None
            obj = dict(kind="road_measurement", speed_kmh=speed, speed_inputs=samples, flow_rate_reported=flow)
        records[uid] = dict(id=uid, observed_unix=t, **obj)
    require(records, "bulletin sans site")
    return dataset(list(records.values()), published)


def road_events(body):
    root, published = datex(body)
    records = []
    for evt in root.iterfind(".//{*}situationRecord"):
        endpoints = []
        for point in evt.iterfind(".//{*}pointCoordinates"):
            lon, lat = point.findtext("{*}longitude"), point.findtext("{*}latitude")
            if num(lon, -180, 180) is not None and num(lat, -90, 90) is not None:
                e, n = project(lon, lat)
                if inside(e, n):
                    endpoints.append([round(e, 3), round(n, 3)])
        if not endpoints:
            continue
        subtype = evt.get("{http://www.w3.org/2001/XMLSchema-instance}type", "").split(":")[-1]
        records.append(row(evt.get("id"), *endpoints[0], evt.findtext("{*}situationRecordObservationTime"),
            name=text(evt.findtext(".//{*}roadNumber")) or subtype, impact=subtype, kind="bulletin",
            start=evt.findtext(".//{*}overallStartTime"), end=evt.findtext(".//{*}overallEndTime"),
            state=evt.findtext(".//{*}validityStatus"), endpoints=endpoints, published_unix=published))
    return dataset(records, published)


def in_window(start, end, now):
    if not start or (start and stamp(start) is None) or (end and stamp(end) is None):
        return None
    return stamp(start) <= now and (not end or stamp(end) >= now)


def cut(obj, bbox):
    """Découpe réelle des géométries, aucune interpolation routière entre deux bornes."""
    if obj.get("geometry"):
        g = shape(obj["geometry"])
        if not g.is_valid:
            g = make_valid(g)
        g = g.intersection(box(*bbox))
        if g.is_empty:
            return False
        pt = g.representative_point()
        obj.update(e=round(pt.x, 3), n=round(pt.y, 3), geometry=compact_geometry(g))
    elif obj.get("endpoints"):
        projected = [p for p in obj["endpoints"] if inside(*p, bbox)]
        if not projected:
            return False
        obj.update(e=projected[0][0], n=projected[0][1])
    return inside(obj["e"], obj["n"], bbox)


def annotate(obj, key, ttl, now):
    item = {**obj, "source": key}
    observed = obj.get("observed_unix")
    item["observed_utc"] = iso(observed)
    basis = obj.get("published_unix") if key == "events" else observed
    expiry = basis + ttl if basis and ttl else None
    item.update(expires_unix=expiry, expires_utc=iso(expiry), fresh=bool(expiry and basis <= now < expiry))
    if key in ("condition", "criter") and (item["state"] == "unknown" or item.get("current") is False):
        item["fresh"] = False
    if key == "qtv" and item["speed_kmh"] is None and item["flow_rate_reported"] is None:
        item["fresh"] = False
    if key in ("local_parking", "lpa") and item["available"] is None and not item.get("closed"):
        item["fresh"] = False
    if key in ("events", "local_events"):
        item["in_window"] = in_window(item["start"], item["end"], now)
        item["fresh"] &= item["in_window"] is True and item.get("state") != "suspended"
    return item


def compose(available, sources, now, bbox):
    def records(key):
        return available.get(key, {}).get("rows", [])

    def live(key, obj):
        return annotate(obj, key, sources[key]["ttl_seconds"], now)

    def scoped(key):
        return [r for obj in records(key) if cut(r := live(key, obj), bbox)]

    out = dict(schema="lyon.direct.v1", generated_utc=iso(now), generated_unix=now, bbox=bbox,
               crs="EPSG:2154", vertical_crs="IGN69", sources=sources)
    weather = [live("metar", r) for r in records("metar")]
    out["weather"] = max(weather, key=lambda x: (x["fresh"], x["id"] == "LFLY" if x["fresh"] else False,
                                              x["observed_unix"]), default=None)
    out["river"] = None
    if records("gauge"):
        gauge_meta = records("gauge")[0]
        water_obs = [live(k, {**gauge_meta, **r, "kind": "station",
                            "elevation_m": round(gauge_meta["gauge_zero_m"] + r["stage_m"], 3)})
                     for k in ("hubeau", "vigicrues") for r in records(k) if r["observed_unix"] <= now]
        out["river"] = max(water_obs, key=lambda r: (r["observed_unix"], r["source"] == "hubeau"), default=None)
    for key in ("rhone_discharge", "saone"):
        out[key] = max((live(key, r) for r in records(key) if r["observed_unix"] <= now),
                       key=lambda r: r["observed_unix"], default=None)
    for key in ("bikes", "traffic_reference", "parking", "works"):
        out[key] = scoped(key)
    out["events"] = scoped("events") + scoped("local_events")
    out["transit"] = scoped("tcl")
    out["parking_live"] = scoped("local_parking")
    # Correspondance stricte sur l'identifiant du fournisseur, jamais par proximité.
    parking_ids = Counter(r.get("operator_id") for r in records("parking"))
    lpa_index = {r["operator_id"]: r for r in records("lpa")}
    for i, site in enumerate(out["parking"]):
        key = site.get("operator_id")
        if key and parking_ids[key] == 1 and key in lpa_index:
            obs = lpa_index[key]
            count = obs["reported_capacity"]
            conflict = count is not None and site["capacity"] is not None and count > site["capacity"]
            item = live("lpa", {**site, **obs, "kind": "parking_status", "location_source": "parking",
                                "capacity_conflict": conflict, "available": None if conflict or obs["closed"] else count})
            out["parking"][i] = item
            out["parking_live"].append(item)
    out["traffic"] = scoped("criter")
    # Une période prévisionnelle et une observation n'ont pas la même sémantique.
    today = datetime.fromtimestamp(now, PARIS).date().isoformat()
    for r in out["works"]:
        r["in_window"] = bool(r["start"] and r["end"] and r["start"] <= today <= r["end"])
        r["schedule_current"] = 0 <= now - sources["works"]["fetched_unix"] < 36 * 3600
    ref = {r["id"]: r for r in records("reference")}
    regional = []
    for key in ("qtv", "condition"):
        for obj in records(key):
            if obj["id"] in ref:
                # Début de tronçon uniquement. Les bornes DIR ne donnent pas sa géométrie.
                item = live(key, {**ref[obj["id"]], **obj})
                regional.append(item)
                if inside(item["e"], item["n"], bbox):
                    out["traffic"].append(item)
    out["regional_traffic"] = regional
    out["regional_status"] = dict(
        sites=len(records("condition")), located=sum(r["source"] == "condition" for r in regional),
        current=dict(Counter(r["state"] for obj in records("condition") if (r := live("condition", obj))["fresh"])))
    return out
