import {useEffect,useState} from 'react';
import {ExternalLink} from 'lucide-react';
import {Section,SourceLinks,Table,Tag,useResource} from './components';
import {DataNote,Filter,Input,persistFilters,type Context} from './context';
import {fmt,type Row} from './model';
import './research-details.css';

const categories:Record<string,string>={sporting:'赛事',technical:'技术',financial:'财务',operational:'运营与人员',general:'总则',other:'其他'};
const fieldLabels:Record<string,string>={biography:'生涯背景',organization:'组织沿革',family:'公开家庭背景',events:'相关事件',technical:'赛车技术',finance:'财务',personnel:'人员'};
const statusLabels:Record<string,string>={'source-reviewed':'已有原始出处','source-linked-summary':'已有来源摘要','legacy-sourced-summary':'已有来源摘要','selected-records':'已收录部分记录','pending':'待补齐','not-applicable':'不适用','not-reviewed':'待核验'};

export function ProfileCards({rows,c}:{rows:Row[],c:Context}){
 return <div className="profile-grid">{rows.map(p=><article className="profile-card" key={p.id}>
  <div className="research-card-meta"><span className="eyebrow">HISTORICAL PROFILE</span>{p.verifiedAt&&<small>核验 {p.verifiedAt}</small>}</div>
  {p.researchStatus==='statistics-only'?<Tag tone="amber">统计画像 · 背景待补</Tag>:p.researchStatus==='sourced-biography-summary'?<Tag>有来源的背景摘要</Tag>:null}
  <h3>{p.title}</h3><p>{p.summary}</p>
  {p.family&&<div className="family-background"><h4>家庭与成长</h4><p>{p.family}</p></div>}
  {p.sections?.map((s:Row,i:number)=><div className="profile-subsection" key={i}><h4>{s.title}</h4><p>{s.text}</p>{s.sourceIds&&<SourceLinks ids={s.sourceIds} sources={c.sources}/>}</div>)}
  {p.coverage&&<details className="profile-coverage"><summary>资料覆盖与待补项</summary><ul>{Object.entries(p.coverage).filter(([key])=>fieldLabels[key]).map(([key,status])=><li key={key}><span>{fieldLabels[key]}</span><b>{statusLabels[String(status)]||String(status)}</b></li>)}</ul><small>{p.entityType==='driver'?'已核实公开事实的摘要；家庭经济与完整事件档案仍需分别核验。':'已核实组织与车型的摘要；逐年财务、完整人事及技术沿革仍需分别核验。'}</small></details>}
  <SourceLinks ids={p.sourceIds} sources={c.sources}/>
 </article>)}</div>;
}

