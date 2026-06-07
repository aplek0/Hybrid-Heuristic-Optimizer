from __future__ import annotations

import random
import time
from dataclasses import replace

from construction import find_bottom_left_placement, is_valid_placement
from model import Placement, Solution, block_by_id
from repair import reinsert_blocks
from scoring import evaluate_in_place


def local_search(solution: Solution, rng: random.Random, deadline: float, max_rounds: int = 250) -> Solution:
    best = evaluate_in_place(solution.copy())
    rounds = 0

    while time.monotonic() < deadline and rounds < max_rounds:
        rounds += 1
        improved = False

        for move in (_compact_move, _single_reinsert_move, _rotate_move):
            if time.monotonic() >= deadline:
                break
            candidate = move(best, rng)
            candidate = evaluate_in_place(candidate)
            if candidate.score > best.score:
                best = candidate
                improved = True
                break

        if not improved:
            break

    return best


def _compact_move(solution: Solution, rng: random.Random) -> Solution:
    candidate = solution.copy()
    placements = sorted(candidate.placements.values(), key=lambda item: (item.x + item.y, item.block_id))
    changed = False

    for placement in placements:
        others = [item for item in candidate.placements.values() if item.block_id != placement.block_id]
        best_placement = placement

        while best_placement.x > 0:
            shifted = replace(best_placement, x=best_placement.x - 1)
            if not is_valid_placement(candidate.instance, shifted, others):
                break
            best_placement = shifted

        while best_placement.y > 0:
            shifted = replace(best_placement, y=best_placement.y - 1)
            if not is_valid_placement(candidate.instance, shifted, others):
                break
            best_placement = shifted

        if best_placement != placement:
            candidate.placements[placement.block_id] = best_placement
            changed = True

    return candidate if changed else solution.copy()


def _single_reinsert_move(solution: Solution, rng: random.Random) -> Solution:
    blocks = block_by_id(solution.instance)
    if not solution.placements:
        return solution.copy()

    weighted = sorted(
        (blocks[block_id] for block_id in solution.placements),
        key=lambda block: (solution.placements[block.block_id].x + solution.placements[block.block_id].y, block.area),
        reverse=True,
    )
    block = rng.choice(weighted[: max(1, min(8, len(weighted)))])
    return reinsert_blocks(solution, [block], rng)


def _rotate_move(solution: Solution, rng: random.Random) -> Solution:
    blocks = block_by_id(solution.instance)
    rotatable = [blocks[block_id] for block_id in solution.placements if blocks[block_id].rotatable]
    if not rotatable:
        return solution.copy()

    block = rng.choice(rotatable)
    current = solution.placements[block.block_id]
    if current.width == current.height:
        return solution.copy()

    candidate = solution.copy()
    candidate.placements.pop(block.block_id, None)
    rotated = Placement(
        block_id=current.block_id,
        x=current.x,
        y=current.y,
        width=current.height,
        height=current.width,
        start=current.start,
        end=current.end,
        rotated=not current.rotated,
    )
    if is_valid_placement(candidate.instance, rotated, list(candidate.placements.values())):
        candidate.placements[block.block_id] = rotated
        return candidate

    placement = find_bottom_left_placement(candidate.instance, block, candidate.placements.values(), rng, jitter=3)
    if placement is not None:
        candidate.placements[block.block_id] = placement
        candidate.unplaced.discard(block.block_id)
    else:
        candidate.placements[block.block_id] = current
    return candidate
