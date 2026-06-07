from __future__ import annotations

import random
from collections.abc import Callable, Sequence

from model import Block, Instance, Placement, Solution
from scoring import block_priority, conflict, evaluate_in_place, placement_inside_yard

Ordering = Callable[[Instance, random.Random], list[Block]]


def construct_solution(instance: Instance, ordering: Ordering, rng: random.Random) -> Solution:
    solution = Solution(instance=instance)
    for block in ordering(instance, rng):
        placement = find_bottom_left_placement(instance, block, solution.placements.values(), rng)
        if placement is None:
            solution.unplaced.add(block.block_id)
        else:
            solution.placements[block.block_id] = placement
    return evaluate_in_place(solution)


def find_bottom_left_placement(
    instance: Instance,
    block: Block,
    existing: Sequence[Placement] | object,
    rng: random.Random | None = None,
    jitter: int = 0,
) -> Placement | None:
    existing_list = list(existing)  # accepts dict_values without exposing that type everywhere
    candidates = candidate_coordinates(instance, block, existing_list, jitter=jitter)
    if rng is not None and jitter > 0:
        rng.shuffle(candidates)
        candidates.sort(key=lambda item: (item[1], item[0]))

    for x, y in candidates:
        for width, height, rotated in block.oriented_sizes():
            placement = Placement(
                block_id=block.block_id,
                x=x,
                y=y,
                width=width,
                height=height,
                start=block.start,
                end=block.end,
                rotated=rotated,
            )
            if is_valid_placement(instance, placement, existing_list):
                return placement
    return None


def is_valid_placement(instance: Instance, placement: Placement, existing: Sequence[Placement]) -> bool:
    if not placement_inside_yard(instance, placement):
        return False
    return all(not conflict(placement, other) for other in existing if other.block_id != placement.block_id)


def candidate_coordinates(instance: Instance, block: Block, existing: list[Placement], jitter: int = 0) -> list[tuple[int, int]]:
    xs = {0}
    ys = {0}
    for placement in existing:
        xs.add(placement.right)
        xs.add(placement.x)
        ys.add(placement.top)
        ys.add(placement.y)

    if jitter > 0:
        for value in list(xs):
            for delta in range(1, jitter + 1):
                xs.add(max(0, value - delta))
                xs.add(min(instance.yard.width, value + delta))
        for value in list(ys):
            for delta in range(1, jitter + 1):
                ys.add(max(0, value - delta))
                ys.add(min(instance.yard.height, value + delta))

    max_width = max(width for width, _, _ in block.oriented_sizes())
    max_height = max(height for _, height, _ in block.oriented_sizes())
    filtered = [
        (x, y)
        for y in sorted(ys)
        for x in sorted(xs)
        if x + min(block.width, max_width) <= instance.yard.width and y + min(block.height, max_height) <= instance.yard.height
    ]
    return filtered


def ordering_area_deadline(instance: Instance, rng: random.Random) -> list[Block]:
    yard_area = instance.yard.width * instance.yard.height
    return sorted(
        instance.blocks,
        key=lambda block: (-block.area, block.deadline if block.deadline is not None else block.end, block.slack, -block_priority(block, yard_area)),
    )


def ordering_deadline(instance: Instance, rng: random.Random) -> list[Block]:
    return sorted(instance.blocks, key=lambda block: (block.deadline if block.deadline is not None else block.end, -block.area))


def ordering_slack(instance: Instance, rng: random.Random) -> list[Block]:
    return sorted(instance.blocks, key=lambda block: (block.slack, -block.area, -block.duration))


def ordering_difficulty(instance: Instance, rng: random.Random) -> list[Block]:
    yard_area = instance.yard.width * instance.yard.height
    return sorted(instance.blocks, key=lambda block: -block_priority(block, yard_area))


def ordering_random_priority(instance: Instance, rng: random.Random) -> list[Block]:
    yard_area = instance.yard.width * instance.yard.height
    decorated = []
    for block in instance.blocks:
        noise = rng.uniform(0.75, 1.25)
        decorated.append((-block_priority(block, yard_area) * noise, block))
    decorated.sort(key=lambda item: item[0])
    return [block for _, block in decorated]


ORDERINGS: list[Ordering] = [
    ordering_area_deadline,
    ordering_deadline,
    ordering_slack,
    ordering_difficulty,
    ordering_random_priority,
]
