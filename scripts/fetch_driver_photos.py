"""Collect licensed, source-identified driver photographs without generated faces.

Article leads must identify a racing driver; ambiguous people are not published.
Metadata is cached for reproducible review. Existing 28 manually reviewed photos
are preserved. Incremental downloads keep attribution, original dates and gaps.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path
import re
import ssl
import time
import urllib.parse
import urllib.request
import urllib.error

from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'research/upstream/driver-photos'
OUTPUT=ROOT/'research/driver-photos.json'
DEST=ROOT/'public/media/drivers-history'
ACCESSED='2026-10-19'
TITLES={
 'alan-jones':'Alan Jones (racing driver)','tom-jones':'Tom Jones (racing driver)',
 'john-taylor':'John Taylor (racing driver)','dennis-taylor':'Dennis Taylor (racing driver)',
 'mike-taylor':'Mike Taylor (racing driver)','michael-taylor':'Mike Taylor (racing driver)',
 'peter-whitehead':'Peter Whitehead (racing driver)','paul-hawkins':'Paul Hawkins (racing driver)',
 'roberto-moreno':'Roberto Moreno','john-watson':'John Watson (racing driver)',
 'bill-whitehouse':'Bill Whitehouse','bill-white':'Bill White (racing driver)',
 'mike-fisher':'Mike Fisher (racing driver)','mike-harris':'Mike Harris (racing driver)',
 'bob-scott':'Bob Scott (racing driver)','david-murray':'David Murray (racing driver)',
 'jimmy-jackson':'Jimmy Jackson (racing driver)','bill-holland':'Bill Holland',
 'ian-stewart':'Ian Stewart (racing driver)','jim-hall':'Jim Hall (racing driver)',
 'robert-obrien':"Robert O'Brien (racing driver)",
 'james-hunt':'James Hunt','jackie-stewart':'Jackie Stewart',
}
PHOTO_FILES={'mike-hawthorn':'Hawthorn podium Nurburgring 1957 (cropped).jpg'}
REJECTED_LEAD_PHOTOS={
 'johnny-claes':'Museum car photograph; does not depict the named driver.',
 'andre-pilette':'2011 museum car photograph; does not depict the named driver.',
 'adrian-campos':'Endurance car shared by three drivers; person driving at capture not established.',
 'beppe-gabbiani':'Endurance car shared by three drivers; person driving at capture not established.',
}

def clean(value):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',str(value or '')))).strip()
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 temporary=path.with_suffix(path.suffix+'.tmp')
 temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 temporary.replace(path)
def fetch(url):
 for attempt in range(2):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; GrandPrixAtlas/1.0)'}),timeout=25) as response:return response.read()
  except urllib.error.HTTPError:raise
  except (urllib.error.URLError,ssl.SSLError,TimeoutError):
   if attempt:raise
   time.sleep(.6)
def query(params,path,offline,host='en.wikipedia.org'):
 if path.exists():return read(path)
 if offline:return {}
 data=json.loads(fetch('https://'+host+'/w/api.php?'+urllib.parse.urlencode({'action':'query','format':'json',**params})))
 write(path,data);time.sleep(2);return data
def page_by_title(data,title):
 q=data.get('query',{})
 for _ in range(3):
  title=next((r['to'] for kind in ('normalized','redirects') for r in q.get(kind,[]) if r['from']==title),title)
 return next((p for p in q.get('pages',{}).values() if p['title']==title),{})
def is_driver(page):
 return bool(re.search(r'(racing(?: and rally)? driver|racecar driver|race car driver|racing-driver|Formula One driver|Formula 1 driver|racing motorist|automobile racer|motor racing driver|racing competitor)',page.get('extract',''),re.I))
def save(out):
 out['sources']=[{'id':'driver-photo-'+key,'title':r['fileName'],'url':r['sourceUrl'],'publisher':'Wikimedia / credited photographer','accessed':r['accessed']} for key,r in out['drivers'].items()]
 out['coverage']['downloaded']=len(out['drivers']);write(OUTPUT,out)

def main():
 global OUTPUT
 parser=argparse.ArgumentParser();parser.add_argument('--offline',action='store_true');parser.add_argument('--from-cache',action='store_true',help='Review cached article identities; only file metadata/downloads use network');parser.add_argument('--thumbnail-width',type=int,choices=(330,960),default=330);parser.add_argument('--limit',type=int);parser.add_argument('--only',help='Comma separated driver IDs');parser.add_argument('--only-file',help='JSON list of driver IDs');parser.add_argument('--output',help='Separate reviewed manifest, relative to research/');parser.add_argument('--workers',type=int,choices=(1,2),default=2);args=parser.parse_args()
 if args.output:
  OUTPUT=(ROOT/'research'/args.output).resolve()
  if not OUTPUT.is_relative_to((ROOT/'research').resolve()):raise ValueError('Manifest must stay in research/')
 index=read(ROOT/'public/data/index.json');baseline=read(ROOT/'research/brand-media.json')
 old=read(OUTPUT) if OUTPUT.exists() else {}
 out={'drivers':old.get('drivers',{}),'sources':[],'coverage':{'asOf':ACCESSED,'expected':len(index['drivers']),'existingReviewedPhotos':len(baseline['drivers']),'gaps':old.get('coverage',{}).get('gaps',[]),'errors':[]}}
 DEST.mkdir(parents=True,exist_ok=True);CACHE.mkdir(parents=True,exist_ok=True)
 drivers=sorted(index['drivers'],key=lambda d:(-int(d.get('championships',0)),-int(d.get('wins',0)),-int(d.get('starts',0)),d['id']))
 only=set(read(ROOT/args.only_file)) if args.only_file else set(args.only.split(',')) if args.only else None
 selected=[d for d in drivers if (only is None or d['id'] in only) and d['id'] not in baseline['drivers'] and d['id'] not in out['drivers']]
 if args.limit:selected=selected[:args.limit]
 titles={d['id']:TITLES.get(d['id'],d['name']) for d in selected}
 cached_pages={'query':{'pages':{},'normalized':[],'redirects':[]}}
 for path in [*CACHE.glob('pages-*.json'),*CACHE.glob('alternate-*.json')]:
  cached=read(path).get('query',{});cached_pages['query']['pages'].update(cached.get('pages',{}))
  for field in ('normalized','redirects'):cached_pages['query'][field].extend(cached.get(field,[]))
 candidates=[];gaps={r['id']:r for r in out['coverage']['gaps']}
 for start in range(0,len(selected),10):
  chunk=selected[start:start+10];chunk_titles=[titles[d['id']] for d in chunk]
  key=hashlib.sha256('|'.join(chunk_titles).encode()).hexdigest()[:12]
  try:data=cached_pages if args.from_cache or all(page_by_title(cached_pages,t) for t in chunk_titles) else query({'titles':'|'.join(chunk_titles),'redirects':1,'prop':'pageimages|extracts|info|pageprops','ppprop':'wikibase_item','piprop':'name','pilicense':'free','exintro':1,'explaintext':1,'exsentences':3,'exlimit':10,'inprop':'url'},CACHE/('pages-'+key+'.json'),args.offline)
  except Exception as exc:
   out['coverage']['errors'].append({'stage':'article-review','ids':[d['id'] for d in chunk],'reason':str(exc)});save(out)
   if '429' in str(exc):break
   continue
  for d in chunk:
   if d['id'] in REJECTED_LEAD_PHOTOS:
    gaps[d['id']]={'id':d['id'],'name':d['name'],'status':'checked-image-not-person','reason':REJECTED_LEAD_PHOTOS[d['id']],'checkedAt':ACCESSED};continue
   page=page_by_title(data,titles[d['id']])
   if not page and args.from_cache:continue
   if not is_driver(page) and not args.offline and not args.from_cache and d['id'] not in TITLES:
    # One exact disambiguated follow-up; never accept a same-name actor/politician.
    alternate=d['name']+' (racing driver)'
    try:
     altkey=hashlib.sha256(alternate.encode()).hexdigest()[:12]
     alt=query({'titles':alternate,'redirects':1,'prop':'pageimages|extracts|info','piprop':'name','pilicense':'free','exintro':1,'explaintext':1,'exsentences':3,'exlimit':1,'inprop':'url'},CACHE/('alternate-'+altkey+'.json'),False)
     page=page_by_title(alt,alternate)
    except Exception:pass
   file=PHOTO_FILES.get(d['id'],page.get('pageimage'))
   if is_driver(page) and file and not file.lower().endswith(('.svg','.pdf','.djvu')):
    candidates.append((d,page,file))
   else:gaps[d['id']]={'id':d['id'],'name':d['name'],'status':'no-source-identified-photo','article':page.get('fullurl'),'reason':'No licensed lead photo in checked racing-driver article, or same-name identity not established.','checkedAt':ACCESSED}
  print('REVIEW',min(start+10,len(selected)),'/',len(selected),'candidates',len(candidates),flush=True)
 metadata={}
 files=list(dict.fromkeys(c[2].replace('_',' ') for c in candidates))
 for start in range(0,len(files),40):
  part=files[start:start+40];key=hashlib.sha256('|'.join(part).encode()).hexdigest()[:12]
  try:
   data=query({'titles':'|'.join('File:'+x for x in part),'redirects':1,'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':args.thumbnail_width},CACHE/(f'commons-files-{args.thumbnail_width}-'+key+'.json'),args.offline,'commons.wikimedia.org')
   for p in data.get('query',{}).get('pages',{}).values():
    if p.get('imageinfo'):metadata[p['title'].split(':',1)[1].replace('_',' ')]=p['imageinfo'][0]
  except Exception as exc:out['coverage']['errors'].append({'stage':'file-metadata','reason':str(exc)})
 def download(candidate):
  d,page,file=candidate;info=metadata.get(file.replace('_',' '))
  if not info:raise ValueError('No file metadata')
  meta=info.get('extmetadata',{});value=lambda k:clean(meta.get(k,{}).get('value',''))
  license_name=value('LicenseShortName');license_url=value('LicenseUrl')
  if not (license_name.startswith('CC BY') or license_name in ('Public domain','CC0')):raise ValueError('Unsupported or unconfirmed photo license: '+license_name)
  if min(info.get('width',0),info.get('height',0))<128:raise ValueError('Source too small for an identifiable archive photo')
  url=info.get('thumburl') or info['url']
  if args.offline:raise ValueError('Offline review: network download skipped')
  time.sleep(.6);raw=fetch(url)
  with Image.open(io.BytesIO(raw)) as photo:
   photo.verify()
  with Image.open(io.BytesIO(raw)) as photo:
   ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp','GIF':'.gif'}.get(photo.format)
   if not ext:raise ValueError('Unsupported source photo format')
   width,height=photo.size
  target=DEST/(d['id']+ext);target.write_bytes(raw)
  creator=value('Artist') or 'Original photographer unrecorded; see source history'
  if not license_url:
   if license_name=='Public domain':license_url='https://commons.wikimedia.org/wiki/Commons:Public_domain'
   elif license_name=='CC0':license_url='https://creativecommons.org/publicdomain/zero/1.0/'
   else:raise ValueError('Missing Creative Commons license URL')
  if license_url.startswith('http://creativecommons.org/'):license_url=license_url.replace('http://','https://',1)
  raw_date=value('DateTimeOriginal');date=re.search(r'\b(?:18|19|20)\d{2}(?:-\d{2}(?:-\d{2})?)?',raw_date)
  record={'url':'/media/drivers-history/'+target.name,'sourceUrl':info['descriptionurl'],'identitySourceUrl':page.get('fullurl'),'identityArticleTitle':page['title'],'identityVerification':'Named racing-driver article lead and associated file metadata reviewed; unrelated same-name pages rejected.','fileName':file,'assetSourceUrl':url,'creator':creator,'creatorHtml':meta.get('Artist',{}).get('value'),'creditLine':' · '.join([creator,file,license_name]),'licenseName':license_name,'license':license_name,'licenseUrl':license_url,'attribution':value('Attribution') or creator,'sourceCredit':value('Credit'),'caption':d['name']+'资料照片；拍摄场景及人物说明见原始图注。','sourceCaption':value('ImageDescription'),'date':date.group(0) if date else None,'dateRaw':raw_date or None,'dateMeaning':'来源图像/拍摄记录日期；不等同F1参赛或夺冠日期。','width':width,'height':height,'sourceWidth':info['width'],'sourceHeight':info['height'],'resolutionStatus':'archival-source-below-800px' if info['width']<800 else 'source-thumbnail-below-800px' if width<800 else 'source-at-least-800px','displayAllowed':True,'displayPolicy':'licensed-photograph-with-attribution','displayReviewed':ACCESSED,'accessed':ACCESSED,'imageKind':'driver-photo','objectPosition':'50% 28%','fileSha256':hashlib.sha256(raw).hexdigest(),'modifications':['Source-provided thumbnail; no upscaling, retouching or generated face. Interface may crop for portrait frame.']}
  return d['id'],record
 with ThreadPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(download,row):row for row in candidates}
  for future in as_completed(jobs):
   d=jobs[future][0]
   try:
    ident,record=future.result();out['drivers'][ident]=record;gaps.pop(ident,None)
    print('PHOTO',ident,record['width'],record['licenseName'],flush=True)
   except Exception as exc:gaps[d['id']]={'id':d['id'],'name':d['name'],'status':'photo-not-published','reason':str(exc),'checkedAt':ACCESSED}
   out['coverage']['gaps']=list(gaps.values());save(out)
 out['coverage']['gaps']=list(gaps.values());save(out)
 print(json.dumps({'newPhotos':len(out['drivers']),'gaps':len(gaps),'errors':out['coverage']['errors']},ensure_ascii=True),flush=True)

if __name__=='__main__':main()
