from __future__ import annotations

import math
import random
import time

from local_search import local_search
from model import Solution, block_by_id
from repair import reinsert_blocks
from scoring import evaluate_in_place


def simulated_annealing(
    solution: Solution,
    rng: random.Random,
    deadline: float,
    initial_temperature: float = 1000.0,
    cooling_rate: float = 0.995,
) -> Solution:
    current = evaluate_in_place(solution.copy())
    best = current.copy()
    temperature = initial_temperature

    while time.monotonic() < deadline and temperature > 0.1:
        candidate = mutate(current, rng)
        candidate = evaluate_in_place(candidate)
        delta = candidate.score - current.score

        if delta >= 0 or rng.random() < math.exp(delta / max(temperature, 1e-9)):
            current = candidate
            if current.score > best.score:
                best = current.copy()

        temperature *= cooling_rate

    if time.monotonic() < deadline:
        best = local_search(best, rng, deadline, max_rounds=80)
    return evaluate_in_place(best)


def mutate(solution: Solution, rng: random.Random) -> Solution:
    blocks = block_by_id(solution.instance)
    candidates = [blocks[block_id] for block_id in solution.placements if block_id in blocks]
    candidates.extend(blocks[block_id] for block_id in solution.unplaced if block_id in blocks)

    if not candidates:
        return solution.copy()

    count = 1 if len(candidates) < 8 else rng.randint(1, max(2, min(5, len(candidates) // 4)))
    selected = rng.sample(candidates, k=min(count, len(candidates)))
    return reinsert_blocks(solution, selected, rng)
