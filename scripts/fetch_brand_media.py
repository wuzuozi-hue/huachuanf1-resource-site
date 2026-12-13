"""Fetch real, attributed brand media. Python standard library; no AI-created assets.

Photos must carry an explicit Commons CC/PD license and have >=800 source pixels.
Team marks retain their trademark status; a Commons copyright tag does not grant
trademark rights. Poster candidates are link-only unless publication is licensed.
Run: python scripts/fetch_brand_media.py
"""
from __future__ import annotations
import argparse, hashlib, html, json, re, time, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
ROOT = Path(__file__).resolve().parents[1]
ACCESSED = '2026-10-16'
RIGHTS_REVIEWED = '2026-10-19'
UA = {'User-Agent':'GrandPrixAtlas/1.0 (source-preserving historical research)'}
DRIVER_FILES = {
'michael-schumacher':'Michael Schumacher, September 2005.jpg',
'lewis-hamilton':'Lewis Hamilton 2017 Malaysia.jpg',
'max-verstappen':'2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3973 by Stepro (medium crop).jpg',
'ayrton-senna':'Senna imola89.jpg',
'fernando-alonso':'Alonso-68 (24710447098).jpg',
'sebastian-vettel':'Sebastian Vettel 2017 Malaysia 1.jpg',
'niki-lauda':'Lauda at 1982 Dutch Grand Prix.jpg',
'alain-prost':'Festival automobile international 2015 - Photocall - 065 (cropped3).jpg',
'lando-norris':'2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3968 by Stepro (cropped2).jpg',
'charles-leclerc':'Charles Leclerc at the 2026 Cannes Film Festival (cropped).jpg',
'george-russell':'KingsLeonSilverstne040724 (28 of 112) (53838006028) (cropped).jpg',
'kimi-antonelli':'Kimi Antonelli at the 2025 US Grand Prix in Austin, TX.jpg',
'oscar-piastri':'2026 Chinese GP - Oscar Piastri (cropped) (cropped).jpg',
'isack-hadjar':'Isack Hadjar at the Melbourne Walk during the 2026 Australian Grand Prix (028A8753) (cropped).jpg',
'liam-lawson':'Liam Lawson at the Red Bull Fan Zone – Crown Riverwalk, Melbourne (028A7795).jpg',
'pierre-gasly':'Pierre Gasly 2017 Malaysia.jpg',
'franco-colapinto':'Franco Colapinto at the Melbourne Walk during the 2026 Australian Grand Prix (028A8698) cropped.jpg',
'oliver-bearman':'2025 Japan GP - Haas - Oliver Bearman - Thursday (cropped).jpg',
'gabriel-bortoleto':'Gabriel Bortoleto at the Melbourne Walk during the 2026 Australian Grand Prix (028A8581) cropped.jpg',
'nico-hulkenberg':'2019 Formula One tests Barcelona, Hulkenberg (40287128313).jpg',
'esteban-ocon':'Esteban Ocon 2024 Suzuka (cropped).jpg',
'carlos-sainz-jr':'Carlos Sainz at the 83rd Venice FILM festival-9 (cropped).jpg',
'alexander-albon':'Alex Albon at the Melbourne Walk during the 2026 Australian Grand Prix (028A8626) (cropped).jpg',
'yuki-tsunoda':'Yuki Tsunoda at the Melbourne Walk during the 2026 Australian Grand Prix (028A8096).jpg',
'lance-stroll':'2025 Japan GP - Aston Martin - Lance Stroll - Fanzone Stage (cropped).jpg',
'valtteri-bottas':'Valtteri Bottas at the 2026 Adelaide Motorsport Festival (028A7556).jpg',
'sergio-perez':'2024-08-25 Motorsport, Formel 1, Großer Preis der Niederlande 2024 STP 3758 by Stepro (cropped).jpg',
'arvid-lindblad':'Arvid Lindblad at the Red Bull Fan Zone – Crown Riverwalk, Melbourne (028A7869) (cropped).jpg'
}
TEAM_FILES = {
'ferrari':('Ferrari wordmark.svg','Ferrari真实品牌字标；不是特定赛季Scuderia Ferrari HP赞助组合标志。'),
'mercedes':('Mercedes-AMG Petronas F1 Team logo (2026).svg','Mercedes-AMG Petronas 2026车队标志。'),
'mclaren':('McLaren logo (2026).svg','McLaren 2026品牌标志。'),
'red-bull':('Red Bull Racing - 2005 Logo.png','Red Bull Racing早期真实标志；历史版本，不标成2026 Oracle赞助组合版。'),
'williams':('Atlassian Williams F1 Team logo.svg','Atlassian Williams 2026车队标志。'),
'aston-martin':('Aston Martin F1 Team logo 2024.jpg','Aston Martin F1真实历史标志（2024档案版本）。'),
'alpine':('Alpine F1 Team Logo.svg','Alpine F1品牌标志。'),
'haas':('TGR Haas F1 Team Logo (2026).svg','TGR Haas F1 Team 2026车队标志。'),
'audi':('Audif1.com logo17 (cropped).svg','Audi F1 2026品牌标志。'),
'cadillac':('Cadillac Formula 1 Team logo.png','Cadillac Formula 1 Team真实品牌标志；保留原文件署名与商标说明。'),
'sauber':('Logo sauber 2023.jpg','Sauber真实历史字标（2023档案版本），不同于2026 Audi车队。'),
'lotus':('Lotus Cars - Logo.svg','Lotus品牌标志；历史Team Lotus、2010–2011 Team Lotus和2012–2015 Lotus F1须分别辨认。'),
'brabham':('Repco Brabham logo, 1963 BT6.jpg','1963 Brabham BT6上的真实Repco Brabham徽标档案照片；不是重新绘制的矢量标志。')
}
# A store listing confirms authenticity but does not authorize publishing its image.
POSTER = {
'year':2026,
'sourceUrl':'https://shop-int.mercedesamgf1.com/products/new-horizon-team-poster',
'title':'Mercedes-AMG PETRONAS F1 Team — New Horizon Team Poster (2026)',
'license':'官方许可销售商品，图像版权保留；未找到允许本站公开复制展示或下载重印的许可。仅链接至官方商品页面。',
'displayAllowed':False,
'candidates':[
 {'title':'Red Bull Racing Max Verstappen 2026 Official Poster','sourceUrl':'https://f1store.formula1.com/en/red-bull-racing/red-bull-racing-max-verstappen-2026-official-poster/t-21317550+p-350048966499304+z-9-3062183518','displayAllowed':False,'license':'官方F1商店许可销售商品；未发现允许复制大图或重新印刷的许可。'},
 {'title':'Scuderia Ferrari 26 Monza Special Livery 2026 Official Poster','sourceUrl':'https://f1store.formula1.com/en/scuderia-ferrari/scuderia-ferrari-26-monza-special-livery-2026-official-poster/t-21428681+p-913360523177328+z-9-1675474848','displayAllowed':False,'license':'官方F1商店许可销售商品；未发现允许复制大图或重新印刷的许可。'}
 ]}
