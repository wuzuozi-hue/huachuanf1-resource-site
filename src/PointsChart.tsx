import {useEffect,useId,useRef,useState} from 'react';
import {ArrowLeftRight,SlidersHorizontal} from 'lucide-react';
import {fmt} from './model';
import {chartDomain,chartWindow,relativeSeries,type PointsSeries} from './points-chart';

type RoundLabel={round:number,name:string,date?:string};
type Props={series:PointsSeries[],roundLabels?:RoundLabel[]};
const signed=(value:number)=>Math.abs(value)<1e-9?'0':(value>0?'+':'−')+fmt(Math.abs(value));
function paths(rounds:number[],values:Map<number,number|null>,x:(round:number)=>number,y:(points:number)=>number){
 let open=false;return rounds.map(round=>{const value=values.get(round);if(value==null){open=false;return '';}const command=open?'L':'M';open=true;return command+x(round)+','+y(value);}).join(' ');
}
function bands(rounds:number[],a:Map<number,number|null>,b:Map<number,number|null>,x:(round:number)=>number,y:(points:number)=>number){
 const groups:number[][]=[];let group:number[]=[];
 for(const round of rounds){if(a.get(round)==null||b.get(round)==null){if(group.length>1)groups.push(group);group=[];}else group.push(round);}
 if(group.length>1)groups.push(group);
 return groups.map(points=>points.map((r,i)=>(i?'L':'M')+x(r)+','+y(a.get(r)!)).join(' ')+[...points].reverse().map(r=>'L'+x(r)+','+y(b.get(r)!)).join(' ')+'Z');
}

