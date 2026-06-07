from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from parser import parse_instance
from scoring import evaluate
from solver import SolverConfig, solve
from validation import validate_or_raise


def main() -> int:
    sample_paths = sorted((ROOT / "samples").glob("*"))
    supported = [path for path in sample_paths if path.suffix.lower() in {".json", ".csv", ".txt"}]
    if not supported:
        print("No sample instances found.")
        return 1

    for path in supported:
        instance = parse_instance(path)
        validate_or_raise(instance)
        solution = solve(instance, SolverConfig(time_limit=0.5, seed=1, use_sa=True, use_lns=True))
        evaluation = evaluate(solution)
        print(
            f"{path.name}: placed={len(solution.placements)}/{len(instance.blocks)} "
            f"feasible={evaluation.feasible} score={evaluation.score:.2f}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
