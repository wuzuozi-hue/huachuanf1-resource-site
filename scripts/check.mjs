import {spawnSync} from 'node:child_process';
import {pythonRuntime} from './python-runtime.mjs';
for(const file of ['scripts/test_data.py','scripts/test_research.py','scripts/test_research_updates.py','scripts/test_enrichment.py','scripts/test_presentation_data.py','scripts/test_live_calendar.py','scripts/test_usgp_2026.py','scripts/test_mexico_2026.py','scripts/test_brazil_2026.py']){
 const r=spawnSync(pythonRuntime(),[file],{stdio:'inherit',env:{...process.env,PYTHONUTF8:'1'}});
 if(r.status!==0)process.exit(r.status||1);
}
const live=spawnSync(process.execPath,['scripts/test_live_schedule.mjs'],{stdio:'inherit'});
if(live.status!==0)process.exit(live.status||1);
const programme=spawnSync(process.execPath,['scripts/test_weekend_timetable.mjs'],{stdio:'inherit'});
if(programme.status!==0)process.exit(programme.status||1);
const points=spawnSync(process.execPath,['scripts/test_points_chart.mjs'],{stdio:'inherit'});
if(points.status!==0)process.exit(points.status||1);

await import('./test_finale.mjs');
