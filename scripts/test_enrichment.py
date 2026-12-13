"""Historical regression fixtures for pole/sprint/venue-record enrichment."""
import json
import unittest
from pathlib import Path

DATA=Path(__file__).resolve().parents[1]/"public/data"


def read(relative):
    return json.loads((DATA/relative).read_text(encoding="utf-8"))


def race(year,name):
    return next(item for item in read(f"seasons/{year}.json")["races"] if item["name"]==name)


class EnrichedStatistics(unittest.TestCase):
    def test_2021_sprint_pole_history_is_not_friday_qualifying(self):
        british=race(2021,"British Grand Prix")
        self.assertEqual(british["poleAttribution"]["qualifyingLeaderId"],"lewis-hamilton")
        self.assertEqual(british["poleDriverId"],"max-verstappen")
        self.assertEqual(british["sprintWinnerIds"],["max-verstappen"])
        italian=race(2021,"Italian Grand Prix")
        self.assertEqual(italian["poleAttribution"]["qualifyingLeaderId"],"valtteri-bottas")
        self.assertEqual(italian["sprintWinnerIds"],["valtteri-bottas"])
        self.assertEqual(italian["poleDriverId"],"max-verstappen")
        self.assertEqual(italian["gridPoleDriverId"],"max-verstappen")
        standings={row["driverId"]:row for row in read("seasons/2021.json")["driverStandings"]}
        self.assertEqual(standings["max-verstappen"]["poles"],10)
        self.assertEqual(standings["valtteri-bottas"]["poles"],4)
        self.assertEqual(standings["valtteri-bottas"]["sprintWins"],2)

    def test_2022_pole_is_distinct_from_sprint_winner_and_grid(self):
        brazil=race(2022,"São Paulo Grand Prix")
        self.assertEqual(brazil["poleDriverId"],"kevin-magnussen")
        self.assertEqual(brazil["gridPoleDriverId"],"george-russell")
        self.assertEqual(brazil["sprintWinnerIds"],["george-russell"])

    def test_2026_cutoff_pole_totals(self):
        standings=read("seasons/2026.json")["driverStandings"]
        self.assertEqual({row["driverId"]:row["poles"] for row in standings if row["poles"]},
            {"kimi-antonelli":7,"george-russell":6,"isack-hadjar":1,"lando-norris":4,"max-verstappen":3,"pierre-gasly":1,"lewis-hamilton":1})
        self.assertEqual(sum(row["poles"] for row in standings),23)
        self.assertEqual(sum(row["sprintWins"] for row in standings),6)

    def test_sprint_wins_are_independent_per_season(self):
        for year,expected in ((2020,0),(2021,3),(2022,3),(2023,6),(2024,6),(2025,6),(2026,6)):
            season=read(f"seasons/{year}.json")
            self.assertEqual(sum(row["sprintWins"] for row in season["driverStandings"]),expected,year)
        hamilton=read("drivers/lewis-hamilton.json")
        self.assertTrue(all(row["position"] in (1,2,3) for row in hamilton["podiumResults"]))
        self.assertTrue(all(row["raceId"] for row in hamilton["podiumResults"]))
        self.assertTrue(all(row["raceName"] for row in hamilton["podiumResults"]))
        # British 2021 is both an ordinary podium and an earlier sprint result;
        # only its championship-race result belongs in podiumResults.
        silverstone=race(2021,"British Grand Prix")["id"]
        self.assertEqual(len([row for row in hamilton["podiumResults"] if row["raceId"]==silverstone]),1)

    def test_monza_leaders_sorted_and_latest_record(self):
        monza=read("circuits/monza.json")
        self.assertEqual(monza["mostWins"],5)
        self.assertEqual(monza["mostWinsDriverIds"],["lewis-hamilton","michael-schumacher"])
        self.assertEqual(monza["winsByDriver"][:2],[{"driverId":"lewis-hamilton","wins":5},{"driverId":"michael-schumacher","wins":5}])
        counts=[row["wins"] for row in monza["winsByDriver"]]
        self.assertEqual(counts,sorted(counts,reverse=True))
        self.assertEqual(monza["lengthKm"],5.793)
        self.assertEqual(monza["raceLapRecord"]["driverId"],"lando-norris")
        self.assertEqual(monza["raceLapRecord"]["timeMillis"],80901)

    def test_shared_winners_receive_individual_venue_wins(self):
        argentina=race(1956,"Argentine Grand Prix")
        self.assertEqual(set(argentina["winnerIds"]),{"luigi-musso","juan-manuel-fangio"})
        circuit=read("circuits/"+argentina["circuitId"]+".json")
        wins={row["driverId"]:row["wins"] for row in circuit["winsByDriver"]}
        self.assertEqual(wins["luigi-musso"],1)
        self.assertGreaterEqual(wins["juan-manuel-fangio"],1)
        musso=read("drivers/luigi-musso.json")
        self.assertTrue(any(row["raceId"]==argentina["id"] and row["position"]==1 for row in musso["podiumResults"]))

    def test_current_layout_record_excludes_outer_bahrain_and_original_2004(self):
        bahrain=read("circuits/bahrain.json")
        self.assertEqual(bahrain["currentLayoutId"],"bahrain-1")
        self.assertEqual(bahrain["raceLapRecord"]["driverId"],"pedro-de-la-rosa")
        self.assertEqual(bahrain["raceLapRecord"]["timeMillis"],91447)
        outer=next(row for row in bahrain["allLayoutRecords"] if row["layoutId"]=="bahrain-3")
        self.assertLess(outer["record"]["timeMillis"],bahrain["raceLapRecord"]["timeMillis"])
        self.assertTrue(bahrain["recordExclusions"])
        indy=read("circuits/indianapolis.json")
        self.assertEqual(indy["raceLapRecord"]["layoutId"],"indianapolis-2")
        self.assertEqual(indy["raceLapRecord"]["scope"],"race")
        self.assertIn("1950",indy["statisticsScope"]["indianapolisNote"])

    def test_enrichment_preserves_provenance_and_source_status(self):
        index=read("index.json")
        self.assertEqual(index["meta"]["version"],"2026.23.0")
        self.assertIn("verificationStatus",index["meta"])
        self.assertEqual(index["meta"]["statisticsEnrichment"]["creditedPoles"],1172)
        for circuit in index["circuits"]:
            self.assertEqual(circuit["currentLayoutId"],circuit["raceLapRecord"]["layoutId"])
            self.assertLessEqual(circuit["raceLapRecord"]["date"],"2026-12-06")


if __name__=="__main__":
    unittest.main(verbosity=2)
