"""Check round 20 against FIA final classification and championship points."""
import json
import sqlite3
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text(encoding='utf8'))

class Brazil2026(unittest.TestCase):
 def test_final_race_and_propagation(self):
  season=read('public/data/seasons/2026.json');race=season['races'][19];snapshot=season['roundStandings'][19]
  self.assertEqual((race['id'],race['date'],race['circuitId']),(1169,'2026-11-08','interlagos'))
  names=['lando-norris','max-verstappen','isack-hadjar','george-russell','kimi-antonelli','oscar-piastri','liam-lawson','charles-leclerc','lewis-hamilton','nico-hulkenberg','arvid-lindblad','fernando-alonso','franco-colapinto','pierre-gasly','alexander-albon','gabriel-bortoleto','oliver-bearman','sergio-perez','carlos-sainz-jr','rafael-camara','lance-stroll','valtteri-bottas']
  self.assertEqual([r['driverId'] for r in race['results']],names)
  self.assertEqual([r['points'] for r in race['results'][:10]],[25,18,15,12,10,8,6,4,2,1])
  self.assertEqual((race['poleDriverId'],race['qualifyingResults'][0]['q3']),('lando-norris','1:27.470'))
  self.assertEqual((race['fastestLapResults'][0]['driverId'],race['fastestLapResults'][0]['time'],race['fastestLapResults'][0]['lap']),('kimi-antonelli','1:12.689',55))
  self.assertEqual(race['sprintResults'],[])
  self.assertEqual(season['championId'],'kimi-antonelli');self.assertEqual(season['constructorChampionId'],'mercedes')
  self.assertEqual([r['points'] for r in snapshot['driverStandings'][:6]],[390,279,262,261,249,246])
  self.assertEqual([r['points'] for r in snapshot['constructorStandings'][:4]],[652,510,415,398])
  for row in race['results']:
   self.assertTrue(any(r['raceId']==1169 and r['points']==row['points'] for r in read('public/data/drivers/'+row['driverId']+'.json')['results']))
   self.assertTrue(any(r['raceId']==1169 and r['driverId']==row['driverId'] for r in read('public/data/constructors/'+row['constructorId']+'.json')['results']))
  self.assertTrue(any(r['id']==1169 for r in read('public/data/circuits/interlagos.json')['races']))
  with sqlite3.connect(ROOT/'research/archive.sqlite') as db:self.assertEqual(db.execute('select count(*) from archive_results where raceId=1169').fetchone()[0],22)
  self.assertTrue(any(r['raceId']==1169 for r in read('public/data/pitstops/2026.json')['rows']))

if __name__=='__main__':unittest.main(verbosity=2)
