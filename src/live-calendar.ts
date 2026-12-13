import type {Row} from './model';
export const CALENDAR_API='https://api.jolpi.ca/ergast/f1/2026/races/?limit=100';
export const REFRESH_MS=300000;
const circuitIds:Record<string,string>={americas:'austin',rodriguez:'mexico-city',vegas:'las-vegas',losail:'lusail',yas_marina:'yas-marina',albert_park:'melbourne',red_bull_ring:'spielberg',marina_bay:'marina-bay',madrid:'madring'};
const fields=[['FirstPractice','fp1','一练'],['SecondPractice','fp2','二练'],['ThirdPractice','fp3','三练'],['SprintQualifying','sprint-qualifying','冲刺排位赛'],['SprintShootout','sprint-qualifying','冲刺排位赛'],['Sprint','sprint','冲刺赛'],['Qualifying','qualifying','排位赛']] as const;
export function utcStart(value:Row):string|null{
 if(!/^\d{4}-\d{2}-\d{2}$/.test(value?.date||'')||!/(Z|[+-]\d{2}:?\d{2})$/.test(value?.time||''))return null;
 const time=Date.parse(value.date+'T'+value.time);return Number.isFinite(time)?new Date(time).toISOString():null;
}
export function localDate(instant:string,zone:string){const parts=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date(instant));return ['year','month','day'].map(k=>parts.find(p=>p.type===k)?.value||'').join('-');}
export function scheduleTime(instant:string|null,zone:string,withYear=false){return instant?new Intl.DateTimeFormat('zh-CN',{timeZone:zone,...(withYear?{year:'numeric'}:{}),month:'2-digit',day:'2-digit',weekday:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(instant)):'时间待公布';}
export function normalizeCalendar(raw:Row,snapshot:Row):Row{
 const table=raw?.MRData?.RaceTable,items=table?.Races;
 if(String(table?.season)!==String(snapshot.season)||!Array.isArray(items)||items.length<5)throw new Error('赛历年份或数据结构不符');
 const races=items.map((r:Row)=>{
  const id=circuitIds[r.Circuit?.circuitId]||r.Circuit?.circuitId?.replaceAll('_','-');
  const base=(snapshot.races||[]).find((b:Row)=>b.circuitId===id||b.name===r.raceName)||{},timezone=base.timezone||'UTC',start=utcStart(r);
  const session=(v:Row,key:string,label:string)=>{const time=utcStart(v),old=(base.sessions||[]).find((s:Row)=>s.key===key),same=time&&old?.start&&Date.parse(old.start)===Date.parse(time);return {key,label,start:time,end:same?old.end||null:null,datePrecision:time?'minute':'day',date:v.date,sourceUrl:CALENDAR_API,startSourceUrl:CALENDAR_API,endSourceUrl:same&&old.end?old.endSourceUrl||old.sourceUrl:null,endKind:same&&old.end?'scheduled-window':null};};
  const sessions=fields.filter(([field])=>r[field]).map(([field,key,label])=>session(r[field],key,label));sessions.push(session(r,'race','正赛'));sessions.sort((a,b)=>(a.start?Date.parse(a.start):Infinity)-(b.start?Date.parse(b.start):Infinity));
  return {...base,round:Number(r.round),name:base.name||r.raceName,circuitId:base.circuitId||id,timezone,start,date:start?localDate(start,timezone):r.date,rawUtcDate:r.date,sprint:!!r.Sprint,sessions,sourceUrl:CALENDAR_API,officialUrl:base.officialUrl||snapshot.officialCalendarUrl};
 });
 return {...snapshot,races,fetchedAt:new Date().toISOString(),sourceUrl:CALENDAR_API,mode:'live-api'};
}
export function remainingRaces(races:Row[],now:number){return races.filter(r=>r.start?Date.parse(r.start)>=now||(r.sessions||[]).some((s:Row)=>s.end&&Date.parse(s.end)>=now):r.date>=localDate(new Date(now).toISOString(),r.timezone||'UTC')).sort((a,b)=>String(a.start||a.date).localeCompare(String(b.start||b.date)));}
export function nextCalendarSession(races:Row[],now:number){return races.flatMap(r=>(r.sessions||[]).filter((s:Row)=>s.start&&Date.parse(s.start)>now).map((s:Row)=>({...s,race:r}))).sort((a:Row,b:Row)=>Date.parse(a.start)-Date.parse(b.start))[0]||null;}
export function countdown(instant:string,now:number){const seconds=Math.max(0,Math.ceil((Date.parse(instant)-now)/1000)),pad=(n:number)=>String(n).padStart(2,'0');return Math.floor(seconds/86400)+'天 '+pad(Math.floor(seconds%86400/3600))+':'+pad(Math.floor(seconds%3600/60))+':'+pad(seconds%60);}
function icsText(v:unknown){return String(v||'').replaceAll('\\','\\\\').replaceAll('\n','\\n').replaceAll(',','\\,').replaceAll(';','\\;');}
function icsDate(v:string){return new Date(v).toISOString().replaceAll('-','').replaceAll(':','').replace(/\.\d{3}Z$/,'Z');}
function foldLine(v:string){let line='',lines:string[]=[];for(const char of v){if(new TextEncoder().encode(line+char).length>75){lines.push(line);line=' '+char;}else line+=char;}lines.push(line);return lines.join('\r\n');}
export function calendarIcs(races:Row[],season:number,stamp:string){
 const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//APEX ARCHIVE//F1 Calendar//ZH-CN','CALSCALE:GREGORIAN','METHOD:PUBLISH','X-WR-CALNAME:'+season+' F1赛程','X-WR-CALDESC:Jolpica-F1 data CC BY-NC-SA 4.0; official sources linked per event'];
 for(const r of races)for(const s of r.sessions||[]){if(!s.start)continue;lines.push('BEGIN:VEVENT','UID:'+season+'-'+r.round+'-'+s.key+'@apex-archive','DTSTAMP:'+icsDate(stamp),'DTSTART:'+icsDate(s.start));if(s.end)lines.push('DTEND:'+icsDate(s.end));lines.push('SUMMARY:'+icsText((r.zh||r.name)+' · '+s.label),'DESCRIPTION:'+icsText('公布的计划时间。时间可能调整；请查看赛事官方赛程。\n来源：'+(s.sourceUrl||r.sourceUrl||'')+(s.endSourceUrl?'\n计划窗口来源：'+s.endSourceUrl:'')),'LOCATION:'+icsText(r.circuitName||r.circuitId),'URL:'+(r.officialUrl||''),'END:VEVENT');}
 lines.push('END:VCALENDAR');return lines.map(foldLine).join('\r\n')+'\r\n';
}
