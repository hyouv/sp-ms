"""SP-MS research tools. Importing this package never starts a simulation."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'vendor' / 'sp-coop' / 'experiments' / 'coop-target-layout-v062'
