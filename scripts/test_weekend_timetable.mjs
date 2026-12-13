import assert from 'node:assert/strict';
import {readFileSync,mkdirSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';

// Test date presentation without starting a browser or contacting a live feed.
const require=createRequire(import.meta.url),root=path.resolve(import.meta.dirname,'..');
const viteRequire=createRequire(require.resolve('vite/package.json')),{buildSync}=viteRequire('esbuild');
const output=path.join(root,'.sites-runtime','qa','weekend-timetable.cjs');
mkdirSync(path.dirname(output),{recursive:true});
buildSync({entryPoints:[path.join(root,'src/WeekendTimetable.tsx')],outfile:output,bundle:true,platform:'node',format:'cjs',packages:'external',jsx:'automatic',logLevel:'silent'});
const {WeekendTimetable}=require(output);
const read=file=>JSON.parse(readFileSync(path.join(root,file),'utf8'));
const calendar=read('public/data/live-calendar.json'),index=read('public/data/index.json');
const context={index,brandMedia:{},name:(_type,id)=>index.circuits.find(c=>c.id===id)?.name||id};
const usa=calendar.races.find(r=>r.circuitId==='austin');
const render=(race,zone='Asia/Shanghai')=>renderToStaticMarkup(React.createElement(WeekendTimetable,{race,c:context,zone,now:Date.parse('2026-10-22T00:00:00Z'),onZoneChange:()=>{},calendarUrl:calendar.officialCalendarUrl}));
const dates=html=>[...html.matchAll(/<time datetime="([^"]+)"><strong>/gi)].map(m=>m[1]);
const text=html=>html.replace(/<[^>]*>/g,' ').replace(/\s+/g,' ');
let passed=0;
function check(name,run){run();passed++;process.stdout.write('PASS '+name+'\n');}

check('All published weekends render every session exactly once',()=>{
 for(const race of calendar.races){const html=render(race);assert.equal((html.match(/class="programme-session stage-/g)||[]).length,race.sessions.length,race.circuitId);}
});
check('USA dates group by Beijing day across midnight',()=>{
 const html=render(usa);assert.deepEqual(dates(html),['2026-10-24','2026-10-25','2026-10-26']);
 assert.match(text(html),/第一次练习赛|一练/);assert.match(text(html),/01:30/);
});
check('Venue time switches the programme to the correct local days',()=>{
 const html=render(usa,'venue');assert.deepEqual(dates(html),['2026-10-23','2026-10-24','2026-10-25']);
 assert.match(text(html),/12:30/);assert.match(text(html),/America\/Chicago/);
});
check('A session end on the following local day displays its date',()=>{
 const race={...usa,sessions:[{key:'qualifying',label:'排位赛',start:'2026-10-24T04:30:00Z',end:'2026-10-24T05:30:00Z'}]};
 assert.match(text(render(race,'venue')),/至 10\/24 00:30/);
});
check('Unknown start times are not assigned a clock time or converted date',()=>{
 const html=render({...usa,sessions:[{key:'race',label:'正赛',start:null,end:null,date:'2026-10-25',datePrecision:'day'}]});
 assert.deepEqual(dates(html),[]);assert.match(text(html),/准确时间待公布/);assert.match(text(html),/日期待公布/);
 assert.doesNotMatch(html,/<time datetime=/i);
});
check('Sprint qualifying and sprint remain separate sessions',()=>{
 const race=calendar.races.find(r=>r.sessions.some(s=>s.key==='sprint-qualifying')&&r.sessions.some(s=>s.key==='sprint'));
 assert.ok(race,'A published sprint weekend is required');const html=render(race);
 assert.equal((html.match(/class="programme-session stage-sprint-qualifying/g)||[]).length,1);
 assert.equal((html.match(/class="programme-session stage-sprint(?: |")/g)||[]).length,1);
 assert.match(text(html),/SPRINT QUALIFYING/);
});
process.stdout.write(passed+' weekend-programme checks passed.\n');
