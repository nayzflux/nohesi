"""Vérifications hors ligne des observations réelles de la dernière collecte."""
import json
import math
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from shapely import box
from shapely.geometry import shape

import actualiser as io
import comptages
import flux


class TestDirect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (io.CACHE / "metar.json").exists():
            raise unittest.SkipTest("Lancer actualiser.py --fetch pour les tests d'intégration.")
        with patch.object(io, "download", side_effect=AssertionError("accès réseau hors ligne")):
            cls.data = io.run(output=None, verbose=False)

    def test_strict_scope(self):
        for key in ("bikes", "works", "parking", "traffic", "traffic_reference", "events", "transit"):
            for record in self.data[key]:
                self.assertTrue(flux.inside(record["e"], record["n"], flux.LOCAL))
                if "geometry" in record:
                    self.assertTrue(box(*flux.LOCAL).buffer(.002).covers(shape(record["geometry"])))
        self.assertTrue(any("Pt.Guillotiere" in r["name"] for r in self.data["traffic_reference"]))

    def test_regional_reference(self):
        data = self.data
        ref = io.read_cache(io.CACHE / "reference.json", "reference")
        sites = {r["id"]: r for r in ref["rows"]}
        self.assertGreater(len(sites), 0)
        for r in data["regional_traffic"]:
            self.assertEqual(r["road"], sites[r["id"]]["road"])
            self.assertTrue(flux.inside(r["e_end"], r["n_end"]))
            self.assertTrue(flux.inside(r["e"], r["n"]))
        self.assertTrue(data["regional_status"]["located"] <= data["regional_status"]["sites"])
        self.assertTrue(all(flux.inside(r["e"], r["n"], flux.LOCAL) for r in data["traffic"]))

    def test_weather_gauge(self):
        station, water = self.data["weather"], self.data["river"]
        self.assertIn(station["id"], {"LFLY", "LFLL"})
        if station["id"] == "LFLY":
            self.assertLess(math.dist((station["e"], station["n"]), (850719, 6515896)), 1500)
        self.assertEqual(water["id"], "V300002001")
        self.assertLess(math.dist((water["e"], water["n"]), flux.project(4.838420825, 45.76828495)), 2)
        self.assertEqual(water["vertical_crs"], "IGN69")
        self.assertAlmostEqual(water["gauge_zero_m"] + water["stage_m"], water["elevation_m"], places=3)
        if self.data["saone"]:
            self.assertIsNone(self.data["saone"]["elevation_m"])
        if self.data["rhone_discharge"]:
            self.assertIsNone(self.data["rhone_discharge"]["stage_m"])
            self.assertGreaterEqual(self.data["rhone_discharge"]["discharge_m3s"], 0)

    def test_freshness_boundary(self):
        weather = self.data["weather"]
        self.assertIsNotNone(weather["observed_unix"])
        self.assertEqual(flux.stamp(weather["observed_utc"]), weather["observed_unix"])
        self.assertEqual(flux.stamp(weather["expires_utc"]), weather["expires_unix"])
        for t, expected in ((weather["observed_unix"] - 1, False), (weather["observed_unix"], True),
                            (weather["expires_unix"] - 1, True), (weather["expires_unix"], False)):
            self.assertEqual(flux.annotate(weather, "metar", io.FEEDS["metar"].ttl, t)["fresh"], expected)
        self.assertIsNone(flux.stamp("1970-01-01T01:00:00+01:00"))
        self.assertIsNone(flux.stamp(weather["observed_utc"][:-1]))

    def test_all_expire_offline(self):
        now = self.data["generated_unix"] + 3 * 86400
        with patch.object(io, "download", side_effect=AssertionError("accès réseau")), patch.object(time, "time", return_value=now):
            old = io.run(output=None, verbose=False)
        for k in ("weather", "river", "saone", "rhone_discharge"):
            if old[k]:
                self.assertFalse(old[k]["fresh"])
        for k in ("bikes", "works", "parking", "traffic", "traffic_reference", "events", "regional_traffic"):
            self.assertFalse(any(x["fresh"] for x in old[k]))
        self.assertFalse(any(x["schedule_current"] for x in old["works"]))
        self.assertEqual(old["sources"]["metar"]["fetched_utc"], self.data["sources"]["metar"]["fetched_utc"])

    def test_static_and_licensed(self):
        for k in ("traffic_reference", "works"):
            self.assertTrue(all(r["observed_utc"] is None and not r["fresh"] for r in self.data[k]))
        for source in ("tcl", "local_events", "local_parking", "criter"):
            self.assertEqual(self.data["sources"][source]["state"], "requires_authorization")
        self.assertFalse(self.data["transit"])
        for p in self.data["parking"]:
            if p["kind"] == "inventory":
                self.assertIsNone(p["available"])
                self.assertFalse(p["fresh"])
            if p["available"] is not None:
                self.assertEqual(p["source"], "lpa")
                self.assertFalse(p["closed"])
                self.assertTrue(p["operator_id"])
                self.assertGreaterEqual(p["available"], 0)
                if p["capacity"] is not None:
                    self.assertLessEqual(p["available"], p["capacity"])

    def test_cooldown_failure_integrity(self):
        source = io.read_cache(io.CACHE / "metar.json", "metar")
        with tempfile.TemporaryDirectory(dir=io.CACHE) as name:
            folder = Path(name)
            path = folder / "metar.json"
            io.write_cache(path, source)
            with patch.object(time, "time", return_value=source["fetched_unix"] + 1), \
                 patch.object(io, "download", side_effect=AssertionError("temporisation ignorée")):
                data, state = io.update("metar", io.FEEDS["metar"], True, False, None, folder)
                self.assertEqual(state["state"], "cooldown")
                self.assertEqual(data, source)
            with patch.object(time, "time", return_value=source["fetched_unix"] + 86400), \
                 patch.object(io, "download", side_effect=requests.Timeout()):
                data, state = io.update("metar", io.FEEDS["metar"], True, False, None, folder)
                self.assertEqual(state["state"], "fallback")
                self.assertEqual(data, source)
            value = json.loads(path.read_bytes())
            value["data"]["rows"].clear()
            path.write_bytes(io.serialize(value))
            with self.assertRaises(ValueError):
                io.read_cache(path, "metar")

    def test_no_cache_no_fabrication(self):
        with tempfile.TemporaryDirectory(dir=io.CACHE) as name:
            output = Path(name) / "instantane.json"
            data = io.run(cache=Path(name), output=output, verbose=False)
            self.assertIsNone(data["weather"])
            self.assertIsNone(data["river"])
            self.assertFalse(data["parking"])
            self.assertFalse(output.exists())

    def test_daylight_saving(self):
        from datetime import date
        for start, end, hours in ((date(2026, 3, 29), date(2026, 3, 30), 23),
                                  (date(2026, 10, 25), date(2026, 10, 26), 25)):
            self.assertEqual(comptages.midnight(end) - comptages.midnight(start), hours * 3600)

    def test_counting_channels(self):
        if not comptages.CACHE.exists():
            self.skipTest("Lancer comptages.py --fetch.")
        pack = io.read_cache(comptages.CACHE, comptages.KEY)
        replay = comptages.compose(pack, "offline", self.data["generated_unix"])
        self.assertFalse(replay["fresh"])
        self.assertTrue(flux.inside(replay["site"]["e"], replay["site"]["n"], flux.LOCAL))
        for series in replay["series"]:
            self.assertEqual(series["channel"]["site_id"], replay["site"]["site_id"])
            self.assertLessEqual(series["actual_slots"], series["expected_slots"])
            self.assertEqual(len(series["samples"]), len(set(pair[0] for pair in series["samples"])))
            for slot, count in series["samples"]:
                self.assertTrue(pack["first_unix"] <= slot < pack["last_unix"])
                self.assertGreaterEqual(count, 0)
            for day in series["days"]:
                if day["actual_slots"] < day["expected_slots"]:
                    self.assertIsNone(day["total_if_complete"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
