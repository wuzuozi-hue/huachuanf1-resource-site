import type {CSSProperties} from 'react';
import {ArrowUpRight,Clock3,Flag,Gauge,MapPin,Timer,Trophy} from 'lucide-react';
import {href,type Context} from './context';
import type {Row} from './model';
import {countdown,localDate,nextCalendarSession} from './live-calendar';
import {raceIdentity} from './RaceWeekend';

const stages:Record<string,{code:string,english:string,icon:typeof Flag}>={
 fp1:{code:'FP1',english:'FREE PRACTICE 01',icon:Gauge},
 fp2:{code:'FP2',english:'FREE PRACTICE 02',icon:Gauge},
 fp3:{code:'FP3',english:'FREE PRACTICE 03',icon:Gauge},
 qualifying:{code:'QUALI',english:'QUALIFYING',icon:Timer},
 'sprint-qualifying':{code:'SQ',english:'SPRINT QUALIFYING',icon:Timer},
 sprint:{code:'SPRINT',english:'SPRINT',icon:Trophy},
 race:{code:'RACE',english:'GRAND PRIX',icon:Flag}
};
function clock(instant:string,zone:string){return new Intl.DateTimeFormat('zh-CN',{timeZone:zone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(instant));}
function weekday(instant:string,zone:string){return new Intl.DateTimeFormat('zh-CN',{timeZone:zone,weekday:'short'}).format(new Date(instant));}
function endLabel(session:Row,zone:string){
 if(!session.end)return null;
 const endDate=localDate(session.end,zone),startDate=session.start?localDate(session.start,zone):null;
 return (endDate!==startDate?endDate.slice(5).replace('-','/')+' ':'')+clock(session.end,zone);
}

export function WeekendTimetable({race,c,now,zone,onZoneChange,calendarUrl}:{race:Row,c:Context,now:number,zone:string,onZoneChange:(zone:string)=>void,calendarUrl:string}){
 const identity=raceIdentity(race),circuit=c.index.circuits.find(e=>e.id===race.circuitId),tz=zone==='venue'?race.timezone||'UTC':zone;
 const next=nextCalendarSession([race],now),groups=new Map<string,Row[]>();
 for(const session of race.sessions||[]){const key=session.start?localDate(session.start,tz):'pending';if(!groups.has(key))groups.set(key,[]);groups.get(key)!.push(session);}
 const dates=[...groups.keys()].filter(date=>date!=='pending'),knownDates=dates.length?dates[0].slice(5).replace('-','.')+' — '+dates.at(-1)!.slice(5).replace('-','.'):'日期待公布';
 return <section id="race-weekend-timetable" className={'weekend-programme country-'+identity.iso2} style={{'--gp-accent':identity.accent,'--gp-dark':identity.dark} as CSSProperties} aria-label={(race.zh||race.name)+'周末时间表'}>
  <header className="programme-header">
   <div className="programme-topline"><div>{identity.flagUrl&&<img className="gp-flag" src={identity.flagUrl} alt={identity.countryZh+'国旗'}/>}<span>{identity.countryZh} / {identity.iso3}</span><b>ROUND {String(race.round).padStart(2,'0')}</b></div><a href={race.officialUrl||calendarUrl} target="_blank" rel="noreferrer">赛事官方页面 <ArrowUpRight size={12}/></a></div>
   <div className="programme-heading"><div><span className="programme-eyebrow">RACE WEEKEND / {knownDates}</span><h3>{race.zh||race.name}<span>周末安排</span></h3><p><MapPin size={12}/><a href={href('circuits',{id:race.circuitId})}>{c.name('circuits',race.circuitId)}</a><span>{identity.tagline}</span></p></div><div className="programme-header-art" aria-hidden="true"><span>{identity.iso3}</span>{circuit?.svgUrl&&<img className="programme-track" src={circuit.svgUrl} alt=""/>}{identity.logoUrl?<img className="programme-venue-mark" src={identity.logoUrl} alt=""/>:<img className="programme-f1-mark" src={c.brandMedia.siteBrand?.url||'/media/brand/f1-official.svg'} alt=""/>}</div></div>
  </header>
  <div className="programme-controls"><div className="programme-zone-switch" role="group" aria-label="周末安排显示时区"><Clock3 size={13}/><button aria-pressed={zone==='Asia/Shanghai'} onClick={()=>onZoneChange('Asia/Shanghai')}>北京时间 <span>UTC+8</span></button><button aria-pressed={zone==='venue'} onClick={()=>onZoneChange('venue')}>当地时间</button></div><span className="programme-session-total">{dates.length>0&&<><b>{dates.length}</b> 个赛程日 <i/></>}<b>{(race.sessions||[]).length}</b> 节赛事</span></div>
  <div className="programme-days">{[...groups].map(([date,sessions])=><div className="programme-day" key={date}>
   <div className="programme-date">{date==='pending'?<span>时间待公布</span>:<><time dateTime={date}><strong>{date.slice(8)}</strong><span>{Number(date.slice(5,7))}月 · {weekday(sessions[0].start,tz)}</span></time><small>{date.slice(0,4)}</small></>}</div>
   <ol aria-label={date==='pending'?'时间待公布的赛事':date+'赛事安排'}>{sessions.map((session:Row,index:number)=>{
    const stage=stages[session.key]||{code:session.key.toUpperCase(),english:'SESSION',icon:Clock3},Icon=stage.icon,isNext=next?.key===session.key,passed=!!session.start&&Date.parse(session.start)<now,end=endLabel(session,tz);
    return <li key={session.key+'-'+index} className={'programme-session stage-'+session.key+(isNext?' is-next':'')}>
     <div className="programme-stage"><Icon size={16}/><span>{stage.code}</span></div>
     <div className="programme-session-title"><span className="programme-session-en">{stage.english}</span><h4>{session.label}{isNext&&<span className="programme-next-label"><i/>下一节</span>}</h4><p>{isNext?<><span>距计划开始</span><span className="programme-inline-timer" role="timer" aria-label="周末时间表下一节赛事倒计时">{countdown(session.start,now)}</span></>:passed?'计划开赛时间已过':session.start?'已公布安排':'准确时间待公布'}</p></div>
     <div className="programme-session-time"><time dateTime={session.start||undefined}>{session.start?clock(session.start,tz):'待公布'}</time>{end?<small>至 {end}<span>计划窗口</span></small>:session.start?<small>{weekday(session.start,tz)} · {date.slice(5).replace('-','/')}</small>:<small>以官方更新为准</small>}</div>
    </li>;
   })}</ol>
  </div>)}</div>
  <footer className="programme-footer"><span><Clock3 size={11}/>{zone==='venue'?'赛事当地时间 · '+tz:'北京时间 · UTC+8'}</span><span>已公布的计划时间 · 安排可能调整</span></footer>
 </section>;
}
