"""Run the full prototype pipeline and write all outputs.

Usage:
    python scripts/run_pipeline.py                 # defaults: 160 vessels, seed 7
    python scripts/run_pipeline.py --n 300 --seed 21 --out data/output
"""

import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vsa import pipeline, synth  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=160, help="number of synthetic vessel profiles")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--as-of", type=dt.date.fromisoformat, default=synth.AS_OF, help="audit date (YYYY-MM-DD)")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "output")
    a = ap.parse_args()
    res = pipeline.run(n=a.n, seed=a.seed, as_of=a.as_of, out_dir=a.out)
    print(pipeline.summary_markdown(res))
    print(f"Outputs written to {a.out}")


if __name__ == "__main__":
    main()
