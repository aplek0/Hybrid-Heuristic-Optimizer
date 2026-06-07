from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app_config import EXPERIMENTS_DIR, SAMPLES_DIR
from benchmark import run_benchmark, write_benchmark_csv


def main() -> int:
    parser = argparse.ArgumentParser(description="Run benchmark across sample or selected instances.")
    parser.add_argument("inputs", nargs="*", type=Path, help="Optional input files. Defaults to all samples.")
    parser.add_argument("-t", "--time-limit", type=float, default=1.0, help="Time limit per seed per instance.")
    parser.add_argument("--seeds", default="1,2,3", help="Comma-separated seed list.")
    parser.add_argument("-o", "--output", type=Path, default=EXPERIMENTS_DIR / "benchmark.csv")
    args = parser.parse_args()

    paths = args.inputs or sorted(
        path for path in SAMPLES_DIR.glob("*") if path.suffix.lower() in {".json", ".csv", ".txt"}
    )
    seeds = [int(item.strip()) for item in args.seeds.split(",") if item.strip()]
    results = run_benchmark(paths, seeds, args.time_limit)
    output = write_benchmark_csv(results, args.output)

    for result in results:
        print(
            f"{result.instance} seed={result.seed}: placed={result.placed}/{result.blocks} "
            f"feasible={result.feasible} score={result.score:.2f}"
        )
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
