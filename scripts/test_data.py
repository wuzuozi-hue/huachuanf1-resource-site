"""Regression tests for historical exceptions, scope and lossless provenance.

Run after build_data.py. Fixtures exercise concrete historical scoring and
classification edge cases rather than assuming driver totals equal WCC points.
"""
import csv
import gzip
import hashlib
import io
import json
import sqlite3
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

import build_data

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"public"/"data"


def read(relative):
    return json.loads((DATA/relative).read_text(encoding="utf-8"))


class ArchiveRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index=read("index.json")
        cls.seasons={s["year"]:s for s in cls.index["seasons"]}

    def test_release_checksum_and_cutoff(self):
        archive=ROOT/"research"/"upstream"/f"f1db-v{build_data.VERSION}-csv.zip"
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),build_data.SHA256)
        self.assertEqual(self.index["meta"]["counts"]["races"],1172)
        latest=read("seasons/2026.json")
        self.assertEqual(len(latest["races"]),23)
        self.assertEqual(latest["races"][-1]["date"],"2026-12-06")
        self.assertEqual(latest["races"][-1]["circuitId"],"yas-marina")
        self.assertEqual(latest["championId"],"kimi-antonelli")
        self.assertEqual(latest["status"],"complete")
        self.assertTrue(all(r["date"]<=build_data.CUTOFF for r in latest["races"]))

    def test_wcc_did_not_exist_before_1958(self):
        for year in range(1950,1958):
            self.assertEqual(self.seasons[year]["constructorStandings"],[])
            self.assertIsNone(self.seasons[year]["constructorChampionId"])
        self.assertEqual(self.seasons[1958]["constructorChampionId"],"vanwall")

    def test_1988_discarded_results_are_not_lost(self):
        standings={r["driverId"]:r["points"] for r in self.seasons[1988]["driverStandings"]}
        self.assertEqual(standings["ayrton-senna"],90)
        self.assertEqual(standings["alain-prost"],87)
        senna=read("drivers/ayrton-senna.json")
        prost=read("drivers/alain-prost.json")
        self.assertEqual(sum(Decimal(str(r["points"])) for r in senna["yearTeamPoints"] if r["year"]==1988),94)
        self.assertEqual(sum(Decimal(str(r["points"])) for r in prost["yearTeamPoints"] if r["year"]==1988),105)
        mclaren=next(r for r in self.seasons[1988]["constructorStandings"] if r["constructorId"]=="mclaren")
        self.assertEqual(mclaren["points"],199)

    def test_1956_shared_winners_and_distinct_points(self):
        race=next(r for r in read("seasons/1956.json")["races"] if r["round"]==1)
        self.assertEqual(set(race["winnerIds"]),{"juan-manuel-fangio","luigi-musso"})
        winners=[r for r in race["results"] if r["position"]==1]
        self.assertEqual(len(winners),2)
        self.assertEqual(sum(r["sharedCar"] for r in winners),1)
        self.assertTrue(all(r["sharedDrive"] for r in winners))
        self.assertTrue(all(set(r["sharedDriverIds"])==set(race["winnerIds"]) for r in winners))
        self.assertEqual({r["driverId"]:r["points"] for r in winners},{"juan-manuel-fangio":5,"luigi-musso":4})
        self.assertEqual(len({r["driverNumber"] for r in winners}),1)

    def test_1954_fractional_points_preserve_source_precision(self):
        season=read("seasons/1954.json")
        race=next(r for r in season["races"] if r["name"]=="British Grand Prix")
        fastest=[r for r in race["results"] if r["fastestLap"]]
        self.assertEqual(len(fastest),7)
        self.assertTrue(any(r["pointsText"].endswith(".14") for r in fastest))
        self.assertIn("0.01",self.index["meta"]["coverage"]["historicalPointsPrecision"])

    def test_private_entrant_is_not_constructor(self):
        race=read("seasons/1958.json")["races"][0]
        winner=next(r for r in race["results"] if r["position"]==1)
        self.assertEqual(winner["constructorId"],"cooper")
        self.assertIn("Walker",winner["entrant"])
        self.assertNotEqual(winner["entrant"],winner["constructorId"])

    def test_indy_is_included_and_explicit(self):
        indy=read("circuits/indianapolis.json")
        historic=[r for r in indy["races"] if r["isIndianapolis"]]
        self.assertEqual([r["year"] for r in historic],list(range(1950,1961)))
        self.assertTrue(any(not r["isIndianapolis"] for r in indy["races"]))

    def test_circuit_usage_counts_seasons_not_span_or_race_count(self):
        silverstone=read("circuits/silverstone.json")
        races2020=[r for r in silverstone["races"] if r["year"]==2020]
        self.assertEqual(len(races2020),2)
        self.assertEqual(silverstone["years"].count(2020),1)
        self.assertEqual(silverstone["years"],sorted({r["year"] for r in silverstone["races"]}))
        self.assertNotEqual(len(silverstone["years"]),2026-1950+1)

    def test_migration_year_points_split_by_constructor(self):
        vettel=read("drivers/sebastian-vettel.json")
        teams={r["constructorId"]:r["points"] for r in vettel["yearTeamPoints"] if r["year"]==2007}
        self.assertEqual(teams,{"bmw-sauber":1,"toro-rosso":5})
        self.assertGreaterEqual(len(vettel["stints"]),4)

    def test_sqlite_source_rows_and_json_ledger_agree(self):
        connection=sqlite3.connect(ROOT/"research"/"archive.sqlite")
        try:
            self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            count=connection.execute("SELECT count(*) FROM completed_races").fetchone()[0]
            self.assertEqual(count,1172)
            lost=connection.execute("SELECT count(*) FROM points_ledger l LEFT JOIN raw_races_race_results r ON r._source_row=l.source_row AND r.raceId=CAST(l.race_id AS TEXT) AND r.driverId=l.driver_id AND r.points=l.points_text WHERE l.session='race' AND r._source_row IS NULL").fetchone()[0]
            self.assertEqual(lost,0)
            raw_tables=connection.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name LIKE 'raw_%'").fetchone()[0]
            self.assertEqual(raw_tables,47)
        finally:
            connection.close()

    def test_all_entity_links_exist_and_unknown_pit_time_is_labelled(self):
        for category in ("drivers","constructors","circuits"):
            for entity in self.index[category]:
                self.assertTrue((DATA/category/(entity["id"]+".json")).exists(),entity["id"])
        pit=read("seasons/2026.json")["races"][-1]["pitStops"]
        self.assertTrue(pit)
        self.assertTrue(all(r["stationary"] is None and r["kind"]=="source-unspecified" for r in pit))
        self.assertFalse(self.index["meta"]["coverage"]["completeOfficialAudit"])

    def test_export_packages_and_required_real_circuit_assets(self):
        with zipfile.ZipFile(ROOT/"public"/"downloads"/"grand-prix-atlas-csv.zip") as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("README.txt",archive.namelist())
            self.assertIn("driver-year-team-points.csv",archive.namelist())
        compressed=ROOT/"public"/"downloads"/"archive.sqlite.gz"
        with gzip.open(compressed,"rb") as handle:
            self.assertEqual(handle.read(16),b"SQLite format 3\x00")
        for circuit_id in ("marina-bay","monaco","silverstone","spa-francorchamps","monza","suzuka"):
            circuit=read("circuits/"+circuit_id+".json")
            self.assertIn("svgUrl",circuit,circuit_id)
            svg=ROOT/"public"/circuit["svgUrl"].lstrip("/")
            self.assertIn("<svg",svg.read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main(verbosity=2)
