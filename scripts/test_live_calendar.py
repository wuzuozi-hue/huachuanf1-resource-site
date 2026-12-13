"""Regressions for schedule source precedence, local dates and UTC precision."""
import json
from pathlib import Path
import unittest

from update_live_calendar import CUTOFF, REFERENCE, iso, jsonld, local_sessions, validate

ROOT = Path(__file__).resolve().parents[1]


class LiveCalendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "research/live-calendar.json").read_text(encoding="utf-8"))
        cls.races = {r["round"]: r for r in cls.data["races"]}

    def test_public_and_research_match_and_history_is_bounded(self):
        public = json.loads((ROOT / "public/data/live-calendar.json").read_text(encoding="utf-8"))
        self.assertEqual(public, self.data)
        validate(public)
        historical = json.loads((ROOT / "public/data/seasons/2026.json").read_text(encoding="utf-8"))
        self.assertEqual(max(r["date"] for r in historical["races"]), CUTOFF)
        self.assertEqual(len(historical["races"]), 23)

    def test_all_remaining_windows_are_official_and_not_sprints(self):
        for round_number in range(18, 24):
            race = self.races[round_number]
            self.assertEqual(race["timingSource"], "official")
            self.assertEqual([s["key"] for s in race["sessions"]], ["fp1", "fp2", "fp3", "qualifying", "race"])
            self.assertFalse(race["sprint"])
            for session in race["sessions"]:
                self.assertEqual(session["sourceKind"], "official-json-ld")
                self.assertTrue(session["start"].endswith("Z"))
                self.assertTrue(session["end"].endswith("Z"))
                self.assertEqual(session["endKind"], "scheduled-window")
                self.assertEqual(iso(session["localStart"] + session["gmtOffset"]), session["start"])

    def test_vegas_is_saturday_locally_sunday_utc(self):
        race = self.races[21]
        self.assertEqual(race["date"], "2026-11-21")
        self.assertEqual(race["raw"]["date"], "2026-11-22")
        self.assertEqual(race["start"], "2026-11-22T04:00:00Z")
        self.assertEqual(race["timezone"], "America/Los_Angeles")

    def test_american_timezone_changes_do_not_share_an_inferred_offset(self):
        self.assertEqual(self.races[18]["start"], "2026-10-25T20:00:00Z")
        self.assertEqual(self.races[18]["sessions"][0]["start"], "2026-10-23T17:30:00Z")
        self.assertEqual(self.races[19]["start"], "2026-11-01T20:00:00Z")
        self.assertEqual(self.races[20]["start"], "2026-11-08T17:00:00Z")
        self.assertEqual(self.races[22]["start"], "2026-11-29T16:00:00Z")
        self.assertEqual(self.races[23]["start"], "2026-12-06T13:00:00Z")

    def test_called_off_events_do_not_return_as_future_races(self):
        self.assertEqual(len(self.races), 23)
        self.assertEqual(self.races[16]["circuitId"], "sepang")
        self.assertFalse(any(r["apiCircuitId"] == "jeddah" for r in self.races.values()))
        self.assertEqual(self.data["coverage"]["apiOfficialDifferences"], [])

    def test_offline_generation_does_not_forge_a_new_retrieval_time(self):
        self.assertEqual(self.data["fetchedAt"], max(s["fetchedAt"] for s in self.data["sources"] if s.get("fetchedAt")))
        self.assertLessEqual(self.data["fetchedAt"], self.data["generatedAt"])
        self.assertIn("/2026/races/", self.data["runtime"]["primaryUrl"])
        self.assertIn("/current/", self.data["runtime"]["currentReferenceUrl"])
        self.assertIn("CC BY-NC-SA 4.0", self.data["license"]["jolpica"])

    def test_explicit_source_time_parsing(self):
        with self.assertRaises(ValueError):
            iso("2026-11-21T20:00:00")
        self.assertEqual(iso("2026-11-21T20:00:00-08:00"), "2026-11-22T04:00:00Z")
        path = REFERENCE / "united-states.html"
        if path.exists():
            document = path.read_text(encoding="utf-8")
            official = jsonld(document)
            self.assertEqual(len(official["subEvent"]), 5)
            self.assertEqual(local_sessions(document)["race"]["gmtOffset"], "-05:00")


if __name__ == "__main__":
    unittest.main()