def fetch(url):
 for attempt in range(5):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=45) as response:return response.read()
  except OSError as exc:
   if attempt==4:raise
   # 429 throttling is temporary, not proof that the entire source is unavailable.
   delay=min(30,3*(attempt+1)) if getattr(exc,'code',None)==429 else attempt+1
   time.sleep(delay)
def text(raw):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',raw or ''))).strip()
def metadata_links(raw):
 class Links(HTMLParser):
  def __init__(self):super().__init__();self.items=[];self.url=None;self.label=[]
  def handle_starttag(self,tag,attrs):
   if tag=='a':self.url=dict(attrs).get('href');self.label=[]
  def handle_data(self,data):
   if self.url:self.label.append(data)
  def handle_endtag(self,tag):
   if tag=='a' and self.url:
    url=urllib.parse.urljoin('https://commons.wikimedia.org/',self.url)
    if url.startswith(('https://','http://')):self.items.append({'label':text(' '.join(self.label)),'url':url})
    self.url=None
 parser=Links();parser.feed(raw or '');return parser.items
def attribution_metadata(meta,group,key,record):
 """Keep all authors and the requested credit line, including derivative authors.

 File-page licensing claims and independent brand rights are distinct facts.
 Neither a Commons tag nor this metadata is a trademark permission grant.
 """
 val=lambda field:text(meta.get(field,{}).get('value',''))
 record.update({'licenseName':val('LicenseShortName'),'licenseUrl':val('LicenseUrl') or None,'attribution':val('Attribution') or record.get('creator') or 'Unknown author','attributionRequired':val('AttributionRequired').lower()=='true','creatorLinks':metadata_links(meta.get('Artist',{}).get('value','')),'sourceCredit':val('Credit'),'sourceCreditLinks':metadata_links(meta.get('Credit',{}).get('value','')),'rightsRestrictions':[x for x in val('Restrictions').split('|') if x],'copyrightStatusAsReported':val('Copyrighted'),'modifications':['Downloaded Commons 800px thumbnail; interface may crop for the portrait frame.'] if group=='drivers' else ['Original SVG artwork retained.'] if record['url'].endswith('.svg') else ['File encoding/size may differ; brand artwork is not redrawn.']})
 if key=='charles-leclerc':record['creator']='Gabriel Hutchinson / WikiPortraits'
 if key=='ayrton-senna':
  record['creator']='Gabriele; colour balance and cleanup: Hohum (2014)'
  record['derivativeContributors']=[{'name':'Hohum','role':'Colour balance and cleanup, 2014-05-01','sourceUrl':record['sourceUrl']+'#filehistory'}]
 if key=='michael-schumacher':record['date']='2005-09-21'
 if key=='sauber' and not record.get('creator'):record['creator']='Unknown author (Commons file page)'
 record['creditLine']=' · '.join(dict.fromkeys(x for x in [record.get('creator'),record.get('attribution'),record.get('fileName'),record.get('licenseName')] if x))
 if group=='teams':
  record['trademarkStatus']='品牌与车队标志用于资料识别；商标权仍归各权利人。文件版权标签不等于商标授权，不表示官方合作或背书。'
  record['rightsStatus']='commons-pd-textlogo' if key in ['ferrari','mercedes','mclaren','williams','alpine','haas','audi'] else 'commons-file-license-claim'
  record['license']='Commons文件页标注：'+record['license']
  record['rightsReview']={'date':ACCESSED,'source':record['sourceUrl'],'scope':'文件版权标注与来源核对；不作所有国家、所有用途的合法性结论。'}
  notes={
   'red-bull':'文件页使用PD-ineligible标签，作者未知；这是Commons的版权判断，不是Red Bull的公开许可。早期2005–2012版本。',
   'aston-martin':'文件页作者未知，来源YouGov，上传者标注CC BY 4.0；未提供品牌权利人明确开放设计版权的证据。',
   'cadillac':'CC0为上传者TedNauru的自行声明，未找到Cadillac对底层品牌设计或商标作CC0放弃的声明。',
   'sauber':'文件页作者未填写，来源Sauber官网，标注CC BY-SA 4.0；不能将上传者标签表述为Sauber的开放许可。',
   'brabham':'CC BY-SA 3.0适用于Mr.choppers拍摄的徽标实物照片；底层Repco-Brabham品牌权利另行保留。'}
  record['rightsReview']['notes']=notes.get(key,'文件页使用PD-textlogo，理由为简单字形/几何图形；同时保留品牌商标说明。')
  record['displayAllowed']=key in ['ferrari','mercedes','mclaren','williams','alpine','haas','audi','brabham']
  record['displayPolicy']='inline-with-attribution' if record['displayAllowed'] else 'source-card-only'
  record['displayReason']='PD-textlogo文件用于品牌资料识别。' if record['rightsStatus']=='commons-pd-textlogo' else '作者自拍实物徽标照片，采用CC BY-SA 3.0并保留完整署名。' if key=='brabham' else record['rightsReview']['notes']
 else:
  record['displayAllowed']=True
  record['displayPolicy']='inline-with-attribution'
  record['displayReason']='作者自拍或可核对原始出处的CC/PD照片，依文件页许可、指定署名和修改说明展示。'
 record['displayReviewed']=RIGHTS_REVIEWED
 return record
