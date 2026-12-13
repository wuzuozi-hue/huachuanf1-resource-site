"""Checks evidence joins, local dates, licensing boundaries and research exports."""
import json
import gzip
import sqlite3
import unittest
import zipfile
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(relative):return json.loads((ROOT/relative).read_text(encoding="utf-8"))
class ResearchAcceptance(unittest.TestCase):
 def test_every_research_fact_has_resolvable_sources(self):
  for file in ("editorial","history"):
   data=read("public/data/"+file+".json")
   sources={s["id"] for s in data["sources"]}
   self.assertEqual(len(sources),len(data["sources"]))
   for key,rows in data.items():
    if key in ("sources","coverage") or not isinstance(rows,list):continue
    for row in rows:
     self.assertTrue(row.get("sourceIds"),(key,row.get("id")))
     self.assertTrue(set(row["sourceIds"])<=sources,(key,row.get("id")))
 def test_exact_day_dates_are_valid_and_not_future(self):
  data=read("public/data/history.json");ids=set()
  for r in data["races"]:
   self.assertNotIn(r["id"],ids);ids.add(r["id"])
   if r.get("datePrecision")=="day":
    parsed=date.fromisoformat(r["date"])
    self.assertEqual(parsed.year,r["year"])
    self.assertLessEqual(parsed,date(2026,11,8))
 def test_local_date_corrections_across_all_race_views(self):
  for c in read("research/date-corrections.json")["corrections"]:
   season=read("public/data/seasons/"+c["localDate"][:4]+".json")
   race=next(r for r in season["races"] if r["id"]==c["raceId"])
   self.assertEqual(race["date"],c["localDate"]);self.assertEqual(race["sourceDate"],c["sourceDate"])
   circuit=read("public/data/circuits/"+race["circuitId"]+".json")
   self.assertEqual(next(r for r in circuit["races"] if r["id"]==race["id"])["date"],c["localDate"])
   driver=read("public/data/drivers/"+race["winnerIds"][0]+".json")
   self.assertTrue(all(r["date"]==c["localDate"] for r in driver["results"] if r["raceId"]==race["id"]))
 def test_all_world_driver_champions_have_biographies(self):
  index=read("public/data/index.json");editorial=read("public/data/editorial.json")
  profiled={p["entityId"] for p in editorial["profiles"] if p["entityType"]=="driver"}
  self.assertTrue({d["id"] for d in index["drivers"] if d["championships"]>0}<=profiled)
 def test_openf1_definition_and_cutoff_are_preserved(self):
  total=stationary=0
  for year in (2024,2025,2026):
   data=read("public/data/pitstops/"+str(year)+".json")
   self.assertIn("NC",data["license"])
   for r in data["rows"]:
    self.assertEqual(r["kind"],"lane-duration");self.assertLessEqual(r["date"],"2026-12-06")
    self.assertTrue(r["sourceUrl"].startswith("https://api.openf1.org/"))
    total+=1;stationary+=r["stationary"] is not None
  coverage=read("public/data/pitstops/index.json")["counts"]
  self.assertEqual(total,coverage["rows"]);self.assertEqual(stationary,coverage["stationaryRows"])
  self.assertGreater(total,1719);self.assertGreaterEqual(stationary,999)
 def test_no_unknown_media_licence_is_published_as_image(self):
  for m in read("public/data/history.json")["media"]:
   if not m.get("displayUrl"):continue
   self.assertTrue(any(t.lower() in m["license"].lower() for t in ("CC","public domain","公有领域","公共领域")),m)
   self.assertTrue((ROOT/"public"/m["displayUrl"].lstrip("/")).is_file())
 def test_database_and_json_exports_include_research(self):
  conn=sqlite3.connect(ROOT/"research/archive.sqlite")
  self.assertEqual(conn.execute("select count(*) from archive_races").fetchone()[0],1172)
  self.assertEqual(conn.execute("select count(*) from history_races").fetchone()[0],len(read("public/data/history.json")["races"]))
  self.assertEqual(conn.execute("select date from archive_races where id=1123").fetchone()[0],"2024-11-23");conn.close()
  with gzip.open(ROOT/"public/downloads/archive.sqlite.gz","rb") as f:self.assertEqual(f.read(16),b"SQLite format 3\x00")
  with zipfile.ZipFile(ROOT/"public/downloads/research-tables-csv.zip") as f:self.assertIn("archive_races.csv",f.namelist())
 def test_missing_annual_rows_are_not_given_invented_positions(self):
  added=[r for r in read("public/data/seasons/1998.json")["driverStandings"] if r.get("standingStatus")]
  self.assertGreaterEqual(len(added),6);self.assertTrue(all(r["position"] is None for r in added))
 def test_financial_and_research_completion_are_not_fabricated(self):
  for f in read("public/data/editorial.json")["finances"]:
   if "value" in f:
    self.assertTrue(f.get("unit") and f.get("entity"))
    if f["unit"]!="%":self.assertTrue(f.get("currency"))
  coverage=read("public/data/research-coverage.json")
  self.assertEqual(coverage["status"],"in-progress-research")
  self.assertGreater(len(coverage["driverDossiers"]["pending"]),0)
if __name__=="__main__":unittest.main(verbosity=2)
