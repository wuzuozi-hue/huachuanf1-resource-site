import {readFileSync,writeFileSync,mkdirSync,copyFileSync,constants,existsSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
const release=JSON.parse(readFileSync('research/data-release.json','utf8'));
const pack='f1db-v'+release.version+'-csv.zip';
const source='public/downloads/'+pack;
if(createHash('sha256').update(readFileSync(source)).digest('hex')!==release.sha256)throw Error('F1DB checksum mismatch');
mkdirSync('research/upstream',{recursive:true});
if(!existsSync('research/upstream/'+pack))copyFileSync(source,'research/upstream/'+pack,constants.COPYFILE_EXCL);
if(!existsSync('research/archive.sqlite'))writeFileSync('research/archive.sqlite',gunzipSync(readFileSync('public/downloads/archive.sqlite.gz')),{flag:'wx'});
const folder='research/usgp-2026/';
for(const item of JSON.parse(readFileSync(folder+'official-review.json','utf8')).sources){
 if(!item.cachedFile)continue;
 if(!/^\w+\.pdf$/.test(item.cachedFile)||new URL(item.url).origin!=='https://www.fia.com')throw Error('Unexpected document');
 const path=folder+item.cachedFile;
 const bytes=existsSync(path)?readFileSync(path):Buffer.from(await (await fetch(item.url,{signal:AbortSignal.timeout(60000)})).arrayBuffer());
 if(createHash('sha256').update(bytes).digest('hex')!==item.sha256)throw Error('Check official PDF: '+item.url);
 if(!existsSync(path))writeFileSync(path,bytes,{flag:'wx'});
}