export function FinanceRecords({rows,c,showTeam=false}:{rows:Row[],c:Context,showTeam?:boolean}){
 const [year,setYear]=useState(c.current.params.get('financeYear')||'all'),[scope,setScope]=useState(c.current.params.get('financeScope')||'all'),[team,setTeam]=useState(c.current.params.get('financeTeam')||'all'),[q,setQ]=useState(c.current.params.get('financeQ')||'');
 useEffect(()=>{setYear(c.current.params.get('financeYear')||'all');setScope(c.current.params.get('financeScope')||'all');setTeam(c.current.params.get('financeTeam')||'all');setQ(c.current.params.get('financeQ')||'');},[c.current.params.toString()]);
 useEffect(()=>persistFilters({financeYear:year==='all'?null:year,financeScope:scope==='all'?null:scope,financeTeam:team==='all'?null:team,financeQ:q||null}),[year,scope,team,q]);
 const filtered=rows.filter(r=>(year==='all'||String(r.year)===year)&&(scope==='all'||r.entity===scope)&&(team==='all'||r.constructorId===team)&&(`${r.metric} ${r.entity} ${r.summary}`.toLowerCase().includes(q.toLowerCase()))).sort((a,b)=>b.year-a.year||String(a.entity).localeCompare(String(b.entity))||String(a.metric).localeCompare(String(b.metric)));
 return <div className="finance-library"><Filter>
  <label className="select-label">财年<select aria-label="筛选财务年份" value={year} onChange={e=>setYear(e.target.value)}><option value="all">全部财年</option>{[...new Set(rows.map(r=>r.year))].sort((a,b)=>b-a).map(y=><option key={y}>{y}</option>)}</select></label>
  {showTeam&&<label className="select-label">车队<select aria-label="筛选财务车队" value={team} onChange={e=>{setTeam(e.target.value);setScope('all');}}><option value="all">全部车队</option>{[...new Set(rows.map(r=>r.constructorId))].map(id=><option key={id} value={id}>{c.name('constructors',id)}</option>)}</select></label>}
  <label className="select-label finance-entity-select">报告实体<select aria-label="筛选财务报告实体" value={scope} onChange={e=>setScope(e.target.value)}><option value="all">全部实体（分列）</option>{[...new Set(rows.filter(r=>team==='all'||r.constructorId===team).map(r=>r.entity))].map(entity=><option key={entity}>{entity}</option>)}</select></label>
  <Input value={q} onChange={setQ} placeholder="搜索收入、注资、贷款、利润…"/>
 </Filter><p className="results-caption">{filtered.length} 条披露 · 按财年、报告实体与版本分别列示 · 负利润表示亏损</p>
 <Table rows={filtered} columns={[
  {key:'year',label:'财年'},...(showTeam?[{key:'constructorId',label:'车队',render:(r:Row)=>c.link('constructors',r.constructorId)}]:[]),
  {key:'metric',label:'项目',render:r=><div><b>{r.metric}</b><small className="secondary-line">{r.kind==='estimate'?'有来源估算':r.kind==='disclosure'?'官方交易披露':'官方披露'}{r.reportingVersion==='restated-2025'?' · 2025年报重列':''}</small></div>},
  {key:'value',label:'金额 / 比例',render:r=>r.value===undefined?<span>原件未列数值</span>:<span className={'finance-amount '+(r.value<0?'negative':'')}>{r.currency||''} {fmt(r.value)} <small>{r.unit==='million'?'百万':r.unit==='unit'?'元':r.unit}</small></span>},
  {key:'entity',label:'实体与口径',render:r=><div>{r.entity}<small className="secondary-line">{r.accountingBasis||r.period}</small></div>},
  {key:'summary',label:'说明与原值',render:r=><div>{r.summary}{r.originalValue!==undefined&&<small className="secondary-line">原值 {r.originalValue} · {r.originalUnit==='GBP thousand'?'千英镑':r.originalUnit==='GBP million'?'百万英镑':r.originalUnit}</small>}</div>},
  {key:'disclosedAt',label:'出处与披露日期',render:r=><div><span className="date-mono">{r.disclosedAt||'未单列'}</span>{r.locator&&<small className="secondary-line">{r.locator}</small>}<SourceLinks ids={r.sourceIds} sources={c.sources}/></div>}
 ]} filename="financial-records" pageSize={12}/>
 <DataNote>收入、利润、股权买价与年度注资分开。集团与单体不合并；原报值与重列值不求和。固定资产新增额和购置现金流也可能不同，按每行说明理解。</DataNote></div>;
}

export function RegulationLibrary(){
 const {data}=useResource('/data/regulation-documents.json');
 const [year,setYear]=useState(()=>new URLSearchParams(location.hash.split('?')[1]||'').get('docYear')||'2026'),[category,setCategory]=useState('all'),[q,setQ]=useState('');
 if(!data)return null;
 const rows=(data.documents||[]).filter((r:Row)=>(year==='all'||String(r.year)===year)&&(category==='all'||r.category===category)&&(r.title.toLowerCase().includes(q.toLowerCase()))).sort((a:Row,b:Row)=>b.year-a.year||String(b.documentDate||'').localeCompare(String(a.documentDate||''))||Number(b.version||0)-Number(a.version||0));
 return <Section eyebrow="FIA ORIGINAL DOCUMENTS" title="规则原件与版本目录"><DataNote>{data.scope} 封面核对表示文件身份、版本与日期已检查；逐场适用性及全文条款核验另列。</DataNote>
  <Filter><label className="select-label">适用赛季<select aria-label="筛选规则原件年份" value={year} onChange={e=>{setYear(e.target.value);persistFilters({docYear:e.target.value});}}><option value="all">全部已收录年份</option>{[...new Set<number>(data.documents.map((r:Row)=>r.year))].sort((a,b)=>b-a).map(y=><option key={y}>{y}</option>)}</select></label><label className="select-label">文档类别<select aria-label="筛选规则原件类别" value={category} onChange={e=>setCategory(e.target.value)}><option value="all">全部类别</option>{Object.entries(categories).map(([v,l])=><option value={v} key={v}>{l}</option>)}</select></label><Input value={q} onChange={setQ} placeholder="检索版本、PU、文件标题…"/></Filter>
  <p className="results-caption">{rows.length} 份版本记录 · 保留原件链接、文件日期及单独的网页公布日期</p>
  <Table rows={rows} columns={[{key:'year',label:'赛季'},{key:'category',label:'类别',render:r=>categories[r.category]||r.category},{key:'title',label:'FIA原件',render:r=><a className="entity-link" href={r.sourceUrl} target="_blank" rel="noreferrer">{r.title}<ExternalLink size={12}/></a>},{key:'version',label:'版本',render:r=>r.version?'Issue '+r.version:'未编号'},{key:'documentDate',label:'文件日期',render:r=><div>{r.documentDate||'未确认'}<small className="secondary-line">网页公布 {r.registryPublishedAt||'未确认'}</small></div>},{key:'verification',label:'核验状态',render:r=><div><Tag tone={r.verification==='official-pdf-cover-checked'?'green':'neutral'}>{r.verification==='official-pdf-cover-checked'?'PDF封面已核':'FIA目录已列'}</Tag><small className="secondary-line">{r.reviewedLocator||'原件内容尚待逐条核验'}</small></div>}]} pageSize={10} filename="fia-regulation-documents"/>
  <a className="more" href="/downloads/regulation-documents.json" download>下载完整版本与缺口清单 ↗</a>
 </Section>;
}