def commons_info(titles):
 result={}
 for start in range(0,len(titles),40):
  params={'action':'query','format':'json','titles':'|'.join('File:'+x for x in titles[start:start+40]),'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':800,'redirects':1}
  data=json.loads(fetch('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)))
  for row in data.get('query',{}).get('pages',{}).values():
   if row.get('imageinfo'):result[row['title'].removeprefix('File:').replace('_',' ')]=row['imageinfo'][0]
 return result
def date_value(raw):
 s=text(raw);m=re.search(r'\b(19\d{2}|20\d{2})(?:-(\d\d)(?:-(\d\d))?)?',s)
 return m.group(0) if m else None
def write(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
CURRENT_TEAM_KEYS={'mercedes':'mercedes','ferrari':'ferrari','mclaren':'mclaren','red-bull':'redbullracing','racing-bulls':'racingbulls','alpine':'alpine','haas':'haasf1team','audi':'audi','williams':'williams','aston-martin':'astonmartin','cadillac':'cadillac'}
MODERN_ARCHIVE_FILES={
 'alfa-romeo':('Alfa Romeo F1 Team Stake Logo.svg','2023 Alfa Romeo F1 Team Stake'),
 'alphatauri':('Scuderia Alpha-Tauri.svg','2020–2023 Scuderia AlphaTauri'),
 'arrows':('Arrows Grand Prix logo.png','Arrows final F1 identity, through 2002'),
 'bar':('British american racing logo.png','British American Racing, through 2005'),
 'benetton':('Benetton Formula logo.jpg','Benetton Formula, through 2001'),
 'bmw-sauber':('BMW Sauber F1 Team logo.png','BMW Sauber, through 2009'),
 'brawn':('Brawn GP logo.svg','2009 Brawn GP'),
 'caterham':('Caterham F1 Team logo.svg','Caterham August 2014 official press pack'),
 'force-india':('Force India.svg','Force India F1 team identity, through 2018'),
 'honda':('Logo Honda F1 Racing.svg','Honda Racing F1 Team 2006–2008'),
 'hrt':('HRT F1 TEAM 2012.svg','2012 HRT Formula 1 Team'),
 'jaguar':('Jaguar Racing Logo.png','Jaguar Racing final Formula 1 identity, through 2004; distinct from Formula E'),
 'jordan':('Jordan Grand Prix logo.png','Jordan Grand Prix, through 2005'),
 'kick-sauber':('Logo of Stake F1 Team Kick Sauber.png','Stake F1 Team Kick Sauber 2024–2025'),
 'lotus-f1':('Lotus F1 Team logo.png','Lotus F1 Team 2012–2015'),
 'lotus-racing':('Team lotus 2010-11.png','Lotus Racing / Team Lotus 2010–2011'),
 'manor':('ManorF1Logo.png','2016 Manor Racing'),
 'marussia':('Marussia F1.png','Marussia F1 identity, through 2015'),
 'midland':('Midland F1 Racing logo.png','2006 Midland F1 Racing'),
 'minardi':('Minardi F1 Team.svg','Minardi F1 Team, through 2005'),
 'prost':('Prost Grand Prix Formula One Logo.png','Prost Grand Prix, through 2001'),
 'racing-point':('BWT Racing Point Logo.svg','2020 BWT Racing Point'),
 'rb':('VCARB F1 logo.svg','2024 Visa Cash App RB'),
 'renault':('Renault DP World F1 Team.png','2020 Renault DP World F1 Team final-season identity'),
 'sauber':('Sauber Motorsport SVG logo (2023).svg','Sauber Motorsport latest standalone corporate identity, 2023'),
 'spyker':('Spyker F1 Team logo.png','2007 Spyker F1 Team'),
 'super-aguri':('SuperAguri logo.svg','Super Aguri F1, through 2008'),
 'toro-rosso':('Scuderia Toro Rosso logo.svg','Scuderia Toro Rosso, through 2019'),
 'toyota':('Panasonic Toyota Racing logo.svg','Panasonic Toyota Racing, through 2009'),
 'virgin':('Virgin Racing logo.png','Virgin Racing identity, through 2011')}
def archived_marks():
 """Preserve actual archived marks and their source attribution; never redraw."""
 import io
 from PIL import Image
 import xml.etree.ElementTree as ET
 titles=[x[0] for x in MODERN_ARCHIVE_FILES.values()]
 params={'action':'query','format':'json','titles':'|'.join('File:'+x for x in titles),'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':320,'redirects':1}
 cache=ROOT/'research/upstream/modern-team-marks.json'
 if cache.exists():data=json.loads(cache.read_text(encoding='utf-8'))
 else:
  data=json.loads(fetch('https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode(params)))
  write(cache,data)
 info={p['title'].removeprefix('File:').replace('_',' '):p['imageinfo'][0] for p in data['query']['pages'].values() if p.get('imageinfo')}
 out=json.loads((ROOT/'research/brand-media.json').read_text(encoding='utf-8'))
 def get(job):
  key,(title,version)=job;i=info[title];meta=i.get('extmetadata',{});val=lambda k:text(meta.get(k,{}).get('value',''))
  vector=title.lower().endswith('.svg');url=i['url'] if vector else i.get('thumburl',i['url'])
  ext='.svg' if vector else '.png';target=ROOT/'public/media/teams'/(key+'-latest'+ext)
  raw=target.read_bytes() if target.exists() else fetch(url)
  if vector:
   svg=ET.fromstring(raw)
   if any(x.tag.rsplit('}',1)[-1]=='script' for x in svg.iter()):raise ValueError('Unexpected script in source SVG')
   target.write_bytes(raw);width,height=i.get('width'),i.get('height')
  else:
   image=Image.open(io.BytesIO(raw));image.thumbnail((480,320));image.save(target,'PNG');width,height=image.size
  creator=val('Artist') or key+' / original brand rights holder; file-page attribution retained in source'
  record={'url':'/media/teams/'+target.name,'sourceUrl':i['descriptionurl'],'assetSourceUrl':url,'creator':creator,'license':'真实历史品牌/车队标识；底层设计版权与商标归相应权利人，用于小尺寸赛事资料识别，不声称开放许可。','licenseName':'Copyright and trademark reserved; file license recorded separately','licenseAsReported':val('LicenseShortName'),'licenseUrl':val('LicenseUrl') or None,'sourceCredit':val('Credit'),'sourceCreditLinks':metadata_links(meta.get('Credit',{}).get('value','')),'creatorLinks':metadata_links(meta.get('Artist',{}).get('value','')),'caption':version+'；真实档案标识，非重新绘制。','version':version,'fileName':title,'sourceWidth':i.get('width'),'sourceHeight':i.get('height'),'width':width,'height':height,'displayAllowed':True,'displayPolicy':'editorial-trademark-identification','displayReviewed':RIGHTS_REVIEWED,'accessed':RIGHTS_REVIEWED,'rightsStatus':'archived-trademark-identification','trademarkStatus':'版权、商标及历史冠名权由相应权利人保留，不表示官方合作或背书。','logoTone':'dark','modifications':['Original SVG retained.'] if vector else ['Source raster resized for small identification display and encoded as PNG; artwork unchanged.']}
  record['creditLine']=creator+' · '+title+' · copyright / trademark retained'
  return key,record
 with ThreadPoolExecutor(max_workers=3) as pool:
  for f in as_completed([pool.submit(get,x) for x in MODERN_ARCHIVE_FILES.items()]):
   try:
    key,record=f.result();out['teams'][key]=record;print('ARCHIVE',key,flush=True)
    for p in [ROOT/'research/brand-media.json',ROOT/'public/data/brand-media.json']:write(p,out)
   except Exception as exc:print('ARCHIVE ERROR',str(exc),flush=True)
 out['coverage']=[x for x in out['coverage'] if x.get('id') not in MODERN_ARCHIVE_FILES]
 for p in [ROOT/'research/brand-media.json',ROOT/'public/data/brand-media.json']:write(p,out)
 return out
def current_marks():
 """Download exact official 2026 assets observed on formula1.com/en/teams.

 New user direction permits small editorial trademark identification, while
 copyright and trademark ownership are recorded rather than called open.
 """
 out=json.loads((ROOT/'research/brand-media.json').read_text(encoding='utf-8'))
 def get(job):
  key,name=job;url=f'https://media.formula1.com/image/upload/c_fit,w_320/q_auto/v1740000001/common/f1/2026/{name}/2026{name}logowhite.webp'
  raw=fetch(url);target=ROOT/'public/media/teams'/(key+'-2026-official.webp');target.write_bytes(raw)
  from PIL import Image
  with Image.open(target) as im:width,height=im.size;im.verify()
  record={'url':'/media/teams/'+target.name,'sourceUrl':'https://www.formula1.com/en/teams','assetSourceUrl':url,'creator':'Formula 1 / respective team and brand rights holders','license':'官方F1现役队标资产；版权与商标权由相应权利人保留。用于小尺寸赛事资料识别，不声明开放许可或官方背书。','licenseName':'Copyright and trademark reserved','licenseUrl':None,'caption':'2026现役车队官方识别标志（F1官方网站当前teams页）。','version':'2026 current official F1 team mark','displayAllowed':True,'displayPolicy':'editorial-trademark-identification','displayReviewed':RIGHTS_REVIEWED,'accessed':RIGHTS_REVIEWED,'rightsStatus':'official-trademark-identification','trademarkStatus':'车队与品牌商标权保留；不表示授权合作或背书。','creditLine':'Formula 1 / respective team rights holders · 2026 official team mark · copyright and trademark reserved','width':width,'height':height,'logoTone':'light'}
  return key,record
 with ThreadPoolExecutor(max_workers=3) as pool:
  for f in as_completed([pool.submit(get,x) for x in CURRENT_TEAM_KEYS.items()]):
   key,r=f.result();out['teams'][key]=r;print('CURRENT',key,flush=True)
 # Save the eleven current marks before fetching independent factory badges.
 out['coverage']=[x for x in out['coverage'] if x.get('id') not in CURRENT_TEAM_KEYS]
 for p in [ROOT/'research/brand-media.json',ROOT/'public/data/brand-media.json']:write(p,out)
 return out
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--metadata-cache',type=Path,help='Optional existing Commons API JSON cache directory for reproducible offline metadata review');parser.add_argument('--current-teams',action='store_true',help='Refresh official current team marks, preserving all other media');parser.add_argument('--archived-teams',action='store_true',help='Refresh actual final-era modern archived marks, preserving other media');args=parser.parse_args()
 if args.current_teams:current_marks();return
 if args.archived_teams:archived_marks();return
 titles=list(DRIVER_FILES.values())+[x[0] for key,x in TEAM_FILES.items() if key!='lotus']
 if args.metadata_cache:
  info={}
  for p in args.metadata_cache.glob('atlas-brand-*-metadata.json'):
   d=json.loads(p.read_text(encoding='utf-8'))
   for x in d.get('query',{}).get('pages',{}).values():
    if x.get('imageinfo'):info[x['title'].removeprefix('File:').replace('_',' ')]=x['imageinfo'][0]
  missing=[x for x in titles if x.replace('_',' ') not in info]
  info.update(commons_info(missing))
 else:info=commons_info(titles)
 out={'drivers':{},'teams':{},'seasonPoster':POSTER,'sources':[],'coverage':[]}
 jobs=[]
 for group,items in [('drivers',DRIVER_FILES),('teams',TEAM_FILES)]:
  for key,item in items.items():
   if group=='teams' and key=='lotus':continue
   title,caption=(item,'真实车手档案照片；拍摄时间及作者以原始图片说明为准。') if group=='drivers' else item
   i=info.get(title.replace('_',' '))
   if not i:out['coverage'].append({'id':key,'status':'unavailable','reason':'Commons file missing; never fabricate a replacement'});continue
   m=i.get('extmetadata',{});lic=text(m.get('LicenseShortName',{}).get('value'));licurl=text(m.get('LicenseUrl',{}).get('value'));creator=text(m.get('Artist',{}).get('value'));rawdate=m.get('DateTimeOriginal',{}).get('value','');description=text(m.get('ImageDescription',{}).get('value'))
   if group=='drivers' and not(lic in ['Public domain','CC0'] or lic.startswith('CC BY')):out['coverage'].append({'id':key,'status':'not-downloaded','reason':'Photo does not carry requested CC/PD license','sourceUrl':i['descriptionurl']});continue
   if group=='drivers' and i.get('width',0)<800:out['coverage'].append({'id':key,'status':'low-resolution','reason':'Original is narrower than 800px; do not upscale'});continue
   vector=title.lower().endswith('.svg');ext='.svg' if vector else '.png' if title.lower().endswith('.png') else '.jpg';target=ROOT/'public'/'media'/group/(key+ext)
   remote=i['url'] if vector else i.get('thumburl',i['url'])
   record={'url':'/media/'+group+'/'+target.name,'sourceUrl':i['descriptionurl'],'creator':creator,'license':lic+((' · '+licurl) if licurl else ''),'date':date_value(rawdate),'dateRaw':text(rawdate),'caption':caption,'sourceCaption':description[:600],'sourceWidth':i.get('width'),'sourceHeight':i.get('height'),'width':i.get('width') if vector else i.get('thumbwidth',i.get('width')),'height':i.get('height') if vector else i.get('thumbheight',i.get('height')),'fileName':title,'accessed':ACCESSED}
   if group=='teams':record['license']+='；品牌/车队商标仍归权利人，供资料识别，不表示官方合作或背书。'
   attribution_metadata(m,group,key,record)
   if not record['displayAllowed']:
    record.pop('url',None)
    out[group][key]=record
    out['sources'].append({'id':group+'-'+key,'title':record['fileName'],'url':record['sourceUrl'],'publisher':'Wikimedia Commons / credited author','accessed':ACCESSED})
    out['coverage'].append({'id':key,'status':'source-card-only','sourceUrl':record['sourceUrl'],'notes':record['displayReason']})
    continue
   jobs.append((group,key,target,remote,record))
 def save(job):
  group,key,target,remote,record=job;target.parent.mkdir(parents=True,exist_ok=True)
  if not target.exists() or target.stat().st_size<100:target.write_bytes(fetch(remote))
  return group,key,target,record
 with ThreadPoolExecutor(max_workers=2) as pool:
  for f in as_completed([pool.submit(save,j) for j in jobs]):
   try:
    group,key,target,record=f.result();out[group][key]=record;out['sources'].append({'id':group+'-'+key,'title':record['fileName'],'url':record['sourceUrl'],'publisher':'Wikimedia Commons / credited author','accessed':ACCESSED});print(group,key,target.stat().st_size,flush=True)
   except Exception as e:out['coverage'].append({'status':'download-error','reason':str(e)});print('DOWNLOAD ERROR',str(e),flush=True)
 # The official heritage mark is authentic but has no open republication license.
 # Keep a source card, with no downloadable or hotlinked public image.
 from PIL import Image
 lotus_source='https://classicteamlotus.co.uk/en/'
 out['teams']['lotus']={'sourceUrl':lotus_source,'creator':'Classic Team Lotus Limited','license':'© Classic Team Lotus Limited；官方真实品牌标识，版权与商标保留。此记录不声称开放许可或官方合作。','caption':'Classic Team Lotus官方历史传承品牌标志来源，用于经典Team Lotus资料；不是2012–2015 Lotus F1 Team标志。','accessed':ACCESSED,'licenseName':'All rights reserved','licenseUrl':None,'attribution':'Classic Team Lotus Limited','creatorLinks':[{'label':'Classic Team Lotus Limited','url':lotus_source}],'creditLine':'Classic Team Lotus Limited · official Classic Team Lotus mark · © Classic Team Lotus Limited','rightsStatus':'official-rights-reserved','trademarkStatus':'Classic Team Lotus品牌与商标保留，资料识别不表示官方合作或背书。','rightsReview':{'date':RIGHTS_REVIEWED,'source':lotus_source,'notes':'官网可确认来源真实性；未发现可供第三方公开复制的开放许可，不能将此标志列作CC/PD素材。'},'displayAllowed':False,'displayPolicy':'source-card-only','displayReason':'官方来源真实，版权保留；未找到第三方公开复制许可，只展示来源链接。','displayReviewed':RIGHTS_REVIEWED}
 out['sources'].append({'id':'official-classic-team-lotus-mark','title':'Classic Team Lotus official brand mark','url':lotus_source,'publisher':'Classic Team Lotus Limited','accessed':ACCESSED})
 out['coverage'].append({'id':'lotus','status':'source-card-only','sourceUrl':lotus_source,'notes':out['teams']['lotus']['displayReason']})
 for key,record in out['teams'].items():
  if record.get('url','').endswith('.jpg'):
   original=ROOT/'public'/record['url'].lstrip('/'); png=original.with_suffix('.png'); image=Image.open(original); image.save(png,'PNG');record['url']='/media/teams/'+png.name;record['fileConversion']='JPEG to PNG encoding only; source artwork unchanged'
 out['sources'].append({'id':'official-poster-candidate','title':POSTER['title'],'url':POSTER['sourceUrl'],'publisher':'Official Mercedes-AMG PETRONAS F1 Team Store','accessed':ACCESSED})
 out['sources'].append({'id':'commons-reuse-policy','title':'Commons: Reusing content outside Wikimedia','url':'https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia','publisher':'Wikimedia Commons','accessed':ACCESSED})
 for group in ('drivers','teams'):
  for record in out[group].values():
   if (record.get('licenseUrl') or '').startswith('http://creativecommons.org/'):
    record['licenseSourceUrl']=record['licenseUrl']
    record['licenseUrl']='https://'+record['licenseUrl'][7:]
   if record.get('displayAllowed') and record.get('url'):
    record['fileSha256']=hashlib.sha256((ROOT/'public'/record['url'].lstrip('/')).read_bytes()).hexdigest()
 out['drivers']=dict(sorted(out['drivers'].items()));out['teams']=dict(sorted(out['teams'].items()))
 for p in [ROOT/'research'/'brand-media.json',ROOT/'public'/'data'/'brand-media.json']:write(p,out)
 print('RESULT',len(out['drivers']),'drivers',len(out['teams']),'teams','gaps',out['coverage'])
if __name__=='__main__':main()
