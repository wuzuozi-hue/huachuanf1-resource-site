import type {CSSProperties} from 'react';
import {ArrowUpRight,MapPin,ArrowRight} from 'lucide-react';
import {href,type Context} from './context';
import {DriverPhoto,TeamLogo} from './Media';
import {countdown,nextCalendarSession,scheduleTime} from './live-calendar';
import type {Row} from './model';
import identities from './race-identity.json';

export function raceIdentity(race:Row):Row{
 return (identities as Record<string,Row>)[race.circuitId]||{countryZh:race.raw?.Circuit?.Location?.country||'',displayCity:race.circuitName||race.name,accent:'#E55B51',dark:'#181E28',motif:'classic',iso3:'F1'};
}
const palette=(identity:Row)=>({'--gp-accent':identity.accent,'--gp-dark':identity.dark} as CSSProperties);
function Flag({identity}:{identity:Row}){return identity.flagUrl?<img className="gp-flag" src={identity.flagUrl} alt={identity.countryZh+'国旗'}/>:null;}
export function weekendDate(race:Row){
 const dates=(race.sessions||[]).filter((s:Row)=>s.start).map((s:Row)=>new Intl.DateTimeFormat('zh-CN',{timeZone:race.timezone||'UTC',month:'2-digit',day:'2-digit'}).format(new Date(s.start)));
 return dates.length?(dates[0]===dates.at(-1)?dates[0]:dates[0]+' — '+dates.at(-1)):race.date;
}

