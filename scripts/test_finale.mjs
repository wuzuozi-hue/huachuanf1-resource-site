import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=p=>JSON.parse(readFileSync('public/data/'+p+'.json','utf8'));
const season=read('seasons/2026'), races=season.races.slice(-3);
// F1 official results 1300, 1301, 1302 and 2026 driver/team standings, checked 2026-12-13.
assert.deepEqual(races.map(r=>r.date),['2026-11-21','2026-11-29','2026-12-06']);
assert.deepEqual(races.flatMap(r=>r.results.map(x=>[+x.driverNumber,+x.laps,x.points])),[[3,50,25],[1,50,18],[81,50,15],[12,50,12],[10,50,10],[43,50,8],[44,50,6],[55,50,4],[63,50,2],[16,50,1],[27,50,0],[5,50,0],[87,50,0],[30,50,0],[6,50,0],[51,50,0],[18,50,0],[77,50,0],[14,49,0],[41,19,0],[11,17,0],[23,0,0],[12,57,25],[63,57,18],[81,57,15],[3,57,12],[1,57,10],[44,57,8],[16,57,6],[6,57,4],[30,56,2],[5,56,1],[87,56,0],[27,56,0],[43,56,0],[10,56,0],[55,56,0],[51,56,0],[23,55,0],[11,55,0],[77,54,0],[14,34,0],[18,25,0],[41,12,0],[3,58,25],[81,58,18],[12,58,15],[63,58,12],[1,58,10],[44,58,8],[16,58,6],[6,58,4],[10,58,2],[87,58,1],[43,58,0],[27,58,0],[30,58,0],[55,57,0],[51,57,0],[14,57,0],[23,57,0],[18,57,0],[11,56,0],[5,36,0],[77,23,0],[41,0,0]]);
assert.deepEqual([...season.driverStandings,...season.constructorStandings].map(x=>x.points),[442,341,294,284,283,262,200,130,91,54,38,35,24,15,14,11,7,7,5,1,1,0,0,0,0,736,545,485,484,116,89,32,29,16,7,0]);
for(const race of races){
 assert(read('pitstops/2026').rows.some(x=>x.raceId===race.id));
 assert(read('circuits/'+race.circuitId).races.some(x=>x.id===race.id&&x.date===race.date));
 for(const row of race.results)for(const path of ['drivers/'+row.driverId,'constructors/'+row.constructorId])
 assert(read(path).results.some(x=>x.raceId===race.id&&x.driverId===row.driverId&&x.points===row.points));
}
console.log('PASS finale classifications and standings');
