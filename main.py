from __future__ import annotations

import argparse
from pathlib import Path

from app_config import APP_NAME, APP_VERSION
from logging_setup import configure_logging
from output import write_solution
from parser import parse_instance
from scoring import evaluate
from solver import SolverConfig, solve
from validation import validate_or_raise


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Hybrid heuristic optimizer for spatial-time shipyard block allocation."
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    parser.add_argument("input", help="Input instance path: JSON, CSV, or whitespace text")
    parser.add_argument("-o", "--output", default="solution.txt", help="Output solution path")
    parser.add_argument("-t", "--time-limit", type=float, default=10.0, help="Runtime limit in seconds")
    parser.add_argument("--seed", type=int, default=1, help="Random seed")
    parser.add_argument("--no-sa", action="store_true", help="Disable simulated annealing")
    parser.add_argument("--no-lns", action="store_true", help="Disable large neighborhood search")
    parser.add_argument("--format", choices=["txt", "json"], default=None, help="Output format override")
    parser.add_argument("--verbose", action="store_true", help="Print improving attempts")
    return parser


def main() -> int:
    logger = configure_logging()
    try:
        args = build_arg_parser().parse_args()
        instance = parse_instance(args.input)
        validate_or_raise(instance)
        config = SolverConfig(
            time_limit=args.time_limit,
            seed=args.seed,
            use_sa=not args.no_sa,
            use_lns=not args.no_lns,
            verbose=args.verbose,
        )

        solution = solve(instance, config)
        evaluation = evaluate(solution)
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        write_solution(solution, output_path, fmt=args.format)

        logger.info(
            "CLI run finished instance=%s placed=%s/%s feasible=%s score=%.2f output=%s",
            instance.name,
            len(solution.placements),
            len(instance.blocks),
            evaluation.feasible,
            evaluation.score,
            output_path,
        )

        print(f"instance={instance.name}")
        print(f"blocks={len(instance.blocks)} placed={len(solution.placements)} unplaced={len(evaluation.missing)}")
        print(f"score={evaluation.score:.2f} penalty={evaluation.penalty:.2f} feasible={evaluation.feasible}")
        print(f"utilization={evaluation.utilization:.4f} output={output_path}")
        if evaluation.conflicts:
            print(f"conflicts={len(evaluation.conflicts)}")
        if evaluation.out_of_bounds:
            print(f"out_of_bounds={len(evaluation.out_of_bounds)}")

        return 0 if evaluation.feasible else 2
    except Exception as error:
        logger.exception("CLI run failed")
        print(f"error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
