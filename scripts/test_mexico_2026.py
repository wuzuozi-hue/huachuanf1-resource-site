"""Mexico post-penalty classification and championship regression against FIA Doc86/87."""
import json
import sqlite3
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8'))

class Mexico2026(unittest.TestCase):
 def test_final_classification_and_championship(self):
  season=read('public/data/seasons/2026.json');race=next(r for r in season['races'] if r['id']==1168)
  self.assertEqual((race['id'],race['date'],race['circuitId']),(1168,'2026-11-01','mexico-city'))
  expected=['max-verstappen','lewis-hamilton','kimi-antonelli','charles-leclerc','lando-norris','george-russell','liam-lawson','gabriel-bortoleto','isack-hadjar','ryo-hirakawa','alexander-albon','carlos-sainz-jr','oscar-piastri','nico-hulkenberg','franco-colapinto','sergio-perez','pierre-gasly','arvid-lindblad','oliver-bearman','valtteri-bottas','lance-stroll','fernando-alonso']
  self.assertEqual([r['driverId'] for r in race['results']],expected)
  self.assertEqual([r['points'] for r in race['results'][:10]],[25,18,15,12,10,8,6,4,2,1])
  self.assertEqual((race['poleDriverId'],race['qualifyingResults'][0]['q3']),('lewis-hamilton','1:16.514'))
  self.assertEqual((race['fastestLapResults'][0]['driverId'],race['fastestLapResults'][0]['time'],race['fastestLapResults'][0]['lap']),('lewis-hamilton','1:19.268',50))
  self.assertEqual(season['championId'],'kimi-antonelli');self.assertEqual(season['constructorChampionId'],'mercedes')
  self.assertEqual([r['points'] for r in next(r for r in season['roundStandings'] if r['raceId']==1168)['driverStandings'][:6]],[380,261,259,250,245,221])
  self.assertEqual([r['points'] for r in next(r for r in season['roundStandings'] if r['raceId']==1168)['constructorStandings'][:4]],[630,504,382,365])
  with sqlite3.connect(ROOT/'research/archive.sqlite') as db:
   self.assertEqual(db.execute('select count(*) from archive_results where raceId=1168').fetchone()[0],22)
  self.assertTrue(any(r['raceId']==1168 for r in read('public/data/pitstops/2026.json')['rows']))

if __name__=='__main__':unittest.main(verbosity=2)
