import readline from 'node:readline';
import { LayoutSession } from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/layout_session.mjs';
import { ENGINE } from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/bindings.mjs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { installPegasusGuard,patchHits,PATCH_ID } from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/engine_damage_guard.mjs';
const patchEnabled=process.env.ARK_ENGINE_PEGASUS_FIX==='1';
if(patchEnabled)installPegasusGuard((await import(pathToFileURL(path.join(ENGINE,'server/sim/Battle.js')).href)).Battle);
let resetHits=patchHits();
const session=new LayoutSession({headless:false});
const recorder=process.env.ARK_PROBE_TRACES
  ? new (await import('./probe_trace.mjs')).ProbeTrace(process.env.ARK_PROBE_TRACES) : null;
try {
  for await(const line of readline.createInterface({input:process.stdin,crlfDelay:Infinity})) {
    if(!line)continue;
    try {
      const q=JSON.parse(line);if(q.op==='close')break;
      recorder?.before(session,q);
      let r;
      if(q.op==='hello')r=session.hello();
      else if(q.op==='reset'){resetHits=patchHits();r=session.reset(q.seed,q.modeId,q.policy_version,!!q.compact,q.force_band||null);}
      else if(q.op==='step')r=session.step(q);
      else if(q.op==='layout')r=session.layout(q);
      else throw Error('Unknown operation');
      recorder?.after(r);
      r.policy_version=session.policyVersion;
      if(patchEnabled){r.engine_patch=PATCH_ID;if(r.terminal)r.engine_patch_hits=patchHits()-resetHits;}
      process.stdout.write(JSON.stringify(r)+'\n');
    }catch(e){process.stdout.write(JSON.stringify({ok:false,error:String(e.stack||e)})+'\n');}
  }
}finally{session.dispose();}
