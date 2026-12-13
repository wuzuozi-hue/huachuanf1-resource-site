import {useEffect,useState} from 'react';
import {ArrowRight,ArrowUpRight,Flag,Layers3,MoveUpRight} from 'lucide-react';
import {PageTitle} from './components';
import {DriverPhoto,PhotoCredit} from './Media';
import {href,persistFilters,type Context} from './context';
import {fmt,type Row} from './model';
import './design-reference.css';

const options=[
 {id:'obsidian',code:'01',name:'曜石红 · 竞速编辑部',en:'OBSIDIAN / RACE EDITORIAL',description:'深黑、暖白与克制的赛车红。大幅主视觉、清晰分区，强调速度与赛季故事。',colors:['#0b0d10','#edece7','#ef4439'],heading:<>历史的速度，<br/>依然在场。</>},
 {id:'platinum',code:'02',name:'铂银蓝 · 技术图谱',en:'PLATINUM / TECHNICAL ATLAS',description:'铂银底、墨蓝字与工程网格。赛道线稿、留白和数据纵列，适合长时间查资料。',colors:['#edf1f4','#102c41','#3b7c98'],heading:<>每一圈，<br/>都可追溯。</>},
 {id:'midnight',code:'03',name:'午夜金 · 冠军典藏',en:'MIDNIGHT / CHAMPIONS CLUB',description:'午夜海军蓝、香槟金与历史肖像。更像赛车品牌画册，突出人物、冠军与经典时刻。',colors:['#101c29','#e9d3a4','#e8edf0'],heading:<>属于时代，<br/>也属于传奇。</>}
];

