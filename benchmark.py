from __future__ import annotations

import csv
import time
from dataclasses import dataclass
from pathlib import Path

from parser import parse_instance
from scoring import evaluate
from solver import SolverConfig, solve
from validation import validate_or_raise


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    instance: str
    seed: int
    time_limit: float
    placed: int
    blocks: int
    feasible: bool
    score: float
    penalty: float
    utilization: float
    elapsed: float


def run_benchmark(paths: list[Path], seeds: list[int], time_limit: float) -> list[BenchmarkResult]:
    results: list[BenchmarkResult] = []

    for path in paths:
        instance = parse_instance(path)
        validate_or_raise(instance)
        for seed in seeds:
            start = time.monotonic()
            solution = solve(instance, SolverConfig(time_limit=time_limit, seed=seed, use_sa=True, use_lns=True))
            elapsed = time.monotonic() - start
            evaluation = evaluate(solution)
            results.append(
                BenchmarkResult(
                    instance=path.name,
                    seed=seed,
                    time_limit=time_limit,
                    placed=len(solution.placements),
                    blocks=len(instance.blocks),
                    feasible=evaluation.feasible,
                    score=evaluation.score,
                    penalty=evaluation.penalty,
                    utilization=evaluation.utilization,
                    elapsed=elapsed,
                )
            )

    return results


def write_benchmark_csv(results: list[BenchmarkResult], path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "instance",
                "seed",
                "time_limit",
                "placed",
                "blocks",
                "feasible",
                "score",
                "penalty",
                "utilization",
                "elapsed",
            ],
        )
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    "instance": result.instance,
                    "seed": result.seed,
                    "time_limit": result.time_limit,
                    "placed": result.placed,
                    "blocks": result.blocks,
                    "feasible": result.feasible,
                    "score": f"{result.score:.4f}",
                    "penalty": f"{result.penalty:.4f}",
                    "utilization": f"{result.utilization:.6f}",
                    "elapsed": f"{result.elapsed:.4f}",
                }
            )
    return output_path
