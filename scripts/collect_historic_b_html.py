"""Identify historic-b racing-driver photo candidates from ordinary biography HTML.

The rate-limited MediaWiki API is deliberately not queried. A matching racing
biography and birth date are checked before its lead photograph is nominated.
Commons licensing and visual review remain separate publication requirements.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.error

import fetch_driver_photos as shared

ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa/photos-historic-b'
OUTPUT=ROOT/'research/photo-batches/historic-b-candidates.json'
TITLES={**shared.TITLES,'peter-collins':'Peter Collins (racing driver)',
 'bob-anderson':'Bob Anderson (racing driver)','bill-johnson':'Bill Johnson (racing driver)',
 'alexander-dunne':'Alex Dunne','bobby-grim':'Bobby Grim','jim-hurtubise':'Jim Hurtubise'}

def plain(raw):
 raw=re.sub(r'<(?:style|script)\b[^>]*>.*?</(?:style|script)>',' ',raw,flags=re.S|re.I)
 return shared.clean(raw)

def load_page(title):
 key=hashlib.sha256(title.encode()).hexdigest()[:16]
 cache=QA/'html'/f'{key}.html.gz'
 if cache.exists():return gzip.decompress(cache.read_bytes()).decode('utf-8'),title
 url='https://en.wikipedia.org/wiki/'+urllib.parse.quote(title.replace(' ','_'))
 time.sleep(.8)
 request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; GrandPrixAtlas/1.0) '})
 with urllib.request.urlopen(request,timeout=25) as response:
  raw=response.read();canonical=response.geturl().split('/wiki/',1)[-1]
 cache.parent.mkdir(parents=True,exist_ok=True);cache.write_bytes(gzip.compress(raw))
 return raw.decode('utf-8'),urllib.parse.unquote(canonical).replace('_',' ')

def review(d):
 title=TITLES.get(d['id'],d['name'])
 for attempt in range(2):
  raw,canonical=load_page(title)
  paragraphs=[plain(p) for p in re.findall(r'<p(?:\s[^>]*)?>.*?</p>',raw,re.S)]
  lead=' '.join(p for p in paragraphs if p)[:5000]
  birthday=re.search(r'class="(?:bday|[^" ]+ bday)"[^>]*>(\d{4}-\d{2}-\d{2})',raw)
  identity=shared.is_driver({'extract':lead})
  birth_ok=not birthday or not d.get('dateOfBirth') or birthday.group(1)==d['dateOfBirth']
  if identity and birth_ok:break
  if attempt or d['id'] in TITLES:return {'id':d['id'],'gap':'Biography identity or birth date not matched','title':title}
  title=d['name']+' (racing driver)'
 image=re.search(r'<td\b[^>]*class="[^"]*infobox-image[^"]*"[^>]*>(.*?)</td>',raw,re.S)
 if not image:return {'id':d['id'],'gap':'No lead photo in matched biography','title':title}
 file=re.search(r'(?:href|resource)="[^"]*/(?:wiki/)?File:([^"?#]+)',image.group(1))
 if not file:return {'id':d['id'],'gap':'No named photo source in infobox','title':title}
 filename=urllib.parse.unquote(html.unescape(file.group(1))).replace('_',' ')
 if filename.lower().endswith(('.svg','.pdf','.djvu')):return {'id':d['id'],'gap':'Lead image is not a photograph','title':title}
 if d['id'] in shared.REJECTED_LEAD_PHOTOS:return {'id':d['id'],'gap':shared.REJECTED_LEAD_PHOTOS[d['id']],'title':title}
 return {'id':d['id'],'name':d['name'],'title':canonical,'articleUrl':'https://en.wikipedia.org/wiki/'+urllib.parse.quote(canonical.replace(' ','_')),'file':filename,'birthDateMatch':birthday.group(1) if birthday else None,'identityExcerpt':lead[:650]}

def main():
 ids=set(shared.read(ROOT/'research/photo-batches/historic-b.json'))
 existing={r['id']:r for r in shared.read(OUTPUT)} if OUTPUT.exists() else {}
 ds=sorted([d for d in shared.read(ROOT/'public/data/index.json')['drivers'] if d['id'] in ids],key=lambda d:-d.get('starts',0))
 results=[]
 with ThreadPoolExecutor(max_workers=2) as pool:
  futures={pool.submit(review,d):d for d in ds}
  for future in as_completed(futures):
   d=futures[future]
   try:r=future.result()
   except Exception as exc:r={'id':d['id'],'gap':str(exc)}
   results.append(r)
   if 'file' in r:existing[d['id']]=r
   shared.write(OUTPUT,list(existing.values()))
   shared.write(QA/'biography-review.json',results)
   print('HTML',len(results),'/',len(ds),'candidates',len(existing),d['id'],r.get('gap',r.get('file')),flush=True)
   if '429' in r.get('gap',''):
    for f in futures:f.cancel()
    print('Rate limit encountered; no retry.',flush=True);break

if __name__=='__main__':main()
