from __future__ import annotations

import random
import time
from dataclasses import dataclass

from construction import ORDERINGS, construct_solution
from lns import large_neighborhood_search
from local_search import local_search
from model import Instance, Solution
from repair import repair_solution
from scoring import evaluate_in_place
from simulated_annealing import simulated_annealing


@dataclass(frozen=True, slots=True)
class SolverConfig:
    time_limit: float = 10.0
    seed: int = 1
    use_sa: bool = True
    use_lns: bool = True
    verbose: bool = False


def solve(instance: Instance, config: SolverConfig) -> Solution:
    start = time.monotonic()
    deadline = start + max(0.1, config.time_limit)
    rng = random.Random(config.seed)
    best: Solution | None = None
    attempt = 0

    while time.monotonic() < deadline:
        ordering = ORDERINGS[attempt % len(ORDERINGS)]
        attempt_rng = random.Random(rng.randint(1, 2**31 - 1))
        solution = construct_solution(instance, ordering, attempt_rng)
        solution = repair_solution(solution, attempt_rng)

        local_deadline = min(deadline, time.monotonic() + config.time_limit * 0.15)
        solution = local_search(solution, attempt_rng, local_deadline)

        remaining = deadline - time.monotonic()
        if config.use_lns and remaining > 0.25:
            lns_deadline = min(deadline, time.monotonic() + max(0.1, remaining * 0.45))
            solution = large_neighborhood_search(solution, attempt_rng, lns_deadline)

        remaining = deadline - time.monotonic()
        if config.use_sa and remaining > 0.25:
            sa_deadline = min(deadline, time.monotonic() + max(0.1, remaining * 0.45))
            solution = simulated_annealing(solution, attempt_rng, sa_deadline)

        solution = evaluate_in_place(solution)
        if best is None or solution.score > best.score:
            best = solution.copy()
            if config.verbose:
                status = "feasible" if best.feasible else "incomplete"
                print(f"attempt={attempt} score={best.score:.2f} penalty={best.penalty:.2f} {status}")

        attempt += 1

    if best is None:
        best = repair_solution(construct_solution(instance, ORDERINGS[0], rng), rng)

    return evaluate_in_place(best)
