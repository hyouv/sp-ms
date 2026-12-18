"""Audit field coverage in the pinned source tables without loading a model."""
import hashlib
import json
from pathlib import Path

from . import UPSTREAM

DATA = (UPSTREAM.parents[1] / 'migration-20261203-coop_local-v0.6.1'
        / 'artifacts/packages/stronghold-calibrated-engine-20261126'
        / 'simulator/engine/data/versions/act3autochess-v3_1')
FIELDS = {
    'chess': ('baseId', 'skill', 'talents', 'rangeGrid', 'canHitFly', 'bonds'),
    'tokens': ('owners', 'rangeGrid', 'skill'),
    'items': ('params', 'buffs', 'giveBondId', 'implFormula'),
    'enemies': ('stats', 'abilities', 'skills'),
    'bosses': ('enemyKey', 'bloodByMode', 'abilities'),
    'bands': ('effectId', 'buffs'),
    'bonds': ('thresholds', 'buffs'),
    'effects': ('params', 'buffs'),
    'garrisons': ('eventType', 'effectKey'),
}


def populated(value):
    # False and zero are known properties, unlike a missing skill or empty list.
    return value is not None and value != '' and value != [] and value != {}


def audit(directory: Path = DATA):
    if not directory.is_dir():
        raise FileNotFoundError('Run git submodule update --init --recursive first')
    tables = {}
    for name, fields in FIELDS.items():
        raw = (directory / (name + '.json')).read_bytes()
        entries = json.loads(raw)
        counts = {key: sum(populated(row.get(key)) for row in entries.values())
                  for key in fields}
        tables[name] = dict(records=len(entries), populated=counts,
                            sha256=hashlib.sha256(raw).hexdigest())
        if name == 'chess':
            tables[name]['loadout_slots'] = sum(
                row.get('chessType') == 'DIY' for row in entries.values())
    return dict(version=directory.name, tables=tables)


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