export function ResearchCoverage({research,c}:{research:Row,c:Context}){
 const [type,setType]=useState('all'),[field,setField]=useState('all'),[pending,setPending]=useState(false),[q,setQ]=useState(''),[financeTeam,setFinanceTeam]=useState('all'),[financeYear,setFinanceYear]=useState('all');
 const rows=(research.entities||[]).filter((r:Row)=>(type==='all'||r.type===type)&&(c.name(r.type,r.id)+' '+r.name).toLowerCase().includes(q.toLowerCase())&&(field==='all'||r.fields[field])&&(!pending||(field==='all'?Object.values(r.fields).includes('pending'):r.fields[field]==='pending')));
 const annual=(research.financialYearCoverage||[]).filter((r:Row)=>(financeTeam==='all'||r.constructorId===financeTeam)&&(financeYear==='all'||String(r.year)===financeYear));
 return <><div className="research-batch-summary"><span>专题更新 <b>{research.researchUpdatedAt}</b></span><span>规则版本 <b>{research.regulationDocuments}</b></span><span>历史进站赛报 <b>{research.historicalPitstopReports}</b></span><a href="/downloads/research-updates.json" download>更新批次与校验值 ↗</a></div>
  <details><summary>逐对象查看资料覆盖与待补字段</summary><DataNote>“已有出处”指列出的公开事实；摘要不代表完整深档。家庭经济和全部私人注资没有证据时仍保留缺口。</DataNote><Filter><select aria-label="资料覆盖对象类型" value={type} onChange={e=>setType(e.target.value)}><option value="all">车手及车队</option><option value="drivers">车手</option><option value="constructors">车队</option></select><select aria-label="资料覆盖字段" value={field} onChange={e=>setField(e.target.value)}><option value="all">全部字段</option>{Object.entries(fieldLabels).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select><Input value={q} onChange={setQ} placeholder="搜索待核对象…"/><label className="checkbox"><input type="checkbox" checked={pending} onChange={e=>setPending(e.target.checked)}/>仅有待补字段</label></Filter><Table rows={rows} columns={[{key:'name',label:'档案',render:r=>c.link(r.type,r.id)},{key:'type',label:'类型',render:r=>r.type==='drivers'?'车手':'车队'},{key:'fields',label:'字段覆盖',render:r=><div className="research-field-tags">{Object.entries(r.fields).filter(([key])=>field==='all'||key===field).map(([key,value])=><span key={key} className={value==='pending'?'is-pending':''}>{fieldLabels[key]}：{statusLabels[String(value)]||String(value)}</span>)}</div>},{key:'verifiedAt',label:'本批核验日期',render:r=>r.verifiedAt||'旧档案／待检索'}]} pageSize={15} filename="entity-research-coverage"/></details>
  <details><summary>逐车队、逐财年查看财务研究覆盖</summary><Filter><select aria-label="财务覆盖车队" value={financeTeam} onChange={e=>setFinanceTeam(e.target.value)}><option value="all">全部参赛车队</option>{c.index.constructors.filter(t=>t.years.length>0).map(t=><option value={t.id} key={t.id}>{c.name('constructors',t.id)}</option>)}</select><select aria-label="财务覆盖年份" value={financeYear} onChange={e=>setFinanceYear(e.target.value)}><option value="all">全部参赛年份</option>{[...c.index.seasons].reverse().map(s=><option key={s.year}>{s.year}</option>)}</select></Filter><Table rows={annual} columns={[{key:'constructorId',label:'车队',render:r=>c.link('constructors',r.constructorId)},{key:'year',label:'参赛年份'},{key:'status',label:'研究状态',render:r=>r.status==='selected-records'?'已有部分记录':'待检索核验'},{key:'recordCount',label:'记录条数'},{key:'entityScopes',label:'已有实体范围',render:r=>r.entityScopes.join('；')||'尚无已整理记录'},{key:'note',label:'缺口说明'}]} pageSize={15} filename="financial-year-coverage"/></details>
 </>;
}
