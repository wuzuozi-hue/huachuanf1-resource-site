import type {ReactNode} from 'react';
import type {IndexData,Row} from './model';
export const readRoute=()=>{const [page,query='']=location.hash.slice(2).split('?');return{page:page||'overview',params:new URLSearchParams(query)};};
export const href=(page:string,params:Row={})=>'#/'+page+(Object.values(params).some(v=>v!==undefined&&v!==null&&v!=='')?'?'+new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v])=>v!==undefined&&v!==''&&v!==null).map(([k,v])=>[k,String(v)]))).toString():'');
export type Context={index:IndexData,editorial:Row,history:Row,brandMedia:Row,translations:Row,sources:Row[],name:(t:string,id:string)=>string,link:(t:string,id:string,label?:ReactNode)=>ReactNode,current:ReturnType<typeof readRoute>};
export function changeParams(current:Context['current'],updates:Row){location.hash=href(current.page,{...Object.fromEntries(readRoute().params),...updates});}
export function persistFilters(updates:Row){const r=readRoute(),next=href(r.page,{...Object.fromEntries(r.params),...updates});if(location.hash!==next)history.replaceState(null,'',next);}
export const driverChamp=(s:Row)=>s.championId||s.driverChampionId;
export const teamChamp=(s:Row)=>s.constructorChampionId;
export function Filter({children}:{children:ReactNode}){return <div className="filter-bar">{children}</div>;}
export function Input({value,onChange,placeholder='输入名称筛选…'}:{value:string,onChange:(v:string)=>void,placeholder?:string}){return <label className="filter-search"><span>⌕</span><input value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder}/></label>;}
export function YearSelect({years,value,onChange,cutoffLabel}:{years:number[],value:number,onChange:(v:number)=>void,cutoffLabel?:string}){return <label className="select-label">赛季<select aria-label="选择赛季" value={value} onChange={e=>onChange(Number(e.target.value))}>{[...years].sort((a,b)=>b-a).map(y=><option key={y} value={y}>{y}{y===2026&&cutoffLabel?' · 截至'+cutoffLabel:''}</option>)}</select></label>;}
export function DataNote({children}:{children:ReactNode}){return <div className="data-note"><span>ⓘ</span><div>{children}</div></div>;}
