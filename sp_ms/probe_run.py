"""Run matched single-seat perturbations in isolated original-engine Node processes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
import time

from .probe_report import report, write_report
from . import ROOT


def run_one(data, out, task, timeout):
    seed, target = task['seed'], task['target']
    file = out/'rooms'/f'{seed}.json'
    if file.is_file():
        row = json.loads(file.read_text())
    else:
        cmd = ['node', ROOT/'src/probe_replay.mjs', data/'traces', str(seed), str(target)]
        try:
            raw = subprocess.run(cmd, capture_output=True, timeout=timeout, text=True)
            if raw.returncode:
                raise RuntimeError(raw.stderr[-2000:] or f'exit {raw.returncode}')
            row = json.loads(raw.stdout)
        except (ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            return dict(task, skip='replay_error', reason=str(exc))
        tmp = file.with_suffix('.tmp')
        tmp.write_text(json.dumps(row))
        tmp.replace(file)
    if row['seed'] != seed or row['target'] != target:
        raise ValueError('Cached replay does not match the seed plan')
    if not row.get('skip') and (len(row['variants']) != 7 or not row.get('verified')):
        raise ValueError('Expected verified baseline plus seven alternatives')
    return row


def alive(pidfile):
    if not pidfile:
        return False
    try:
        os.kill(int(pidfile.read_text().strip()), 0)
        return True
    except ProcessLookupError:
        return False


def run(args):
    out, data = args.output.resolve(), args.data.resolve()
    (out/'rooms').mkdir(exist_ok=True, parents=True)
    plan = json.loads((data/'plan.json').read_text())
    if len({t['seed'] for t in plan}) != len(plan):
        raise ValueError('Overlapping seeds')
    rows, counts = [], Counter()
    quota = {False: args.normal, True: args.beast}
    start = time.monotonic()
    errors = 0
    print('Start', time.ctime(), quota, 'workers', args.workers, flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        while plan and any(counts[k]<quota[k] for k in quota):
            if (out/'stop.request').exists():
                print('Paused', flush=True)
                return
            batch, later = [], []
            # Honor original plan order within each stratum regardless of battle duration.
            pending = Counter()
            blocked = set()
            for task in plan:
                boss = task['target'] == 14
                if counts[boss] >= quota[boss]:
                    continue
                if (len(batch)>=args.workers or boss in blocked or
                        counts[boss]+pending[boss]>=quota[boss]):
                    later.append(task)
                    continue
                if not (data/'traces'/f"{task['seed']}.json.gz").is_file():
                    if alive(args.collector_pid):
                        blocked.add(boss)
                        later.append(task)
                    else:
                        rows.append(dict(task,skip='missing_trace'))
                    continue
                batch.append(task)
                pending[boss] += 1
            plan = later
            if not batch:
                if blocked:
                    time.sleep(5)
                continue
            futures = [pool.submit(run_one,data,out,t,args.timeout) for t in batch]
            for future in as_completed(futures):
                row = future.result()
                rows.append(row)
                if row.get('skip') == 'replay_error':
                    errors += 1
                    with (out/'errors.jsonl').open('a') as f:
                        print(json.dumps(row),file=f)
                    print('ERROR',row['seed'],row['reason'][-500:],flush=True)
                elif not row.get('skip'):
                    counts[row['target']==14] += 1
                if len(rows)<=3 or len(rows)%8==0:
                    write_report(out,report(rows,quota_names(args)))
                    print('normal',counts[False],'beast',counts[True],'checked',len(rows),
                          'elapsed',round(time.monotonic()-start),flush=True)
            write_report(out,report(rows,quota_names(args)))
            if errors>=4 and errors>len(rows)*0.05:
                raise RuntimeError('Excessive replay errors, inspect errors.jsonl')
    complete = all(counts[k]==quota[k] for k in quota)
    summary = report(rows,quota_names(args),complete)
    if not complete:
        summary['status']='insufficient_rooms'
    write_report(out,summary)
    print(summary['status'],dict(counts),time.ctime(),flush=True)
    return 0 if complete else 2


def quota_names(args):
    return dict(normal=args.normal, beast=args.beast)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--workers',type=int,default=24)
    p.add_argument('--collector-pid',type=Path)
    p.add_argument('--normal',type=int,default=256)
    p.add_argument('--beast',type=int,default=128)
    p.add_argument('--timeout',type=int,default=300)
    raise SystemExit(run(p.parse_args()))
