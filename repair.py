from __future__ import annotations

import random

from construction import find_bottom_left_placement
from model import Block, Instance, Solution, block_by_id
from scoring import evaluate, evaluate_in_place


def repair_solution(solution: Solution, rng: random.Random, max_passes: int = 3) -> Solution:
    repaired = solution.copy()
    blocks = block_by_id(repaired.instance)

    for _ in range(max_passes):
        evaluation = evaluate(repaired)
        bad_ids = set(evaluation.out_of_bounds) | set(evaluation.missing)
        for item in evaluation.conflicts:
            bad_ids.add(_worse_conflict_block(blocks[item.a], blocks[item.b]))

        if not bad_ids:
            return evaluate_in_place(repaired)

        for block_id in bad_ids:
            repaired.placements.pop(block_id, None)
            repaired.unplaced.add(block_id)

        reinsert_blocks = sorted(
            (blocks[block_id] for block_id in repaired.unplaced if block_id in blocks),
            key=lambda block: (-block.area * block.priority, block.slack),
        )

        for block in reinsert_blocks:
            placement = find_bottom_left_placement(repaired.instance, block, repaired.placements.values(), rng, jitter=2)
            if placement is not None:
                repaired.placements[block.block_id] = placement
                repaired.unplaced.discard(block.block_id)

    return evaluate_in_place(repaired)


def reinsert_blocks(solution: Solution, blocks_to_reinsert: list[Block], rng: random.Random) -> Solution:
    candidate = solution.copy()
    for block in blocks_to_reinsert:
        candidate.placements.pop(block.block_id, None)
        candidate.unplaced.add(block.block_id)

    for block in sorted(blocks_to_reinsert, key=lambda item: (-item.area * item.priority, item.slack)):
        placement = find_bottom_left_placement(candidate.instance, block, candidate.placements.values(), rng, jitter=3)
        if placement is not None:
            candidate.placements[block.block_id] = placement
            candidate.unplaced.discard(block.block_id)

    return repair_solution(candidate, rng, max_passes=2)


def _worse_conflict_block(a: Block, b: Block) -> str:
    pressure_a = a.area * a.priority / max(1, a.slack)
    pressure_b = b.area * b.priority / max(1, b.slack)
    return b.block_id if pressure_a >= pressure_b else a.block_id
