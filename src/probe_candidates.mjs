// Offline perturbations of a frozen policy plan. No writes to the live board.
import { validatePlan } from '../vendor/sp-coop/experiments/coop-target-layout-v062/src/executor.mjs';

function permutation(list,random) {
  for(let i=list.length-1;i>0;i--) {
    const j=Math.floor(random()*(i+1));
    [list[i],list[j]]=[list[j],list[i]];
  }
  return list;
}

export function rng(seed) {
  // Separate stream, never consume Match randomness.
  let state=seed>>>0;
  return () => {
    state=(Math.imul(state,1664525)+1013904223)>>>0;
    return state/4294967296;
  };
}

export function signature(plan) {
  return JSON.stringify([
    plan.operators.map(o=>[o.uid,o.row,o.col,o.dir]).sort((a,b)=>a[0]-b[0]),
    plan.summons.map(o=>[o.ownerUid,o.tokenId,o.row,o.col,o.dir]).sort()
  ]);
}

export function alternatives(session,base,seed,limit=14) {
  const random=rng(seed);
  const {pending,match}=session;
  const ps=match.order[session.frame.seat];
  const seen=new Set([signature(base)]), out=[];
  const tiles=new Map(pending.operators.map(u=>[u.uid,u.tiles]));
  const cell=u=>(u.row-9)*9+u.col-2;
  const busy=new Set([...base.operators,...base.summons].map(cell));
  const moves=[], turns=[], swaps=[];
  const dirs=['RIGHT','UP','LEFT','DOWN'];
  for(const [i,u] of base.operators.entries()) {
    for(const dir of dirs)if(dir!==u.dir)turns.push([[i,{dir}]]);
    for(const [j,ok] of tiles.get(u.uid).entries()) {
      if(ok && !busy.has(j))moves.push([[i,{row:9+Math.floor(j/9),col:2+j%9}]]);
    }
    for(let j=0;j<i;j++) {
      const v=base.operators[j];
      if(tiles.get(u.uid)[cell(v)] && tiles.get(v.uid)[cell(u)])
        swaps.push([[i,{row:v.row,col:v.col}],[j,{row:u.row,col:u.col}]]);
    }
  }
  const possible={move:moves,turn:turns,swap:swaps};
  for(const edits of Object.values(possible))permutation(edits,random);
  function add(kind,edits) {
    const q=structuredClone(base);
    for(const [i,changes] of edits)Object.assign(q.operators[i],changes);
    const key=signature(q);
    if(seen.has(key))return false;
    const plan={schema:'target-layout/2',playerId:pending.playerId,
      round:pending.round,basedOn:pending.basedOn,operators:q.operators,summons:q.summons};
    if(validatePlan(match,ps,plan))return false;
    seen.add(key);
    out.push({kind,q});
    return true;
  }
  // Fixed recipe independent of results. Try another legal plan if execution blocks.
  for(let i=0;i<limit*2 && out.length<limit;i++) {
    const kind=['move','turn','swap','move','swap','turn','mixed'][i%7];
    if(kind==='mixed') {
      for(let j=0;j<12 && moves.length && turns.length;j++) {
        const a=moves[Math.floor(random()*moves.length)];
        const b=turns[Math.floor(random()*turns.length)];
        if(add(kind,[...a,...b]))break;
      }
    } else {
      const edits=possible[kind];
      while(edits.length && !add(kind,edits.pop())) { /* keep looking */ }
    }
  }
  return out;
}