export function RaceWeekendHero({race,c,now,zone}:{race:Row,c:Context,now:number,zone:string}){
 const identity=raceIdentity(race),circuit=c.index.circuits.find(e=>e.id===race.circuitId),season=c.index.seasons.find(s=>s.year===2026);
 const teams=c.index.constructors.filter(e=>e.countryId===identity.countryId&&season?.constructorStandings?.some((s:Row)=>s.constructorId===e.id));
 const drivers=c.index.drivers.filter(e=>e.countryId===identity.countryId&&season?.driverStandings?.some((s:Row)=>s.driverId===e.id));
 const next=nextCalendarSession([race],now),tz=zone==='venue'?race.timezone||'UTC':zone,layout=circuit?.layouts?.find((l:Row)=>l.id===circuit.currentLayoutId)||circuit?.layouts?.[0];
 return <article id="selected-race-weekend" className={'gp-weekend motif-'+identity.motif+' country-'+identity.iso2} style={palette(identity)} aria-label={(race.zh||race.name)+'赛事专题'}>
  <div className="gp-weekend-top"><div><Flag identity={identity}/><span>{identity.countryZh} <b>/ {identity.iso3}</b></span></div><span>ROUND {String(race.round).padStart(2,'0')}<i/>2026</span><img src={c.brandMedia.siteBrand?.url||'/media/brand/f1-official.svg'} alt="F1"/></div>
  <div className="gp-weekend-main">
   <div className="gp-weekend-copy"><p className="gp-kicker">{identity.titleEn||race.name}</p><div className="gp-city" aria-hidden="true">{identity.displayCity}</div><h3>{race.zh||race.name}</h3><p className="gp-tagline">{identity.tagline}</p><p className="gp-venue"><MapPin size={13}/><a href={href('circuits',{id:race.circuitId})}>{c.name('circuits',race.circuitId)}</a><span>· 当地赛期 {weekendDate(race)}</span></p></div>
   <div className="gp-track-panel"><span className="gp-country-watermark" aria-hidden="true">{identity.iso3}</span>{identity.logoUrl&&<a className={'gp-event-mark '+(identity.logoTone||'')} href={identity.logoSourceUrl||identity.sourceUrl} target="_blank" rel="noreferrer"><img src={identity.logoUrl} alt={(identity.logoLabel||identity.cityZh+'赛事')+'标志'}/></a>}{circuit?.svgUrl&&<img className="gp-track-map" src={circuit.svgUrl} alt={c.name('circuits',race.circuitId)+'赛道布局图'}/>}<div className="gp-track-spec">{circuit?.lengthKm&&<span><strong>{Number(circuit.lengthKm).toFixed(3)}</strong> km</span>}{layout?.turns&&<span><strong>{layout.turns}</strong> 弯</span>}{circuit?.raceLapRecord&&<div className="gp-lap-record"><small>正赛最快圈 · 已收录布局</small><strong>{circuit.raceLapRecord.time}</strong><span>{(circuit.raceLapRecord.equalTimeDriverIds?.length?circuit.raceLapRecord.equalTimeDriverIds:[circuit.raceLapRecord.driverId]).map((id:string,i:number)=><span key={id}>{i?' / ':''}{c.link('drivers',id)}</span>)} · {circuit.raceLapRecord.date?.slice(0,4)}</span></div>}<a href={href('circuits',{id:race.circuitId})}>赛道档案 <ArrowUpRight size={12}/></a></div></div>
  </div>
  {(teams.length>0||drivers.length>0)&&<div className="gp-home-grid">
   {teams.length>0&&<div className="gp-home-group"><span className="gp-home-label">主场车队<small>按车队国籍</small></span><div className="gp-home-entries">{teams.map(team=><a className="gp-home-team" key={team.id} href={href('constructors',{id:team.id})}><TeamLogo id={team.id} media={c.brandMedia} name={c.name('constructors',team.id)} size="event"/><span>{c.name('constructors',team.id)}</span></a>)}</div></div>}
   {drivers.length>0&&<div className="gp-home-group"><span className="gp-home-label">本土车手<small>2026参赛者</small></span><div className="gp-home-entries">{drivers.map(driver=><a className="gp-home-driver" key={driver.id} href={href('drivers',{id:driver.id})}><DriverPhoto id={driver.id} media={c.brandMedia} name={c.name('drivers',driver.id)} size="event"/><span>{c.name('drivers',driver.id)}</span></a>)}</div></div>}
  </div>}
  <div className="gp-session-bar"><div><span className="gp-live-label"><i/>{next?'本站下一节赛事':'本站赛期'}</span><strong>{next?.label||'计划赛期已过'}</strong><p>{next?scheduleTime(next.start,tz):weekendDate(race)} · {zone==='venue'?'赛事当地时间':'北京时间'}</p></div><div className="gp-countdown"><span>{next?'距离计划开始 · 天 / 时:分:秒':'全年赛历 · 赛事档案'}</span><strong role="timer" aria-label="距本站下一节赛事计划开始">{next?countdown(next.start,now):'2026'}</strong></div></div>
 </article>;
}

export function RaceChoiceCard({race,c,selected,onSelect,zone}:{race:Row,c:Context,selected:boolean,onSelect:()=>void,zone:string}){
 const identity=raceIdentity(race),circuit=c.index.circuits.find(e=>e.id===race.circuitId);
 return <button className={'gp-race-card motif-'+identity.motif+' country-'+identity.iso2+(selected?' selected':'')} style={palette(identity)} onClick={onSelect} aria-pressed={selected} aria-label={(race.zh||race.name)+'，'+identity.countryZh+'，查看周末安排'}>
  <div className="gp-card-visual"><div className="gp-card-meta"><span>R{String(race.round).padStart(2,'0')}</span><Flag identity={identity}/>{race.sprint&&<b>SPRINT</b>}</div>{circuit?.svgUrl&&<img className="gp-card-track" src={circuit.svgUrl} alt=""/>}<div className="gp-card-city">{identity.displayCity}</div><span className="gp-card-country">{identity.countryZh} / {identity.iso3}</span></div>
  <div className="gp-card-body"><h4>{race.zh||race.name}<ArrowRight size={13}/></h4><p>当地赛期 {weekendDate(race)}</p><time dateTime={race.start}>{scheduleTime(race.start,zone==='venue'?race.timezone||'UTC':zone)}</time><small>正赛 · {zone==='venue'?'当地时间':'北京时间'}</small></div>
 </button>;
}
