import {existsSync} from 'node:fs';
import path from 'node:path';
export function pythonRuntime(){
 if(process.env.PYTHON)return process.env.PYTHON;
 const bundled=path.join(process.env.USERPROFILE||'', '.cache','codex-runtimes','codex-primary-runtime','dependencies','python','python.exe');
 return existsSync(bundled)?bundled:process.platform==='win32'?'python':'python3';
}
