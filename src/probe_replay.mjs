// One frozen room, one seat and round. Replay every other seat's exact recorded commands.
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {LayoutSession} from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/layout_session.mjs';
import {ENGINE,moduleAt} from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/paths.mjs';
import {installPegasusGuard} from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/engine_damage_guard.mjs';
import {battleDigest,checkAudit,decision} from './probe_trace.mjs';
import {alternatives,rng,signature} from './probe_candidates.mjs';

export function metrics(b,seat) {
  if(b.round===14) {
    const {bossId,pool,_finalEnding,teamLp}=b.boss.before;
    assert.equal(bossId,'boss_17');
    assert.ok(pool.maxHp>0 && Number.isFinite(pool.hp) && Number.isFinite(teamLp));
    const kill=_finalEnding ? _finalEnding==='cleared' : pool.hp<=0;
    return {kill:Number(kill),remaining:pool.hp,maxHp:pool.maxHp,
      damage:1-pool.hp/pool.maxHp,teamLp};
  }
  const {before,after,unite}=b.settlement;
  const p=before.players.find(p=>p.seat===seat);
  assert.ok(p?.alive);
  const leaks=before.own.find(row=>row.playerId===p.playerId).countedLeaks;
  const own=b.fields.find(f=>f.kind==='normal' && f.result.perPlayer[p.playerId]);
  assert.equal(own.result.perPlayer[p.playerId].countedLeakCount,leaks);
  let teamLoss=0,ownLoss=0;
  for(const prev of before.players.filter(p=>p.alive)) {
    const next=after.find(p=>p.seat===prev.seat);
    const billed=next.billedLpLost-prev.billedLpLost;
    assert.ok(Number.isFinite(billed) && billed>=0);
    const charged=Math.min(prev.lp,billed);
    teamLoss+=charged;
    if(prev.seat===seat)ownLoss=charged;
  }
  return {clean:Number(leaks===0),leaks,ownLoss,teamLoss,unite:Number(!!unite)};
}

function play(trace,target,index,change) {
  const s=new LayoutSession({headless:false});
  try {
    const a=trace.reset, record=trace.battles[target];
    s.reset(a.seed,a.modeId,a.policy_version,a.compact,a.force_band);
    assert.equal(s.match.bossId,trace.boss);
    let candidates, combat;
    for(let i=0;i<record.end;i++) {
      const step=trace.steps[i];
      const q=i===index && change ? change.q : step.q;
      const current=decision(s,q);
      if(step.round!==current.round || step.seat!==current.seat || step.action!==current.action)
        throw Error('Command or state diverged at decision '+i);
      if(i===index && !change)candidates=alternatives(s,q,a.seed^0x625aa3f1);
      const frame=q.op==='step'?s.step(q):s.layout(q);
      if(frame.layout_execution?.status!==step.execution)throw Error('Execution diverged at '+i);
      if(i===index)assert.equal(signature(frame.layout_execution.actual),signature(q));
      for(const b of frame.battleAudit||[]) {
        if(b.round<8)continue;
        const hash=battleDigest(b);
        if(!change || b.round<target)assert.equal(hash,trace.battles[b.round].hash,
          'Audit mismatch at round '+b.round+' for seed '+a.seed);
        if(b.round===target) {
          assert.equal(i+1,record.end);
          combat=b;
        }
      }
    }
    checkAudit(s.audit.summary());
    assert.ok(combat,'Missing target round');
    const seat=trace.steps[index].seat;
    const result=metrics(combat,seat);
    if(target===14 && !change)assert.equal(result.kill,Number(trace.victory));
    return {candidates,result};
  } finally {s.dispose();}
}

export function probe(dir,seed,target,count=8) {
  assert.ok(Number.isInteger(target) && target>=8 && target<=14);
  assert.ok(Number.isInteger(count) && count>=2 && count<=8);
  const t=JSON.parse(gunzipSync(readFileSync(join(dir,seed+'.json.gz'))));
  assert.equal(t.reset.seed,seed);
  assert.equal(t.reset.modeId,'mode_multi_abyss');
  if(target===14)assert.equal(t.boss,'boss_17');
  const info={seed,target,boss:t.boss};
  if(!t.battles[target])return {...info,skip:'not_reached'};
  const eligible=[];
  for(const [i,r] of t.steps.entries()) {
    if(r.round===target && r.execution==='complete' && r.q.op==='layout' && r.q.operators.length)
      eligible.push(i);
  }
  if(!eligible.length)return {...info,skip:'no_deployment'};
  const random=rng(seed^0x992691e3);
  for(let i=0;i<4;i++)random();
  const index=eligible[Math.floor(random()*eligible.length)];
  const ref=t.steps[index];
  const {candidates,result}=play(t,target,index,null);
  const row={...info,seat:ref.seat,index,eligible:eligible.length,
    verified:t.battles[target].hash,baseline:result,variants:[],rejected:[]};
  for(const c of candidates) {
    if(row.variants.length>=count-1)break;
    try {
      const changed=play(t,target,index,c);
      if(target===14)assert.equal(changed.result.maxHp,result.maxHp);
      row.variants.push({kind:c.kind,operators:c.q.operators,result:changed.result});
    } catch(e) {
      row.rejected.push({kind:c.kind,reason:e.message.slice(0,240)});
    }
  }
  if(row.variants.length<count-1)row.skip='insufficient_variants';
  return row;
}

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  process.env.STRONG_TEAM_OBS='1';
  process.env.STRONG_BATTLE_AUDIT='1';
  for(const key of ['ARK_BAN_BANDS','ARK_BAN_BONDS','ARK_ALLOWED_BANDS'])delete process.env[key];
  installPegasusGuard((await moduleAt(ENGINE,'server/sim/Battle.js')).Battle);
  const [dir,seed,target,count]=process.argv.slice(2);
  console.log(JSON.stringify(probe(dir,Number(seed),Number(target),count?Number(count):8)));
}
