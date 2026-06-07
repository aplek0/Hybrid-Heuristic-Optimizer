from __future__ import annotations

from dataclasses import dataclass

from model import Block, Instance, Placement, Solution, block_by_id


@dataclass(frozen=True, slots=True)
class Conflict:
    a: str
    b: str


@dataclass(frozen=True, slots=True)
class Evaluation:
    feasible: bool
    score: float
    penalty: float
    conflicts: list[Conflict]
    out_of_bounds: list[str]
    missing: list[str]
    utilization: float
    makespan: int


def time_overlap(a: Placement, b: Placement) -> bool:
    return not (a.end <= b.start or b.end <= a.start)


def rect_overlap(a: Placement, b: Placement) -> bool:
    return not (a.right <= b.x or b.right <= a.x or a.top <= b.y or b.top <= a.y)


def conflict(a: Placement, b: Placement) -> bool:
    return time_overlap(a, b) and rect_overlap(a, b)


def placement_inside_yard(instance: Instance, placement: Placement) -> bool:
    return (
        placement.x >= 0
        and placement.y >= 0
        and placement.right <= instance.yard.width
        and placement.top <= instance.yard.height
    )


def evaluate(solution: Solution) -> Evaluation:
    instance = solution.instance
    blocks = block_by_id(instance)
    placements = list(solution.placements.values())
    conflicts: list[Conflict] = []
    out_of_bounds: list[str] = []

    for placement in placements:
        if not placement_inside_yard(instance, placement):
            out_of_bounds.append(placement.block_id)

    for i, left in enumerate(placements):
        for right in placements[i + 1 :]:
            if conflict(left, right):
                conflicts.append(Conflict(left.block_id, right.block_id))

    missing = [block.block_id for block in instance.blocks if block.block_id not in solution.placements]
    total_area_time = sum(block.area * max(1, block.duration) for block in instance.blocks)
    placed_area_time = sum(
        blocks[placement.block_id].area * max(1, blocks[placement.block_id].duration) for placement in placements
    )
    time_horizon = max((block.end for block in instance.blocks), default=1) - min((block.start for block in instance.blocks), default=0)
    yard_capacity = instance.yard.width * instance.yard.height * max(1, time_horizon)
    utilization = placed_area_time / yard_capacity if yard_capacity > 0 else 0.0
    makespan = max((placement.end for placement in placements), default=0)

    unplaced_penalty = sum(blocks[block_id].area * blocks[block_id].priority * 100.0 for block_id in missing)
    conflict_penalty = sum((blocks[item.a].area + blocks[item.b].area) * 25.0 for item in conflicts)
    bounds_penalty = sum(blocks[block_id].area * 75.0 for block_id in out_of_bounds)
    distance_penalty = sum((placement.x + placement.y) * 0.1 for placement in placements)
    fragmentation_penalty = _fragmentation_penalty(placements)
    penalty = unplaced_penalty + conflict_penalty + bounds_penalty + distance_penalty + fragmentation_penalty
    feasible = not conflicts and not out_of_bounds and not missing

    score = placed_area_time + utilization * 1000.0 - penalty
    return Evaluation(
        feasible=feasible,
        score=score,
        penalty=penalty,
        conflicts=conflicts,
        out_of_bounds=out_of_bounds,
        missing=missing,
        utilization=utilization,
        makespan=makespan,
    )


def evaluate_in_place(solution: Solution) -> Solution:
    evaluation = evaluate(solution)
    solution.score = evaluation.score
    solution.penalty = evaluation.penalty
    solution.feasible = evaluation.feasible
    solution.unplaced = set(evaluation.missing)
    return solution


def block_priority(block: Block, yard_area: int) -> float:
    slack = max(1, block.slack)
    area_pressure = block.area / max(1, yard_area)
    duration_pressure = max(1, block.duration)
    deadline_pressure = 1.0 / slack
    return block.priority * (5.0 * area_pressure + 0.5 * duration_pressure + 20.0 * deadline_pressure)


def _fragmentation_penalty(placements: list[Placement]) -> float:
    if not placements:
        return 0.0
    max_x = max(placement.right for placement in placements)
    max_y = max(placement.top for placement in placements)
    return 0.05 * (max_x * max_y)
