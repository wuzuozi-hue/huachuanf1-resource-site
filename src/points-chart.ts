export type PointsValue = {round:number; points:number|null};
export type PointsSeries = {id:string; name:string; color:string; values:PointsValue[]};
export type DriverStanding = {driverId:string; points?:number|null; position?:number|null; color?:string};
export type RoundStanding = {round:number; driverStandings?:DriverStanding[]};
export type PointsDomain = {min:number; max:number; ticks:number[]; step:number};

const COLORS=['#c54335','#2c7362','#d8963d','#496f9b','#93719f'];
const pointValue=(value:unknown):number|null=>typeof value==='number'&&Number.isFinite(value)?value:null;

/** Copy the published championship totals, including discarded scores and deductions. */
export function buildPointsSeries(drivers:readonly DriverStanding[],roundStandings:readonly RoundStanding[],name:(id:string)=>string):PointsSeries[]{
 const rank=(driver:DriverStanding)=>typeof driver.position==='number'&&driver.position>0?driver.position:Infinity;
 const selected=[...drivers].sort((a,b)=>rank(a)-rank(b)).filter((driver,index,list)=>driver.driverId&&list.findIndex(row=>row.driverId===driver.driverId)===index).slice(0,5);
 const rounds=[...roundStandings].filter(row=>Number.isFinite(row.round)).sort((a,b)=>a.round-b.round);
 return selected.map((driver,index)=>({
  id:driver.driverId,name:name(driver.driverId),color:driver.color||COLORS[index],
  values:rounds.map(row=>({round:row.round,points:pointValue(row.driverStandings?.find(standing=>standing.driverId===driver.driverId)?.points)}))
 }));
}

/** Explicit bounds take precedence; otherwise the recent view contains six rounds. */
export function chartWindow(series:readonly PointsSeries[],window:'recent'|'full',start?:number,end?:number):number[]{
 const rounds=[...new Set(series.flatMap(row=>row.values.map(value=>value.round)).filter(Number.isFinite))].sort((a,b)=>a-b);
 if(start!==undefined||end!==undefined){
  const lower=start===undefined?-Infinity:start,upper=end===undefined?Infinity:end;
  return rounds.filter(round=>round>=Math.min(lower,upper)&&round<=Math.max(lower,upper));
 }
 return window==='recent'?rounds.slice(-6):rounds;
}

function niceStep(value:number):number{
 const magnitude=10**Math.floor(Math.log10(value));
 const fraction=value/magnitude;
 const factor=[1,2,2.5,5,10].find(candidate=>candidate>=fraction-1e-12)||10;
 return factor*magnitude;
}
function rounded(value:number):number{return Number(value.toPrecision(12));}

/** Fit to visible values without forcing zero or clipping a real observation. */
export function chartDomain(values:readonly number[],includeZero=false):PointsDomain{
 const finite=values.filter(Number.isFinite);
 let low=finite.length?Math.min(...finite):0,high=finite.length?Math.max(...finite):0;
 if(includeZero){low=Math.min(low,0);high=Math.max(high,0);}
 const originalLow=low,originalHigh=high;
 if(low===high){
  if(includeZero&&low===0){low=0;high=1;}
  else{
   const halfSpan=Math.max(Math.abs(low)*0.025,0.5);
   low-=halfSpan;high+=halfSpan;
  }
 }else{
  const margin=(high-low)*0.1;
  low-=margin;high+=margin;
 }
 // Padding must not invent a negative/positive range for totals of one sign.
 if(originalLow>=0&&originalHigh>0)low=Math.max(0,low);
 if(originalHigh<=0&&originalLow<0)high=Math.min(0,high);
 let step=niceStep((high-low)/5);
 let min=0,max=0,count=0;
 for(let attempt=0;attempt<5;attempt++){
  min=Math.floor(low/step+1e-10)*step;
  max=Math.ceil(high/step-1e-10)*step;
  count=Math.round((max-min)/step);
  if(count<=6)break;
  step=niceStep(step*1.01);
 }
 min=rounded(min);max=rounded(max);step=rounded(step);
 const ticks=Array.from({length:count+1},(_,index)=>rounded(min+step*index));
 return {min,max,ticks,step};
}

/** Compare matching round observations only; missing totals are never carried forward. */
export function relativeSeries(series:readonly PointsSeries[],referenceId:string):PointsSeries[]{
 const reference=new Map(series.find(row=>row.id===referenceId)?.values.map(value=>[value.round,value.points])||[]);
 return series.map(row=>({...row,values:row.values.map(value=>{
  const base=reference.get(value.round);
  return {round:value.round,points:pointValue(value.points)!==null&&pointValue(base)!==null?rounded(value.points!-base!):null};
 })}));
}
