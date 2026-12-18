import test from 'node:test';
import assert from 'node:assert/strict';
import {metrics} from '../src/probe_replay.mjs';
import {signature} from '../src/probe_candidates.mjs';
import {battleDigest,checkAudit,decision} from '../src/probe_trace.mjs';

test('unite changes team charge without changing a clean defense, overkill capped',()=>{
  const before={
    players:[{seat:0,playerId:'a',alive:true,lp:5,billedLpLost:3},
             {seat:1,playerId:'b',alive:true,lp:2,billedLpLost:2}],
    own:[{playerId:'a',countedLeaks:0},{playerId:'b',countedLeaks:4}]
  };
  const b={round:11,fields:[{kind:'normal',result:{perPlayer:{a:{countedLeakCount:0}}}}],
    settlement:{before,unite:{},after:[{seat:0,billedLpLost:3},{seat:1,billedLpLost:12}]}};
  assert.deepEqual(metrics(b,0),{clean:1,leaks:0,teamLoss:2,ownLoss:0,unite:1});
  b.settlement.after[1].billedLpLost=2;
  assert.equal(metrics(b,0).teamLoss,0);
  b.settlement.before.own[0].countedLeaks=2;
  assert.throws(()=>metrics(b,0));
});

test('boss outcome uses one shared R14 pool and respects the first ending',()=>{
  const before={bossId:'boss_17',pool:{maxHp:7800000,hp:3900000},teamLp:1};
  const b={round:14,boss:{before}};
  assert.equal(metrics(b,1).damage,0.5);
  assert.equal(metrics(b,1).kill,0);
  before.pool.hp=0;
  assert.equal(metrics(b,1).kill,1);
  before._finalEnding='forced';
  assert.equal(metrics(b,1).kill,0);
});

test('partial audits, synthetic combats and divergent action keys cannot pass silently',()=>{
  const ok={errors:0,droppedRounds:0,droppedFields:0,pendingRounds:0};
  checkAudit(ok);
  assert.throws(()=>checkAudit({...ok,droppedFields:1}));
  assert.throws(()=>battleDigest({completed:true,fields:[{result:{synthetic:true}}]}));
  const s={frame:{seat:1,actions:[{t:'g.buy',slot:0},{t:'g.buy',slot:1}]},match:{round:8}};
  assert.notEqual(decision(s,{action_key:0}).action,decision(s,{action_key:1}).action);
});

test('placement identity ignores enumeration order but keeps UID and direction',()=>{
  const a={uid:1,row:9,col:2,dir:'LEFT'}, b={uid:2,row:10,col:2,dir:'RIGHT'};
  const key=operators=>signature({operators,summons:[]});
  assert.equal(key([a,b]),key([b,a]));
  assert.notEqual(key([a,b]),key([{...a,dir:'UP'},b]));
  assert.notEqual(key([a,b]),key([{...a,uid:2},{...b,uid:1}]));
});
