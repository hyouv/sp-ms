// Opt-in recording. Preserve the actual decisions, including other seats and forced actions.
import {writeFileSync,renameSync} from 'node:fs';
import {join} from 'node:path';
import {gzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';

export const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');

export function decision(session,q) {
  const {seat,actions}=session.frame;
  return {seat,round:session.match.round,
    action:q.op==='layout'?session.pending.basedOn:digest(actions[q.action_key])};
}

export function checkAudit(summary) {
  if (!summary || ['errors','droppedRounds','droppedFields','pendingRounds'].some(k=>summary[k]!==0))
    throw Error('Bad battle audit: '+JSON.stringify(summary));
}

// Take the digest at the exact response boundary. No future state in the audit.
export function battleDigest(b) {
  if(!b.completed || !b.fields.length || b.fields.some(f=>f.result.synthetic||f.result.errors))
    throw Error('Incomplete combat '+b.round);
  return digest(b);
}

export class ProbeTrace {
  constructor(dir) { this.dir=dir; }
  before(session,q) {
    if(q.op==='hello')return;
    if(q.op==='reset') {
      this.trace={reset:q,steps:[],battles:{}};
    } else {
      this.trace.steps.push({...decision(session,q),q});
    }
  }
  after(frame) {
    if(!this.trace)return;
    const last=this.trace.steps.at(-1);
    if(frame.layout_execution)last.execution=frame.layout_execution.status;
    for(const b of frame.battleAudit??[]) {
      if (b.round>=8 && b.round<=14)
        this.trace.battles[b.round]={hash:battleDigest(b),end:this.trace.steps.length};
    }
    if(!frame.terminal)return;
    checkAudit(frame.battleAuditSummary);
    const file=join(this.dir,this.trace.reset.seed+'.json.gz');
    this.trace.boss=frame.bossId;
    this.trace.victory=frame.victory;
    writeFileSync(file+'.tmp',gzipSync(JSON.stringify(this.trace),{level:2}));
    renameSync(file+'.tmp',file);
    this.trace=null;
  }
}
