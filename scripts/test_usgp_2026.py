"""The US update must propagate to every statistical view without inventing missing timings."""
import csv
import io
import json
import sqlite3
import unittest
import zipfile
from pathlib import Path
from verify_official import audit_usgp_2026

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text(encoding="utf-8"))

class UnitedStatesUpdate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.season=read("public/data/seasons/2026.json")
        cls.race=next(r for r in cls.season["races"] if r["id"]==1167)

    def test_all_official_classifications_match_independent_documents(self):
        audit=audit_usgp_2026()
        self.assertEqual([len(e["rows"]) for e in audit],[22,22,22,23,11])
        self.assertTrue(all(e["status"]=="pass" for e in audit),audit)
        self.assertEqual(sum(r["points"] for r in self.race["results"]),101)
        self.assertEqual(self.race["winnerIds"],["kimi-antonelli"])
        self.assertEqual(self.race["officialReview"]["fastestLap"]["time"],"1:37.976")

    def test_standings_preserve_countback_and_unconfirmed_titles(self):
        self.assertEqual([r["points"] for r in next(r for r in self.season["roundStandings"] if r["raceId"]==1167)["driverStandings"][:6]],[365,242,241,236,233,211])
        teams=next(r for r in self.season["roundStandings"] if r["raceId"]==1167)["constructorStandings"]
        self.assertEqual([(r["constructorId"],r["points"]) for r in teams[:4]],[("mercedes",607),("ferrari",474),("red-bull",355),("mclaren",355)])
        self.assertEqual(self.season["championId"],"kimi-antonelli")
        self.assertEqual(self.season["constructorChampionId"],"mercedes")
        previous=read("research/updates/2026-usgp/before/public__data__seasons__2026.json")
        self.assertEqual(self.season["roundStandings"][:17],previous["roundStandings"])

    def test_full_weekend_and_missing_sprint(self):
        self.assertFalse(self.race["sprintResults"])
        self.assertEqual(len(self.race["qualifyingResults"]),22)
        self.assertEqual(self.race["qualifyingResults"][0]["q3"],"1:34.035")
        for n in (1,2,3):self.assertEqual(len(self.race[f"practice{n}Results"]),22)
        stroll=next(r for r in self.race["results"] if r["driverId"]=="lance-stroll")
        self.assertEqual(stroll["gridText"],"PL")

    def test_driver_team_and_circuit_views_include_the_race(self):
        for result in self.race["results"]:
            driver=read(f"public/data/drivers/{result['driverId']}.json")
            added=[r for r in driver["results"] if r["raceId"]==1167]
            self.assertEqual(len(added),1)
            self.assertEqual(added[0]["points"],result["points"])
            annual=next(r for r in driver["yearTeamPoints"] if r["year"]==2026 and r["constructorId"]==result["constructorId"])
            self.assertEqual(annual["points"],sum(r["points"] for r in driver["results"] if r["year"]==2026 and r["constructorId"]==result["constructorId"]))
            team=read(f"public/data/constructors/{result['constructorId']}.json")
            self.assertTrue(any(r["raceId"]==1167 and r["driverId"]==result["driverId"] for r in team["results"]))
        circuit=read("public/data/circuits/austin.json")
        self.assertEqual(len(circuit["years"]),14)
        self.assertEqual(len(circuit["races"]),14)
        self.assertEqual(circuit["lastDate"],"2026-10-25")
        self.assertEqual(circuit["mostWinsDriverIds"],["lewis-hamilton"])

    def test_pit_lane_duration_is_not_stationary_time(self):
        supplement=read("public/data/pitstops/2026.json")
        rows=[r for r in supplement["rows"] if r["raceId"]==1167]
        self.assertEqual(len(rows),32)
        self.assertEqual(len(self.race["pitStops"]),32)
        self.assertTrue(all(r["kind"]=="lane-duration" for r in rows))
        self.assertEqual(supplement["coverage"]["expectedRaces"],23)
        self.assertFalse(supplement["coverage"]["missingRaceIds"])

    def test_downloads_and_metadata_share_the_cutoff(self):
        with sqlite3.connect(ROOT/"research/archive.sqlite") as conn:
            self.assertEqual(conn.execute("select count(*) from archive_results where raceId=1167").fetchone()[0],22)
            self.assertEqual(conn.execute("select count(*) from archive_weekend_results where raceId=1167 and session='qualifyingResults'").fetchone()[0],22)
        with zipfile.ZipFile(ROOT/"public/downloads/research-tables-csv.zip") as archive:
            rows=list(csv.DictReader(io.StringIO(archive.read("archive_races.csv").decode("utf-8-sig"))))
            self.assertEqual([r["date"] for r in rows if r["id"]=="1167"],["2026-10-25"])
        index=read("public/data/index.json")
        manifest=read("public/downloads/source-manifest.json")
        self.assertEqual(index["meta"]["cutoff"],manifest["cutoff"])
        self.assertEqual(index["meta"]["latestEvent"]["id"],1172)

if __name__=="__main__":unittest.main(verbosity=2)
