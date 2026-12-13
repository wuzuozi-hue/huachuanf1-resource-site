"""Discover Commons photographs from cached identities and ordinary biography HTML.

Does not call the throttled MediaWiki API or publish any images. Candidate files
retain the named article lead and must pass source licensing and visual review.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.parse
from lxml import html as LH
import fetch_driver_photos as base

ROOT=base.ROOT
CACHE=ROOT/'research/upstream/driver-photo-html'
GROUPS=('modern','historic-a','historic-b')

def driver_lead(text):
 return base.is_driver({'extract':text}) or bool(re.search(r'(?:participated|competed|raced|drove).{0,100}(?:Formula One|Formula 1|Indianapolis 500)',text,re.I))

def cached_lookup():
 result={'query':{'pages':{},'normalized':[],'redirects':[]}}
 for path in [*base.CACHE.glob('pages-*.json'),*base.CACHE.glob('alternate-*.json')]:
  q=base.read(path).get('query',{});result['query']['pages'].update(q.get('pages',{}))
  for key in ('normalized','redirects'):result['query'][key].extend(q.get(key,[]))
 return result

def discover(driver,cached):
 titles=list(dict.fromkeys([base.TITLES.get(driver['id'],driver['name']),driver['name']+' (racing driver)']))
 for title in titles:
  page=base.page_by_title(cached,title)
  if driver_lead(page.get('extract','')) and page.get('pageimage'):
   return {'id':driver['id'],'name':driver['name'],'title':page['title'],'articleUrl':page.get('fullurl') or 'https://en.wikipedia.org/wiki/'+urllib.parse.quote(page['title'].replace(' ','_')),'file':page['pageimage'],'identityLead':page.get('extract','')[:650],'method':'cached-racing-driver-lead'}
 for title in titles:
  path=CACHE/(hashlib.sha256(title.encode()).hexdigest()[:20]+'.html')
  try:
   url='https://en.wikipedia.org/wiki/'+urllib.parse.quote(title.replace(' ','_'))
   if path.exists():raw=path.read_bytes()
   else:
    raw=base.fetch(url);path.write_bytes(raw);time.sleep(.7)
   doc=LH.fromstring(raw)
   canonical=doc.xpath('//link[@rel="canonical"]/@href')
   paragraphs=doc.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," mw-parser-output ")]/p | //section[@data-mw-section-id="0"]/p')
   lead=base.clean(' '.join(p.text_content() for p in paragraphs[:5]))
   if not driver_lead(lead):
    # A disambiguation page may mention a driver; only an actual lead qualifies.
    continue
   birthdays=doc.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," bday ")]/text()')
   if birthdays and driver.get('dateOfBirth') and birthdays[0].strip()!=driver['dateOfBirth']:
    return {'id':driver['id'],'status':'identity-birth-conflict','article':canonical[0] if canonical else url,'births':birthdays}
   for image in doc.xpath('//table[contains(concat(" ",normalize-space(@class)," ")," infobox ")]//img'):
    src=image.get('src','')
    if '/wikipedia/commons/' not in src:continue
    try:
     if min(int(image.get('width','0')),int(image.get('height','0')))<90:continue
    except ValueError:continue
    anchors=image.xpath('ancestor::a[@href]')
    if not anchors:continue
    href=urllib.parse.unquote(anchors[-1].get('href',''))
    if 'File:' not in href:continue
    file=href.split('File:',1)[1].split('#',1)[0]
    if file.lower().endswith(('.svg','.pdf','.djvu')):continue
    return {'id':driver['id'],'name':driver['name'],'title':base.clean(''.join(doc.xpath('//*[@id="firstHeading"]//text()'))) or title,'articleUrl':canonical[0] if canonical else url,'file':file,'identityLead':lead[:650],'method':'racing-driver-biography-infobox-on-commons'}
   return {'id':driver['id'],'status':'no-free-infobox-photograph','article':canonical[0] if canonical else url,'identityLead':lead[:650]}
  except Exception as exc:
   if '429' in str(exc):raise
   if title==titles[-1]:return {'id':driver['id'],'status':'article-unavailable','reason':str(exc)}
 return {'id':driver['id'],'status':'racing-driver-identity-not-established'}

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=4);parser.add_argument('--group',choices=GROUPS);args=parser.parse_args()
 CACHE.mkdir(parents=True,exist_ok=True)
 index=base.read(ROOT/'public/data/index.json');media=base.read(ROOT/'research/brand-media.json')['drivers'];lookup={d['id']:d for d in index['drivers']}
 assigned={g:set(base.read(ROOT/f'research/photo-batches/{g}.json')) for g in GROUPS if not args.group or g==args.group}
 candidates={};review={}
 for group in assigned:
  path=ROOT/f'research/photo-batches/{group}-candidates.json'
  candidates[group]={d['id']:d for d in base.read(path)} if path.exists() else {}
 def save():
  for group in assigned:base.write(ROOT/f'research/photo-batches/{group}-candidates.json',list(candidates[group].values()))
  base.write(ROOT/'research/driver-photo-html-identity-review.json',list(review.values()))
 rows=sorted([lookup[key] for group,ids in assigned.items() for key in ids if key not in media and key not in candidates[group]],key=lambda d:(0 if d['years'] and max(d['years'])>=1980 else 1,-d.get('starts',0),d['id']))
 cached=cached_lookup();done=0
 with ThreadPoolExecutor(max_workers=args.workers) as pool:
  jobs={pool.submit(discover,d,cached):d for d in rows}
  for future in as_completed(jobs):
   d=jobs[future];done+=1
   try:
    result=future.result();review[d['id']]=result
    if result.get('file'):
     group=next(g for g in assigned if d['id'] in assigned[g]);candidates[group][d['id']]=result
   except Exception as exc:
    review[d['id']]={'id':d['id'],'status':'source-unavailable','reason':str(exc)}
    if '429' in str(exc):
     for job in jobs:job.cancel()
     save();print('STOP source returned 429; queued requests cancelled',flush=True);break
   if done%10==0:save();print('REVIEW',done,'/',len(rows),'candidates',{g:len(v) for g,v in candidates.items()},flush=True)
 save();print('DONE',done,'/',len(rows),'candidates',{g:len(v) for g,v in candidates.items()},flush=True)

if __name__=='__main__':main()
