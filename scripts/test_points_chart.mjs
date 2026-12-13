import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {buildPointsSeries,chartWindow,chartDomain,relativeSeries} from '../src/points-chart.ts';

let passed=0;
function check(name,run){run();passed++;process.stdout.write('PASS '+name+'\n');}
const series=(id,values)=>({id,name:id,color:'#c00',values:values.map(([round,points])=>({round,points}))});

check('Official 1988 discarded-score totals remain championship totals',()=>{
 const season=JSON.parse(readFileSync(new URL('../public/data/seasons/1988.json',import.meta.url),'utf8'));
 const rows=buildPointsSeries(season.driverStandings,season.roundStandings,id=>id);
 assert.equal(rows.length,5);
 assert.equal(rows[0].id,'ayrton-senna');
 assert.equal(rows.find(row=>row.id==='ayrton-senna').values.at(-1).points,90);
 assert.equal(rows.find(row=>row.id==='alain-prost').values.at(-1).points,87);
 const gross=season.races.flatMap(race=>race.results||[]).filter(result=>result.driverId==='alain-prost').reduce((total,result)=>total+Number(result.points||0),0);
 assert.equal(gross,105);
 assert.notEqual(rows.find(row=>row.id==='alain-prost').values.at(-1).points,gross);
});
check('Absent standings differ from genuine zero and negative deductions',()=>{
 const rows=buildPointsSeries([{driverId:'a',position:1},{driverId:'b',position:2}],[{round:1,driverStandings:[{driverId:'a',points:0}]},{round:2,driverStandings:[{driverId:'a',points:-2},{driverId:'b',points:null}]},{round:3}],id=>id);
 assert.deepEqual(rows[0].values.map(value=>value.points),[0,-2,null]);
 assert.deepEqual(rows[1].values.map(value=>value.points),[null,null,null]);
});
check('Recent rounds are unique and bounded ranges take precedence',()=>{
 const rows=[series('a',[[9,10],[1,0],[8,8],[3,3],[5,5],[4,4],[2,2],[7,7],[6,6]]),series('b',[[8,5],[10,null]])];
 assert.deepEqual(chartWindow(rows,'recent'),[5,6,7,8,9,10]);
 assert.deepEqual(chartWindow(rows,'full'),[1,2,3,4,5,6,7,8,9,10]);
 assert.deepEqual(chartWindow(rows,'recent',2,4),[2,3,4]);
 assert.deepEqual(chartWindow(rows,'full',4,2),[2,3,4]);
 assert.deepEqual(chartWindow(rows,'full',20,22),[]);
});
check('Relative differences use matching rounds and preserve reference gaps',()=>{
 const rows=[series('leader',[[1,5],[2,null],[4,20]]),series('rival',[[1,0],[2,12],[3,18],[4,21.5],[5,null]])];
 const relative=relativeSeries(rows,'leader');
 assert.deepEqual(relative[0].values.map(value=>value.points),[0,null,0]);
 assert.deepEqual(relative[1].values.map(value=>value.points),[-5,null,null,1.5,null]);
 assert.equal(rows[1].values[0].points,0);
 assert.ok(relativeSeries(rows,'absent').every(row=>row.values.every(value=>value.points===null)));
});
check('Tight fractional and negative domains include every actual point',()=>{
 for(const values of [[289,291,298.5],[0.1,0.15,0.175],[-25,-4,-0.5],[-1.5,0,1.5],[20.5,20.5],[0,0],[]]){
  const domain=chartDomain(values);
  assert.ok(domain.max>domain.min,JSON.stringify(domain));
  assert.ok(domain.step>0);
  assert.ok(domain.ticks.length>=2&&domain.ticks.length<=7,JSON.stringify(domain));
  assert.equal(domain.ticks[0],domain.min);
  assert.equal(domain.ticks.at(-1),domain.max);
  for(const value of values)assert.ok(value>=domain.min&&value<=domain.max,JSON.stringify({value,domain}));
 }
 assert.ok(chartDomain([289,298]).min>0);
 assert.equal(chartDomain([289,298],true).min,0);
 assert.equal(chartDomain([-10,-3],true).max,0);
});
check('One-sign totals do not waste space across zero after padding',()=>{
 const positive=chartDomain([18,340]);
 assert.ok(positive.min>=0);
 assert.ok(positive.min<=18&&positive.max>=340);
 const negative=chartDomain([-340,-18]);
 assert.ok(negative.max<=0);
 assert.ok(negative.min<=-340&&negative.max>=-18);
 assert.ok(chartDomain([289,298]).min>0);
 assert.ok(chartDomain([-298,-289]).max<0);
 assert.equal(chartDomain([0,0],true).min,0);
 assert.equal(chartDomain([0,0],true).max,1);
 const crossing=chartDomain([-18,340]);
 assert.ok(crossing.min<=-18&&crossing.max>=340);
});
check('Final classification selects top five without mutating input order',()=>{
 const drivers=[{driverId:'six',position:6},{driverId:'three',position:3},{driverId:'one',position:1},{driverId:'five',position:5},{driverId:'two',position:2},{driverId:'four',position:4}];
 assert.deepEqual(buildPointsSeries(drivers,[],id=>'Name '+id).map(row=>row.id),['one','two','three','four','five']);
 assert.equal(drivers[0].driverId,'six');
});
process.stdout.write(passed+' points-chart checks passed.\n');
