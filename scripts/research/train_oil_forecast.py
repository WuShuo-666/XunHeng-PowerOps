"""Run the predeclared validation grid and then a single frozen test evaluation."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from ops.forecasting import train_experiment

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'experiments' / 'oil-v1')
    args = parser.parse_args()
    train_experiment(ROOT / 'research' / 'ett', args.output)