export function PointsChart({series,roundLabels=[]}:Props){
 const [mode,setMode]=useState<'gap'|'total'>('gap'),[windowMode,setWindowMode]=useState<'recent'|'full'|'custom'>('recent');
 const [selected,setSelected]=useState(()=>series.slice(0,2).map(s=>s.id)),[referenceId,setReferenceId]=useState(()=>series[0]?.id||'');
 const [bounds,setBounds]=useState<{start?:number,end?:number}>({}),[selectedRound,setSelectedRound]=useState<number|null>(null),[includeZero,setIncludeZero]=useState(false),[width,setWidth]=useState(920);
 const plotRef=useRef<HTMLDivElement>(null),gradientId='points-band-'+useId().replaceAll(':','');
 useEffect(()=>{const node=plotRef.current;if(!node)return;const observer=new ResizeObserver(entries=>setWidth(Math.max(260,Math.floor(entries[0].contentRect.width))));observer.observe(node);return()=>observer.disconnect();},[]);
 const available=chartWindow(series,'full'),rounds=chartWindow(series,windowMode==='recent'?'recent':'full',windowMode==='custom'?bounds.start:undefined,windowMode==='custom'?bounds.end:undefined);
 const visible=series.filter(s=>selected.includes(s.id)),reference=visible.find(s=>s.id===referenceId)||visible[0];
 const comparison=relativeSeries(visible,reference?.id||''),display=mode==='gap'?comparison:visible;
 const domain=chartDomain(display.flatMap(s=>s.values.filter(v=>rounds.includes(v.round)&&v.points!==null).map(v=>v.points!)),mode==='gap'||includeZero);
 const active=rounds.includes(selectedRound!)?selectedRound!:rounds.at(-1),label=roundLabels.find(r=>r.round===active);
 const compact=width<600,h=350,left=compact?43:57,right=compact?72:145,top=27,bottom=44,plotWidth=Math.max(1,width-left-right),plotHeight=h-top-bottom;
 const x=(round:number)=>left+(rounds.length<=1?0.5:(round-rounds[0])/(rounds.at(-1)!-rounds[0]))*plotWidth,y=(points:number)=>top+(domain.max-points)/(domain.max-domain.min)*plotHeight;
 const maps=display.map(s=>new Map(s.values.map(v=>[v.round,v.points]))),roundTicks=rounds.filter((_,i)=>i===0||i===rounds.length-1||i%Math.max(1,Math.ceil((rounds.length-1)/(compact?4:7)))===0);
 const end=rounds.at(-1),endLabels=display.flatMap((s,index)=>{const value=maps[index].get(end!);return value==null?[]:[{series:s,value,index,actualY:y(value),labelY:y(value)}];}).sort((a,b)=>a.actualY-b.actualY);
 endLabels.forEach((item,i)=>{item.labelY=Math.max(top+8,item.actualY,i?endLabels[i-1].labelY+(compact?23:34):top+8);});
 if(endLabels.length){endLabels.at(-1)!.labelY=Math.min(endLabels.at(-1)!.labelY,h-bottom-5);for(let i=endLabels.length-2;i>=0;i--)endLabels[i].labelY=Math.min(endLabels[i].labelY,endLabels[i+1].labelY-(compact?23:34));}
 function toggle(id:string){if(selected.includes(id)){if(selected.length<=Math.min(2,series.length))return;const next=selected.filter(v=>v!==id);setSelected(next);if(referenceId===id)setReferenceId(next[0]);}else setSelected([...selected,id]);}
 function setBoundary(kind:'start'|'end',value:number){const start=kind==='start'?value:rounds[0],end=kind==='end'?value:rounds.at(-1)!;setBounds({start:Math.min(start,end),end:Math.max(start,end)});setWindowMode('custom');setSelectedRound(null);}
 if(!rounds.length||!series.length)return <p className="points-empty">本赛季逐站积分走势尚无可用记录。</p>;
 return <div className="points-chart">
  <div className="points-chart-toolbar"><div className="points-mode" role="group" aria-label="积分图显示方式"><button aria-pressed={mode==='gap'} onClick={()=>setMode('gap')}><ArrowLeftRight size={13}/>积分差距</button><button aria-pressed={mode==='total'} onClick={()=>setMode('total')}>累计积分</button></div><div className="points-period" role="group" aria-label="积分图比赛区间"><button aria-pressed={windowMode==='recent'} onClick={()=>{setWindowMode('recent');setSelectedRound(null);}}>最近6站</button><button aria-pressed={windowMode==='full'} onClick={()=>{setWindowMode('full');setSelectedRound(null);}}>全赛季</button></div></div>
  <div className="points-chart-filters"><span><SlidersHorizontal size={12}/>比较区间</span><label><span className="sr-only">积分图起始站</span><select aria-label="积分图起始站" value={rounds[0]} onChange={e=>setBoundary('start',Number(e.target.value))}>{available.map(r=><option key={r} value={r}>第{r}站</option>)}</select></label><span>至</span><label><span className="sr-only">积分图结束站</span><select aria-label="积分图结束站" value={end} onChange={e=>setBoundary('end',Number(e.target.value))}>{available.map(r=><option key={r} value={r}>第{r}站</option>)}</select></label>{mode==='gap'?<label className="points-reference">0分参考<select aria-label="积分差距参考车手" value={reference?.id} onChange={e=>setReferenceId(e.target.value)}>{visible.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>:<label className="points-zero"><input type="checkbox" checked={includeZero} onChange={e=>setIncludeZero(e.target.checked)}/>纵轴包含0分</label>}</div>
  <div className="points-drivers" role="group" aria-label="选择对比车手">{series.map(s=><button key={s.id} aria-pressed={selected.includes(s.id)} disabled={selected.includes(s.id)&&selected.length<=Math.min(2,series.length)} onClick={()=>toggle(s.id)}><i style={{background:s.color}}/>{s.name}{mode==='gap'&&s.id===reference?.id&&<small>基准</small>}</button>)}<span>选择至少两位车手</span></div>
  <div className="points-plot-heading"><div><strong>{mode==='gap'?'相对'+reference?.name+'的积分差':'正式累计积分'}</strong><span>{mode==='gap'?'0分为同站基准，正值领先，负值落后':'纵轴随所选车手与比赛区间自动缩放'}</span></div><span>纵轴 {fmt(domain.min)} 至 {fmt(domain.max)} 分</span></div>
  <div className="points-plot" ref={plotRef}>
   <svg width="100%" height={h} viewBox={`0 0 ${width} ${h}`} role="img" aria-label={(mode==='gap'?'车手相对积分差距':'车手累计积分')+'，第'+rounds[0]+'至'+end+'站'} onPointerMove={event=>{const rect=event.currentTarget.getBoundingClientRect(),position=(event.clientX-rect.left)/rect.width*width;setSelectedRound(rounds.reduce((a,b)=>Math.abs(x(a)-position)<Math.abs(x(b)-position)?a:b));}}>
    <title>{mode==='gap'?'相对'+reference?.name+'的同站积分差':'逐站正式累计积分'}，可用下方滑块选择比赛查看数值</title>
    <defs><linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={display[1]?.color||'#526d93'} stopOpacity=".08"/><stop offset="100%" stopColor={display[1]?.color||'#526d93'} stopOpacity=".21"/></linearGradient></defs>
    {domain.ticks.map(tick=><g key={tick}><line x1={left} x2={width-right} y1={y(tick)} y2={y(tick)} stroke={tick===0&&mode==='gap'?'var(--chart-zero, #a7b5c8)':'var(--chart-grid, #e5eaf1)'} strokeDasharray={tick===0&&mode==='gap'?'5 4':undefined}/><text className="points-axis-label" x={left-9} y={y(tick)+4} textAnchor="end">{mode==='gap'?signed(tick):fmt(tick)}</text></g>)}
    <text className="points-axis-unit" x={left-9} y={12} textAnchor="end">分</text>
    {display.length===2&&bands(rounds,maps[0],maps[1],x,y).map((d,i)=><path key={i} d={d} fill={'url(#'+gradientId+')'}/>)}
    {active!=null&&<line x1={x(active)} x2={x(active)} y1={top} y2={h-bottom} stroke="var(--chart-cursor, #a1aec1)" strokeDasharray="3 4"/>}
    {display.map((s,index)=><g key={s.id}><path d={paths(rounds,maps[index],x,y)} stroke={s.color} fill="none" strokeWidth={s.id===reference?.id&&mode==='gap'?2:3} strokeLinejoin="round" strokeLinecap="round"/>{rounds.map(round=>{const value=maps[index].get(round);return value==null?null:<circle key={round} cx={x(round)} cy={y(value)} r={round===active?5:3.3} fill={s.color} stroke="var(--surface, #fff)" strokeWidth="1.7"><title>{s.name} · 第{round}站：{mode==='gap'?signed(value):fmt(value)}分</title></circle>;})}</g>)}
    {endLabels.map(item=><g key={item.series.id}><path d={`M${x(end!)+6},${item.actualY} L${width-right+11},${item.labelY}`} stroke={item.series.color} strokeWidth="1" opacity=".5" fill="none"/>{!compact&&<text className="points-end-name" x={width-right+17} y={item.labelY-4} fill={item.series.color}>{item.series.name}</text>}<text className="points-end-value" x={width-right+17} y={item.labelY+(compact?4:12)} fill={item.series.color}>{mode==='gap'?signed(item.value):fmt(item.value)}分</text></g>)}
    {roundTicks.map(round=><text key={round} className={'points-axis-label '+(round===active?'active':'')} x={x(round)} y={h-17} textAnchor="middle">R{round}</text>)}
   </svg>
  </div>
  <div className="points-round-picker"><label htmlFor={gradientId+'-round'}>第{active}站{label&&<span> · {label.name}{label.date&&' / '+label.date}</span>}</label><input id={gradientId+'-round'} aria-label="选择比赛查看积分差距" type="range" min="0" max={Math.max(0,rounds.length-1)} step="1" value={rounds.indexOf(active!)} onChange={e=>setSelectedRound(rounds[Number(e.target.value)])}/><span>拖动查看每站数值</span></div>
  <div className="points-readout">{visible.map(s=>{const points=s.values.find(v=>v.round===active)?.points,gap=comparison.find(r=>r.id===s.id)?.values.find(v=>v.round===active)?.points;return <div key={s.id} style={{borderTopColor:s.color}}><span><i style={{background:s.color}}/>{s.name}</span><strong>{points==null?'暂无记录':<>{fmt(points)}<small>分</small></>}</strong><p>{gap==null?'本站缺少可比较的积分记录':s.id===reference?.id?'同站积分基准':Math.abs(gap)<1e-9?'与基准同分':gap>0?'领先基准 '+fmt(gap)+' 分':'落后基准 '+fmt(-gap)+' 分'}</p></div>;})}</div>
  <p className="points-chart-note">{display.length===2?'阴影显示两位车手的积分差。':''}使用当站正式有效积分；缺失记录留空、不跨缺口连线。{mode==='total'&&!includeZero?'纵轴未强制从0分起。':''}</p>
 </div>;
}
