"""Record frozen M0 greedy Abyss matches. No optimizer updates or checkpoint writes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from . import ROOT, UPSTREAM
import sys

if not (UPSTREAM / 'layout_rl').is_dir():
    raise SystemExit('Run git submodule update --init --recursive before collecting.')
sys.path.insert(0, str(UPSTREAM))
from layout_rl.runtime import DATA
from layout_rl import pool
from layout_rl.checkpoint import load
from layout_rl.experiment import configure, digest, source_check
from layout_rl.performance import configure_performance
from layout_rl.gpu_pool import AsyncGPUPool
from layout_rl.solo_curriculum import get_catalog


# Spawn imports this module again in each actor. Point its client at our
# recording worker without changing the pinned upstream checkout.
pool.WORKER = ROOT / 'src' / 'worker.mjs'


def main(args):
    out = args.output.resolve()
    traces = out / 'traces'
    traces.mkdir(parents=True, exist_ok=True)
    os.environ['ARK_PROBE_TRACES'] = str(traces)
    os.environ['ARK_ENGINE_PEGASUS_FIX'] = '1'
    for k in ('ARK_BAN_BONDS', 'ARK_BAN_BANDS', 'ARK_ALLOWED_BANDS'):
        os.environ.pop(k, None)
    cfg = json.loads((UPSTREAM/'config/ppo-coop-v4-m0-n25-n30-abyss-gpu1-1600u.json').read_text())
    configure(cfg['seed'])
    cp = args.checkpoint
    if digest(cp) != cfg['reference_sha256']:
        raise ValueError('Expected N25-N30 distilled M0 best')
    manifest = dict(source=source_check(), checkpoint=cfg['reference_sha256'],
                    mode='mode_multi_abyss', temperature=0, variant='team',
                    patch=cfg['engine_patch'], workers=args.workers, bf16=True,
                    normal=args.normal, beast=args.beast, seed=args.seed)
    path = out/'manifest.json'
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise ValueError('Output configuration mismatch')
    path.write_text(json.dumps(manifest, indent=2))
    model, _, _, _ = load(cp, get_catalog(DATA), 'cuda:0', restore_rng=False,
                          load_optimizer=False, optimizer_cfg=cfg, variant='team')
    configure_performance(model, cfg)
    model.eval().requires_grad_(False)
    normal = list(range(args.seed, args.seed+args.normal))
    beast = json.loads(subprocess.check_output(
        ['node', ROOT/'src/probe_seeds.mjs', str(args.seed+args.normal), str(args.beast)]
    )) if args.beast else []
    # Interleave the two strata to get early replay checks for both.
    plan = [dict(seed=s, target=14 if kind else 8+i%6)
            for i in range(max(len(normal), len(beast)))
            for kind, seeds in enumerate((normal, beast)) for s in seeds[i:i+1]]
    plan_path = out/'plan.json'
    if plan_path.exists() and json.loads(plan_path.read_text()) != plan:
        raise ValueError('Seed plan mismatch')
    plan_path.write_text(json.dumps(plan))
    pending = [dict(seed=x['seed'], mode=manifest['mode'], split='validation', update=0)
               for x in plan if not (traces/f"{x['seed']}.json.gz").exists()]
    start = time.monotonic()
    print('planned', len(plan), 'pending', len(pending), flush=True)
    if not pending:
        return
    finished = len(plan)-len(pending)

    def report(result):
        nonlocal finished
        finished += 1
        if finished <= 4 or finished%8 == 0 or finished == len(plan):
            print('rooms', finished, '/', len(plan), 'seconds', round(time.monotonic()-start, 1), flush=True)

    def error(event):
        with (out/'skipped.jsonl').open('a') as f:
            print(json.dumps(event, default=str), file=f)

    with AsyncGPUPool(args.workers, team=True, min_batch=max(1, args.workers*5//8),
                      batch_ms=cfg['batch_ms'], battle_audit=True) as pool:
        for i in range(0, len(pending), 2*args.workers):
            if (out/'stop.request').exists():
                return
            pool.collect(model, pending[i:i+2*args.workers], version=0, temperature=0.,
                         cap=cfg['prep_cap'], bf16=True, device='cuda:0', result_callback=report,
                         skip_failed_rooms=True, error_callback=error)
    print('recording complete', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=40)
    parser.add_argument('--normal', type=int, default=320)
    parser.add_argument('--beast', type=int, default=208, help='naturally drawn beast rooms, including wipes')
    parser.add_argument('--seed', type=int, default=1100000000)
    main(parser.parse_args())
