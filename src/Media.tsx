import {useState} from 'react';
import type {Row} from './model';
export function DriverPhoto({id,media,name,size='small'}:{id:string,media:Row,name:string,size?:string}){
 const asset=media.drivers?.[id],[failed,setFailed]=useState(false);
 if(!asset?.url||asset.displayAllowed===false||failed)return <span className={'driver-monogram '+size} aria-label={name+'，暂无已收录照片'}><span>{name.replaceAll('·','').slice(0,2)}</span>{size==='portrait'&&<small>照片待补</small>}</span>;
 return <img className={'driver-photo '+size} src={asset.url} alt={name+' · '+(asset.caption||'车手照片')} loading={size==='portrait'?'eager':'lazy'} onError={()=>setFailed(true)} style={{objectPosition:asset.objectPosition||'50% 28%'}}/>;
}
export function TeamLogo({id,media,name,size='small'}:{id:string,media:Row,name:string,size?:string}){
 const asset=media.teams?.[id],[failed,setFailed]=useState(false);
 return <span className={'team-logo '+size+(asset?.imageKind==='period-car-photo'?' period-photo':'')+(asset?.logoTone==='light'?' light-mark':'')}>{asset?.url&&asset.displayAllowed===true&&!failed?<img src={asset.url} alt={name+(asset.imageKind==='period-car-photo'?' · 历史赛车档案照片':' · 车队标志')} loading="lazy" onError={()=>setFailed(true)}/>:<span className="archive-nameplate" aria-label={name+'档案识别铭牌，真实队徽尚待确认'}><b>{name}</b>{size!=='small'&&<small>档案识别铭牌 · 队徽待核</small>}</span>}</span>;
}
export function ManufacturerBadge({id,media,name}:{id:string,media:Row,name:string}){const badge=media.teams?.[id]?.brandBadge;return badge?.url&&badge.displayAllowed?<img className="manufacturer-badge" src={badge.url} alt={name+' · 厂商徽章'} loading="lazy"/>:null;}
export function PhotoCredit({asset}:{asset?:Row}){
 if(!asset?.sourceUrl)return null;
 const label=asset.displayPolicy==='archive-nameplate'?'档案出处':asset.displayAllowed===false?'标志原页与使用说明':'图像出处与许可';
 return <details className="photo-credit" open={!!asset.rightsTerritoryNote}><summary>{label}</summary><div><a href={asset.sourceUrl} target="_blank" rel="noreferrer">{asset.displayPolicy==='archive-nameplate'?'档案出处':asset.displayAllowed===false?'标志原页（仅链接）':'图像出处'}：{asset.creditLine||asset.creator||asset.attribution||'原作者见出处'} ↗</a>{asset.licenseUrl&&<> · <a href={asset.licenseUrl} target="_blank" rel="noreferrer">许可条款 ↗</a></>}{asset.date&&<span title={asset.dateMeaning||'来源图像记录日期'}> · 图像日期 {asset.date}</span>}{asset.rightsTerritoryNote&&<span> · {asset.rightsTerritoryNote}</span>}</div></details>;
}

export function SeasonPoster({media,year,rounds,latestEvent}:{media:Row,year:number,rounds:number,latestEvent?:Row}){
 const asset=media.seasonVisual;
 return <figure className="season-poster season-campaign"><div className="season-campaign-frame">{asset?.url&&<img className="season-campaign-art" src={asset.url} alt="银黑色开放式座舱赛车原创概念渲染，非赛事实拍"/>}<div className="season-campaign-heading"><div><img src={media.siteBrand?.url||'/media/brand/f1-official.svg'} alt="F1"/><span>FORMULA 1<br/>SEASON ARCHIVE</span></div><strong>{year}</strong><p>THE NEXT ERA<span>竞速，进入新章。</span></p></div><div className="season-campaign-footer"><span>CHAMPIONSHIP / {year}</span><p>{rounds} 站成绩已收录 <b>{latestEvent?.date} · {latestEvent?.shortNameZh}</b></p></div></div><figcaption>{asset?.caption||'原创 AI 概念视觉，非赛事实拍，非任何车队官方 2026 赛车。'}</figcaption></figure>;
}
