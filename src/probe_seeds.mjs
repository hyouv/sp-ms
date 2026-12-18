// Preselect by the boss visible at INFO_CHECK only. Never force or edit a boss.
import {LayoutSession} from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/layout_session.mjs';

const start=Number(process.argv[2]), count=Number(process.argv[3]);
if(!Number.isSafeInteger(start)||!Number.isSafeInteger(count)||count<1)throw Error('start count');
const session=new LayoutSession({headless:false});
const seeds=[];
try {
  for(let seed=start;seeds.length<count;seed++) {
    if(seed>=start+100*count)throw Error('Insufficient natural boss_17 seeds');
    const f=session.reset(seed,'mode_multi_abyss',0,true);
    if(f.pub.bossId==='boss_17')seeds.push(seed);
  }
  console.log(JSON.stringify(seeds));
} finally {session.dispose();}
