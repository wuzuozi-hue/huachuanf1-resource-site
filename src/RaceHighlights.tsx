import type {Context} from './context';
import type {Row} from './model';
import {DriverPhoto} from './Media';
import {useResource} from './components';

export function RaceHighlights({c,race}:{c:Context,race:Row}){
 const {data}=useResource('/data/race-references.json');
 const ref=data?.[race.id];
 const fast:Row[]=ref?.laps?.length?ref.laps:race.results.filter((x:Row)=>x.fastestLap);
 const podium=race.results.filter((x:Row)=>x.position>=1&&x.position<=3);
 return <section className="race-highlights">
 <h2>正赛领奖台</h2>
 <div className="finish-grid">{[1,2,3].map(position=>{
 const group=podium.filter((x:Row)=>x.position===position);
 const color=['#edcf8b','#c7d8e9','#d59e7c'][position-1];
 return <article key={position} style={{borderTopColor:color}}>
 {group.length?group.map((d:Row)=><div key={d.driverId+d.driverNumber} className="finish-row"><b style={{color}}>P{position}</b>
 <DriverPhoto id={d.driverId} name={c.name('drivers',d.driverId)} media={c.brandMedia}/>
 <div>{c.link('drivers',d.driverId)}<small>{c.link('constructors',d.constructorId)}</small></div></div>):'名次待核'}</article>
 })}</div>
 <div className="lap-strip"><strong>正赛最快圈</strong>
 {fast.length?fast.map((f,i)=><span key={i}>{c.link('drivers',f.driverId)}　<b>{f.time||'圈速待核'}</b>{f.lap&&' · 第 '+f.lap+' 圈'}</span>):'暂无可核记录'}
 <a href={ref?.url||'https://www.formula1.com/en/results/'+race.year+'/races'} target="_blank" rel="noreferrer">{ref?.url?'F1 官方分站赛果':'F1 官方赛季赛果'}</a></div><small>领奖台与圈速来自 <a href={c.index.meta.source}>F1DB v{c.index.meta.version}</a>，官方链接供对照。</small>
 {race.id===913&&<p className="finish-note">日期差异 · F1 旧档案列为 10 月 21 日，本站采用 F1DB 的 10 月 12 日，保留原文供核对。</p>}
 {race.id===1172&&<p className="finish-note">诺里斯因驶离赛道获利被罚 5 秒，罚时已计入成绩。FIA 第 63 号文件注明迈凯伦已提交上诉意向。 <a href="https://www.fia.com/system/files/decision-document/2026_abu_dhabi_grand_prix_-_final_race_classification.pdf">FIA 最终分类</a>　<a href="https://www.fia.com/system/files/decision-document/2026_abu_dhabi_grand_prix_-_championship_points.pdf">FIA 积分文件</a></p>}
 </section>
}
