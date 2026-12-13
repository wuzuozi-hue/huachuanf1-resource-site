import {useCallback,useEffect,useRef,useState} from 'react';
import {CalendarDays,Download,RefreshCw,ArrowUpRight} from 'lucide-react';
import {DataNote,type Context} from './context';
import {Section,Tag,useResource} from './components';
import type {Row} from './model';
import {CALENDAR_API,REFRESH_MS,calendarIcs,normalizeCalendar,remainingRaces,scheduleTime} from './live-calendar';
import {RaceWeekendHero,RaceChoiceCard} from './RaceWeekend';
import {WeekendTimetable} from './WeekendTimetable';
import './live-schedule.css';

const CACHE_KEY='apex-live-calendar-2026-v1';
function readCache(){try{return JSON.parse(localStorage.getItem(CACHE_KEY)||'null');}catch{return null;}}
function useCurrentCalendar(snapshot:Row|null){
 const [live,setLive]=useState<Row|null>(null),[busy,setBusy]=useState(false),[failed,setFailed]=useState(false),working=useRef(false);
 const refresh=useCallback(async()=>{
  if(!snapshot||working.current)return;working.current=true;setBusy(true);
  const controller=new AbortController(),timeout=window.setTimeout(()=>controller.abort(),12000);
  try{const response=await fetch(CALENDAR_API,{signal:controller.signal,cache:'no-store'});if(!response.ok)throw new Error(String(response.status));const value=normalizeCalendar(await response.json(),snapshot);setLive(value);setFailed(false);try{localStorage.setItem(CACHE_KEY,JSON.stringify(value));}catch{/* Storage is optional. */}}
  catch{setFailed(true);}finally{clearTimeout(timeout);working.current=false;setBusy(false);}
 },[snapshot]);
 useEffect(()=>{
  if(!snapshot)return;const cache=readCache();if(cache?.season===snapshot.season&&Array.isArray(cache.races))setLive({...cache,mode:'cached-api'});
  void refresh();const timer=setInterval(()=>{if(!document.hidden)void refresh();},REFRESH_MS),focus=()=>{if(!document.hidden)void refresh();};document.addEventListener('visibilitychange',focus);window.addEventListener('online',focus);
  return()=>{clearInterval(timer);document.removeEventListener('visibilitychange',focus);window.removeEventListener('online',focus);};
 },[snapshot,refresh]);
 return {calendar:live||snapshot,busy,failed,refresh};
}
function exportCalendar(races:Row[],season:number){const blob=new Blob([calendarIcs(races,season,new Date().toISOString())],{type:'text/calendar;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='F1-'+season+'-schedule.ics';a.click();setTimeout(()=>URL.revokeObjectURL(url),500);}
export function LiveSchedule(c:Context){
 const {data:snapshot,error}=useResource('/data/live-calendar.json'),{calendar,busy,failed,refresh}=useCurrentCalendar(snapshot);
 const [now,setNow]=useState(Date.now),[zone,setZone]=useState('Asia/Shanghai'),[selected,setSelected]=useState<number|null>(null),[all,setAll]=useState(false);
 useEffect(()=>{const tick=()=>setNow(Date.now()),timer=setInterval(tick,1000);document.addEventListener('visibilitychange',tick);return()=>{clearInterval(timer);document.removeEventListener('visibilitychange',tick);};},[]);
 if(!calendar)return <Section id="live-schedule" eyebrow="UPCOMING GRAND PRIX" title="实时赛程安排"><div className="calendar-loading">{error?'暂时无法读取赛历，可直接查看官方赛程。':'正在载入最新赛程…'} <a href="https://www.formula1.com/en/racing/2026" target="_blank" rel="noreferrer">F1官方赛历 ↗</a></div></Section>;
 const upcoming=remainingRaces(calendar.races||[],now),races=all?calendar.races||[]:upcoming,picked=races.find((r:Row)=>r.round===selected)||races[0];
 const api=calendar.mode==='live-api',cached=calendar.mode==='cached-api'||failed&&calendar.mode==='live-api';
 return <Section id="live-schedule" eyebrow="THE NEXT LIGHTS OUT" title="实时赛程安排" action={<button className="text-button calendar-refresh" onClick={()=>void refresh()} disabled={busy}><RefreshCw size={13} className={busy?'spin':''}/>{busy?'正在同步':'刷新赛程'}</button>}><div className="live-calendar">
 <div className="calendar-status"><div><Tag tone={api&&!failed?'green':'amber'}>{busy?'连接赛历源…':api&&!failed?'自动同步已连接':cached?'最近同步缓存':'官方赛历快照'}</Tag><span>{failed?'实时连接暂不可用，正在显示最近可用赛历。':'打开页面时及每5分钟自动检查更新。'}<br/>最近成功读取：{calendar.fetchedAt?scheduleTime(calendar.fetchedAt,'Asia/Shanghai',true):'见来源'}</span></div><a href={calendar.officialCalendarUrl||'https://www.formula1.com/en/racing/2026'} target="_blank" rel="noreferrer">F1官方赛程 <ArrowUpRight size={12}/></a></div>
 {picked&&<RaceWeekendHero race={picked} c={c} now={now} zone={zone}/>}
 <div className="calendar-toolbar"><label>时间显示<select aria-label="赛程显示时区" value={zone} onChange={e=>setZone(e.target.value)}><option value="Asia/Shanghai">北京时间（UTC+8）</option><option value="venue">赛事当地时间</option></select></label><button className="text-button" onClick={()=>setAll(!all)}>{all?'只看接下来的比赛':'查看全年赛历'}</button><button className="text-button" disabled={!races.length} onClick={()=>exportCalendar(races,calendar.season)}><Download size={13}/>下载赛程日历 .ics</button></div>
 {races.length?<><div className="gp-race-grid">{races.map((race:Row)=><RaceChoiceCard key={race.round} race={race} c={c} selected={picked?.round===race.round} onSelect={()=>{setSelected(race.round);document.getElementById('selected-race-weekend')?.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'});}} zone={zone}/>)}</div>
 {picked&&<WeekendTimetable race={picked} c={c} now={now} zone={zone} onZoneChange={setZone} calendarUrl={calendar.officialCalendarUrl}/>}</>:<div className="calendar-loading"><CalendarDays size={22}/><p>当前赛历中没有尚未开始的比赛。可展开全年赛历查看安排。</p></div>}
 <details className="gp-visual-credit"><summary>赛事视觉与主场身份说明</summary><p>国旗表示实际举办国，赛道轮廓来自F1DB；主场车队按车队国籍、本土车手按2026参赛者国籍匹配，均可点击查看档案。赛事及车队标志的商标权属于原权利人。<a href="/downloads/race-identity-sources.json" target="_blank" rel="noreferrer">视觉素材来源与版本 ↗</a></p></details>
 <DataNote>这里展示当前公布的赛程，比赛成绩档案截至 {c.index.meta.cutoff} {c.index.meta.latestEvent?.shortNameZh}。日期和时间随所选时区转换；“计划窗口”不代表实际结束时间。<a href={calendar.sourceUrl} target="_blank" rel="noreferrer">当前赛历来源 ↗</a> · 动态数据由Jolpica提供（<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noreferrer">CC BY-NC-SA 4.0</a>）。</DataNote></div></Section>;
}
