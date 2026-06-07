from __future__ import annotations

import random
import time

from model import Block, Solution, block_by_id
from repair import reinsert_blocks
from scoring import evaluate, evaluate_in_place


def large_neighborhood_search(
    solution: Solution,
    rng: random.Random,
    deadline: float,
    destroy_fraction: float = 0.15,
    max_rounds: int = 200,
) -> Solution:
    best = evaluate_in_place(solution.copy())
    current = best.copy()
    blocks = block_by_id(solution.instance)
    rounds = 0

    while time.monotonic() < deadline and rounds < max_rounds:
        rounds += 1
        destroy = choose_destroy_set(current, blocks, rng, destroy_fraction)
        candidate = reinsert_blocks(current, destroy, rng)
        candidate = evaluate_in_place(candidate)

        if candidate.score > current.score or rng.random() < 0.03:
            current = candidate
        if candidate.score > best.score:
            best = candidate

    return best


def choose_destroy_set(solution: Solution, blocks: dict[str, Block], rng: random.Random, fraction: float) -> list[Block]:
    evaluation = evaluate(solution)
    bad_ids = set(evaluation.missing) | set(evaluation.out_of_bounds)
    for conflict in evaluation.conflicts:
        bad_ids.add(conflict.a)
        bad_ids.add(conflict.b)

    placed = list(solution.placements.values())
    if not placed and bad_ids:
        return [blocks[block_id] for block_id in bad_ids if block_id in blocks]

    count = max(1, int(max(1, len(placed)) * fraction))
    far_blocks = sorted(
        (blocks[placement.block_id] for placement in placed),
        key=lambda block: solution.placements[block.block_id].x + solution.placements[block.block_id].y + block.area * 0.01,
        reverse=True,
    )
    random_blocks = rng.sample(far_blocks, k=min(count, len(far_blocks))) if far_blocks else []
    chosen = {block.block_id: block for block in random_blocks}

    for block_id in bad_ids:
        if block_id in blocks:
            chosen[block_id] = blocks[block_id]

    for block in far_blocks[:count]:
        chosen.setdefault(block.block_id, block)

    return list(chosen.values())
