"""Paired room-level summaries. Oracle columns use the observed outcomes."""
import json
from pathlib import Path
import statistics as st


def best(row):
    base = row['baseline']
    results = [base] + [v['result'] for v in row['variants']]
    if row['target'] == 14:
        return max(results, key=lambda r: (r['kill'], r['damage'], r['teamLp']))
    return min(results, key=lambda r: (r['teamLoss'], -r['clean'], r['leaks'], r['ownLoss']))


def summarize(rows, boss):
    keys = ('kill', 'damage') if boss else ('clean', 'teamLoss', 'leaks', 'ownLoss')
    out = {'rooms': len(rows)}
    if not rows:
        return out
    for key in keys:
        base, random, oracle, joint = [], [], [], []
        high = key in ('kill', 'damage', 'clean')
        for x in rows:
            values = [v['result'][key] for v in x['variants']]
            base.append(x['baseline'][key])
            random.append(st.mean(values))
            oracle.append((max if high else min)([base[-1]] + values))
            joint.append(best(x)[key])
        gain = [(o-b) if high else (b-o) for b, o in zip(base, oracle)]
        out[key] = dict(baseline=st.mean(base), uniform_alternative=st.mean(random),
                        oracle=st.mean(oracle), joint_oracle=st.mean(joint),
                        improvement=st.mean(gain), improved_rooms=sum(v>0 for v in gain))
    return out


def report(rows, planned, done=False):
    good = [x for x in rows if not x.get('skip')]
    normal = [x for x in good if x['target'] != 14]
    beast = [x for x in good if x['target'] == 14]
    return dict(status='complete' if done else 'running', planned=planned, reviewed=len(rows),
                verified=sum('verified' in x for x in rows),
                rejected_variants=sum(len(x.get('rejected', [])) for x in rows),
                skipped={reason: sum(x.get('skip') == reason for x in rows)
                         for reason in sorted({x['skip'] for x in rows if x.get('skip')})},
                normal=summarize(normal, False), beast=summarize(beast, True),
                by_round={str(k): summarize([x for x in normal if x['target']==k], False)
                          for k in range(8, 14)},
                beast_by_survivors={str(k): summarize([x for x in beast
                    if x['baseline']['maxHp'] == 1950000*k], True) for k in range(1, 5)})


def write_report(out, summary):
    lines = ['# Abyss 单席站位实验', '',
             f"状态 {summary['status']}，普通战 {summary['normal']['rooms']} 组，矩兽 {summary['beast']['rooms']} 组。",
             '', '| 指标 | M0 | 随机替代 | 单指标事后最优 | 改善空间 | 改善局数 |',
             '|---|---:|---:|---:|---:|---:|']
    for group, key, name in [('normal','clean','联防前个人完美防守率'),('normal','teamLoss','联防后团队扣血'),
                              ('normal','ownLoss','联防后个人扣血'),('beast','kill','矩兽击杀率'),
                              ('beast','damage','矩兽血池削减比例')]:
        if not summary[group]['rooms']:
            continue
        m = summary[group][key]
        rate = key in ('clean','kill','damage')
        cols = [format(m[k], '.2%' if rate else '.3f') for k in
                ('baseline','uniform_alternative','oracle')]
        diff = f"{100*m['improvement']:.2f} 个百分点" if rate else f"{m['improvement']:.3f}"
        lines.append('| '+' | '.join([name]+cols+[diff,str(m['improved_rooms'])])+' |')
    lines += ['', '每个房间只改一席的站位，其他席位复用原动作。随机替代取七个替代方案的等权期望。',
              '每行最优值分别从原方案及七个替代中选取，可能对应不同站位。反映该候选集的事后空间，无法直接当作策略收益。',
              'summary.json 的 joint_oracle 使用同一方案，普通战优先团队扣血，矩兽优先击杀。', '',
              '排除记录 '+json.dumps(summary['skipped'],ensure_ascii=False)]
    for name, content in [('summary.json', json.dumps(summary, indent=2)), ('report.md','\n'.join(lines)+'\n')]:
        file = Path(out)/name
        tmp = file.with_suffix('.tmp')
        tmp.write_text(content, encoding='utf8')
        tmp.replace(file)
