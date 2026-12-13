import json,zipfile,csv,io,re,subprocess,datetime,concurrent.futures
from pathlib import Path
cache=Path('research/upstream/official')
version=json.loads(Path('research/data-release.json').read_text())['version']
data={}
def season(y):
 p=cache/f'{y}-races.html'
 if not p.exists():
  subprocess.run(['curl.exe','-fsSL','--max-time','24','--retry','2',f'https://www.formula1.com/en/results/{y}/races','-o',str(p)])
 if not p.exists():return
 html=p.read_text(encoding='utf8')
 dates={}
 for tr in re.findall('<tr[^>]*>(.*?)</tr>',html,re.S):
  link=re.search(r'href="(/en/results/'+str(y)+r'/races/\d+/[a-z0-9-]+/race-result)"',tr)
  date=re.search(r'\b(\d{1,2} [A-Z][a-z]{2})\b',re.sub('<[^>]+>',' ',tr))
  if link and date:dates[datetime.datetime.strptime(str(y)+' '+date[1],'%Y %d %b').date().isoformat()]=link[1]
 for race in json.loads(Path(f'public/data/seasons/{y}.json').read_text(encoding='utf8'))['races']:
  if race['date'] in dates:data[race['id']]={'url':'https://www.formula1.com'+dates[race['date']]}
with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(season,range(1950,2027)))
print('official',len(data))
with zipfile.ZipFile(f'research/upstream/f1db-v{version}-csv.zip') as z:
 for r in csv.DictReader(io.TextIOWrapper(z.open('f1db-races-fastest-laps.csv'),encoding='utf8')):
  if r['positionNumber']=='1':
   data.setdefault(int(r['raceId']),{}).setdefault('laps',[]).append({k:r[k] for k in ['driverId','lap','time']})
print('with times',sum(bool(x.get('laps')) for x in data.values()))

# F1 archive lists 21 Oct in the index. Identify this round by venue instead.
data[913]['url']='https://www.formula1.com/en/results/2014/races/913/russia/race-result'
assert len(set(x.get('url') for x in data.values() if x.get('url')))==1172
Path('public/data/race-references.json').write_text(json.dumps(data,sort_keys=True),encoding='utf8')
