import {spawnSync} from 'node:child_process';
import {existsSync,mkdirSync,copyFileSync,readFileSync} from 'node:fs';
import {pythonRuntime} from './python-runtime.mjs';
const {version}=JSON.parse(readFileSync('research/data-release.json','utf8'));
const cached=`research/upstream/f1db-v${version}-csv.zip`,packaged=`public/downloads/f1db-v${version}-csv.zip`;
if(!existsSync(cached)&&existsSync(packaged)){mkdirSync('research/upstream',{recursive:true});copyFileSync(packaged,cached);}
for(const file of ['scripts/build_data.py','scripts/finalize_history.py','scripts/prepare_public.py','scripts/enrich_stats.py','scripts/update_live_calendar.py','scripts/merge_team_marks.py','scripts/finalize_enrichment.py']){
 const r=spawnSync(pythonRuntime(),[file],{stdio:'inherit',env:{...process.env,PYTHONUTF8:'1'}});
 if(r.status!==0)process.exit(r.status||1);
}
