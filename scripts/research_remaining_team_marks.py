"""Discover public historical-car illustrations for the unfilled constructor IDs.

This command only prepares a review queue. Discovery is never automatic approval
to reproduce a candidate or to call a car photograph a team crest.
"""
import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'research/upstream/team-mark-review'
ARTICLES={
 'alfa-special':'Alfa Special','apollon':'Apollon (Formula One)',
 'arzani-volpini':'Arzani-Volpini','aston-butterworth':'Aston Butterworth',
 'balsa':'Balsa (car)','behra-porsche':'Behra-Porsche','bellasi':'Bellasi',
 'bmw':'BMW 269','boro':'Boro (Formula One)','brp':'British Racing Partnership',
 'cisitalia':'Cisitalia D46','de-tomaso':'De Tomaso 505/38',
 'derrington-francis':'Derrington-Francis','eifelland':'Eifelland',
 'emeryson':'Emeryson','enb':'Écurie Nationale Belge','era':'English Racing Automobiles',
 'ferguson':'Ferguson P99','frank-williams-racing-cars':'Williams FW04',
 'fry':'Fry (racing team)','gilby':'Gilby','greifzu':'Rudolf Krause',
 'hill':'Embassy Hill','iso-marlboro':'Iso-Marlboro','jbw':'JBW',
 'kauhsen':'Kauhsen','klenk':'Klenk','lds':'LDS (automobile)',
 'lec':'LEC Refrigeration Racing','leyton-house':'Leyton House Racing',
 'lyncar':'Lyncar','martini':'Martini MK23','maserati':'Maserati 250F',
 'mcguire':'McGuire (Formula One)','merzario':'Merzario','modena':'Modena Team',
 'osca':'O.S.C.A.','politoys':'Politoys FX3','porsche':'Porsche 804',
 'protos':'Protos (racing car)','rebaque':'Rebaque HR100','shannon':'Shannon SH1',
 'simca-gordini':'Simca Gordini Type 15','stebro':'Stebro','tec-mec':'Tec-Mec',
 'theodore':'Theodore Racing','token':'Token Racing','trojan':'Trojan 103',
 'venturi':'Venturi LC92','veritas':'Veritas (automobile)','wolf-williams':'Wolf–Williams FW05',
 'kuzma':'Kuzma (constructor)','watson':'Watson (constructor)',
 'epperly':'Epperly (constructor)','lesovsky':'Lesovsky','ewing':'Ewing (constructor)',
 'deidt':'Deidt','nichels':'Nichels','trevis':'Trevis','wetteroth':'Wetteroth',
}

def get(params):
 url='https://en.wikipedia.org/w/api.php?'+urllib.parse.urlencode(params)
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GrandPrixAtlas/1.0 (public historical source review)'}),timeout=25) as response:
  return json.load(response)

def main():
 p=argparse.ArgumentParser();p.add_argument('--offline',action='store_true');args=p.parse_args()
 index=json.loads((ROOT/'public/data/index.json').read_text(encoding='utf-8'))
 media=json.loads((ROOT/'research/brand-media.json').read_text(encoding='utf-8'))
 pending=[e for e in index['constructors'] if e['years'] and max(e['years'])<2000 and not media['teams'][e['id']].get('url')]
 DEST.mkdir(parents=True,exist_ok=True)
 titles={e['id']:ARTICLES.get(e['id'],e['name']+' (constructor)') for e in pending}
 pages=[]
 for number,start in enumerate(range(0,len(titles),40)):
  path=DEST/f'articles-{number}.json'
  if not path.exists() and not args.offline:
   data=get({'action':'query','format':'json','titles':'|'.join(list(titles.values())[start:start+40]),'prop':'pageimages|info','piprop':'name','inprop':'url','redirects':1})
   path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
  if path.exists():pages.append(json.loads(path.read_text(encoding='utf-8')))
 queue=[]
 for ident,title in titles.items():
  found=None
  for batch in pages:
   target=next((r['to'] for r in batch.get('query',{}).get('redirects',[]) if r['from']==title),title)
   found=next((r for r in batch.get('query',{}).get('pages',{}).values() if r['title']==target),None)
   if found:break
  queue.append({'id':ident,'article':title,'page':found,'reviewStatus':'candidate-needs-human-identity-and-rights-review' if found and found.get('pageimage') else 'no-lead-image-in-checked-article','checkedAt':'2026-10-19'})
 (DEST/'review-queue.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2),encoding='utf-8')
 for row in queue:
  print(row['id']+': '+str((row['page'] or {}).get('pageimage','NO IMAGE')),flush=True)

if __name__=='__main__':main()