export default function DesignReference(c:Context){
 const [choice,setChoice]=useState(c.current.params.get('style')||'midnight');
 const linkedStyle=c.current.params.get('style')||'midnight';
 useEffect(()=>setChoice(linkedStyle),[linkedStyle]);
 const active=options.find(o=>o.id===choice)||options[0];
 const season=c.index.seasons.find(s=>s.year===2026),standings=(season?.driverStandings||[]).slice(0,3);
 const circuit=c.index.circuits.find(s=>s.id==='marina-bay');
 const champions=c.index.drivers.filter(d=>Number(d.championships)>0).length;
 const photo=c.brandMedia.drivers?.['michael-schumacher'];
 return <div className="design-reference"><PageTitle eyebrow="DESIGN STUDIES / MIDNIGHT SELECTED" title="午夜金，成为主调。" description="正式网站已采用第三款「午夜金 · 冠军典藏」。这里保留三套方案，供对照参考；切换不会改变正式网站主题。"/>
  <div className="design-options">{options.map(o=><button key={o.id} onClick={()=>{setChoice(o.id);persistFilters({style:o.id});}} aria-pressed={active.id===o.id} className={'design-option '+o.id+(active.id===o.id?' is-selected':'')}>
   <div className="design-option-thumb" aria-hidden="true"><span>F1</span><i/><b>{o.code}</b><div className="design-option-lines"><em/><em/><em/></div></div>
   <div className="design-option-title"><span>{o.code}</span><h2>{o.name}</h2><MoveUpRight size={17}/></div><p>{o.description}</p><div className="design-swatches">{o.colors.map(color=><span key={color} style={{background:color}}/>)}<small>{active.id===o.id?'正在预览':'点击查看完整参考'}</small></div>
  </button>)}</div>
  <div className="reference-heading"><div><span className="eyebrow">LIVE LAYOUT STUDY</span><h2>{active.name}</h2></div><span>DESKTOP / MOBILE · 独立参考</span></div>
  <article className={'reference-canvas '+active.id}>
   <header className="reference-masthead"><a href={href('overview')} className="reference-logo"><img src="/media/brand/f1-official.svg" alt="F1"/><span>FORMULA 1<small>HISTORY IN MOTION</small></span></a><nav aria-label="参考模板导航"><a href={href('seasons')}>赛季</a><a href={href('drivers')}>车手</a><a href={href('circuits')}>赛道</a><a href={href('sources')}>资料库 <ArrowUpRight size={12}/></a></nav><span className="reference-edition">1906 — 2026</span></header>
   <section className="reference-hero">
    <div className="reference-hero-art" aria-hidden="true">{active.id==='obsidian'?<img src={c.brandMedia.seasonVisual?.url||'/media/season/2026-concept-v2.webp'} alt=""/>:active.id==='platinum'?<img src={circuit?.svgUrl||'/circuits/marina-bay-4.svg'} alt=""/>:photo?.displayAllowed&&<img src={photo.url} alt=""/>}</div>
    <div className="reference-hero-copy"><div className="reference-overline"><span/>THE GRAND PRIX ARCHIVE</div><h2>{active.heading}</h2><p>{active.id==='midnight'?'从第一次发车，到一个时代的回声。沿着人物、赛车与证据，重新认识每一场胜利。':'赛季、赛道、车手与车队。让成绩连接故事，让每一条记录回到它的来源。'}</p><a href={href(active.id==='midnight'?'drivers':'seasons')}>进入{active.id==='midnight'?'车手档案':'赛季档案'} <ArrowRight size={16}/></a></div>
    <div className="reference-hero-foot"><span>{active.en}</span><span>{active.id==='obsidian'?'原创 AI 概念赛车 · 非实拍／非车队官方赛车':active.id==='platinum'?'新加坡滨海湾 · 真实现布局轮廓':'迈克尔·舒马赫 · 历史肖像'}</span></div>
   </section>
   <div className="reference-stats">{[['世锦赛赛季',c.index.seasons.length],['大奖赛',c.index.meta.counts?.races||0],['赛道',c.index.circuits.length],['世界车手冠军',champions]].map(([label,value])=><div key={String(label)}><strong>{fmt(value)}</strong><span>{label}</span></div>)}</div>
   <div className="reference-content-grid"><section className="reference-standings"><div className="reference-section-head"><div><small>CHAMPIONSHIP / 2026</small><h3>积分，看到差距。</h3></div><a href={href('seasons',{year:2026})}>查看赛季 <ArrowUpRight size={13}/></a></div><p className="reference-scope">截至 {c.index.meta.cutoff} {c.index.meta.latestEvent?.shortNameZh} · 正式有效WDC积分</p>{standings.map((r:Row,i:number)=><a href={href('drivers',{id:r.driverId})} key={r.driverId} className="reference-standing-row"><span className="reference-position">0{i+1}</span><DriverPhoto id={r.driverId} name={c.name('drivers',r.driverId)} media={c.brandMedia}/><div><b>{c.name('drivers',r.driverId)}</b><small>{c.index.drivers.find(d=>d.id===r.driverId)?.name}</small></div><strong>{fmt(r.points)}<small>PTS</small></strong></a>)}</section>
    <a className="reference-track-card" href={href('circuits',{id:'marina-bay'})}><div className="reference-section-head"><small>CIRCUIT FOCUS / SINGAPORE</small><Flag size={16}/></div><img src={circuit?.svgUrl||'/circuits/marina-bay-4.svg'} alt="新加坡滨海湾赛道现布局图"/><div><h3>夜色中的滨海湾。</h3><p>{circuit?.lengthKm} KM <span>／</span> {circuit?.races} 场世锦赛大奖赛</p></div><span className="reference-track-arrow"><ArrowUpRight size={23}/></span></a>
   </div>
   <div className="reference-editorial"><div><Layers3 size={17}/><span>资料正在生长</span><b>{c.editorial.profiles?.length||0} 份人物与车队摘要</b></div><a href={href('sources')}>查看出处与覆盖情况 <ArrowRight size={15}/></a></div>
   <footer className="reference-template-footer"><span>F1 FORMULA 1 · 独立非商业历史资料网站</span><span>ARCHIVE / EVIDENCE / CONTEXT</span></footer>
  </article>
  <div className="reference-attribution"><p>参考页沿用网站真实统计。所有图片、赛道图形继续遵循各自来源与许可；概念图和历史肖像均有说明。</p>{active.id==='midnight'&&<PhotoCredit asset={photo}/>}<a href="/downloads/brand-media.json" download>图像署名与许可清单 ↗</a></div>
 </div>;
}
