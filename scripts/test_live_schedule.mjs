import assert from 'node:assert/strict';
import {utcStart,localDate,normalizeCalendar,nextCalendarSession,remainingRaces,calendarIcs,countdown} from '../src/live-calendar.ts';

const snapshot={season:2026,officialCalendarUrl:'https://www.formula1.com/en/racing/2026',races:[{round:21,name:'Las Vegas Grand Prix',zh:'拉斯维加斯大奖赛',circuitId:'las-vegas',timezone:'America/Los_Angeles',officialUrl:'https://www.formula1.com/en/racing/2026/las-vegas',sessions:[{key:'race',start:'2026-11-22T04:00:00.000Z',end:'2026-11-22T06:00:00.000Z'}]}]};
const entry={round:'21',raceName:'Las Vegas Grand Prix',date:'2026-11-22',time:'04:00:00Z',Circuit:{circuitId:'vegas'},FirstPractice:{date:'2026-11-20',time:'00:30:00Z'},Qualifying:{date:'2026-11-21',time:'04:00:00Z'}};
const envelope=entries=>({MRData:{RaceTable:{season:'2026',Races:entries}}});
let passed=0;
function check(name,run){run();passed++;process.stdout.write('PASS '+name+'\n');}
check('UTC and venue date stay distinct across midnight',()=>{
 assert.equal(localDate('2026-11-22T04:00:00Z','America/Los_Angeles'),'2026-11-21');
 assert.equal(localDate('2026-11-22T04:00:00Z','Asia/Shanghai'),'2026-11-22');
 const calendar=normalizeCalendar(envelope(Array.from({length:5},()=>entry)),snapshot);
 assert.equal(calendar.races[0].date,'2026-11-21');assert.equal(calendar.races[0].rawUtcDate,'2026-11-22');
});
check('Missing time is never filled from local computer timezone',()=>{assert.equal(utcStart({date:'2026-11-22'}),null);assert.equal(utcStart({date:'2026-11-22',time:'04:00:00'}),null);});
check('Other seasons and malformed feeds are rejected',()=>{assert.throws(()=>normalizeCalendar({MRData:{RaceTable:{season:2027,Races:Array(23).fill(entry)}}},snapshot));assert.throws(()=>normalizeCalendar({},snapshot));});
check('A shifted start does not retain an obsolete official end',()=>{const rows=normalizeCalendar(envelope(Array.from({length:5},()=>({...entry,time:'05:00:00Z'}))),snapshot).races;assert.equal(rows[0].sessions.find(s=>s.key==='race').end,null);});
check('Next session includes practice and calendar selection expires by published window',()=>{
 const race={...snapshot.races[0],start:'2026-11-22T04:00:00Z',date:'2026-11-21',sessions:[{key:'fp1',start:'2026-11-20T00:30:00Z'},{key:'race',start:'2026-11-22T04:00:00Z',end:'2026-11-22T06:00:00Z'}]};
 assert.equal(nextCalendarSession([race],Date.parse('2026-11-19T00:00:00Z')).key,'fp1');assert.equal(remainingRaces([race],Date.parse('2026-11-22T05:00:00Z')).length,1);assert.equal(remainingRaces([race],Date.parse('2026-11-22T06:01:00Z')).length,0);
});
check('ICS contains UTC events and folds Chinese text by UTF-8 octets',()=>{
 const calendar=normalizeCalendar(envelope(Array.from({length:5},()=>entry)),snapshot),ics=calendarIcs([calendar.races[0]],2026,'2026-10-18T00:00:00Z');
 assert.ok(ics.includes('DTSTART:20261122T040000Z'));assert.ok(ics.includes('DTEND:20261122T060000Z'));assert.equal((ics.match(/BEGIN:VEVENT/g)||[]).length,3);assert.ok(ics.includes('\r\n '));for(const line of ics.split('\r\n'))assert.ok(Buffer.byteLength(line,'utf8')<=75,line);
});
check('Second countdown rolls over days and minutes without becoming negative',()=>{
 const start='2026-10-24T01:30:00Z',end=Date.parse(start);
 assert.equal(countdown(start,end-86401000),'1天 00:00:01');
 assert.equal(countdown(start,end-86400000),'1天 00:00:00');
 assert.equal(countdown(start,end-59999),'0天 00:01:00');
 assert.equal(countdown(start,end-58999),'0天 00:00:59');
 assert.equal(countdown(start,end-1),'0天 00:00:01');
 assert.equal(countdown(start,end+1),'0天 00:00:00');
});
process.stdout.write(passed+' live-calendar checks passed.\n');
