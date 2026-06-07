from __future__ import annotations

from pathlib import Path

from model import Solution
from scoring import Evaluation, evaluate


def build_solution_report(solution: Solution, evaluation: Evaluation | None = None) -> str:
    evaluation = evaluation or evaluate(solution)
    instance = solution.instance

    lines = [
        "# Grand Shipyard Puzzle Solution Report",
        "",
        f"Instance: `{instance.name}`",
        f"Yard: `{instance.yard.width} x {instance.yard.height}`",
        f"Blocks: `{len(instance.blocks)}`",
        f"Placed: `{len(solution.placements)}`",
        f"Unplaced: `{len(evaluation.missing)}`",
        f"Feasible: `{evaluation.feasible}`",
        f"Score: `{evaluation.score:.2f}`",
        f"Penalty: `{evaluation.penalty:.2f}`",
        f"Utilization: `{evaluation.utilization:.4f}`",
        f"Makespan: `{evaluation.makespan}`",
        "",
        "## Status",
        "",
    ]

    if evaluation.feasible:
        lines.append("The solution is feasible: every block is placed inside the yard and no active rectangles overlap in time and space.")
    else:
        lines.append("The solution is not fully feasible. Review the issues below.")

    if evaluation.missing:
        lines.extend(["", "### Unplaced Blocks", ""])
        lines.extend(f"- `{block_id}`" for block_id in evaluation.missing)

    if evaluation.out_of_bounds:
        lines.extend(["", "### Out Of Bounds Blocks", ""])
        lines.extend(f"- `{block_id}`" for block_id in evaluation.out_of_bounds)

    if evaluation.conflicts:
        lines.extend(["", "### Conflicts", ""])
        lines.extend(f"- `{item.a}` conflicts with `{item.b}`" for item in evaluation.conflicts)

    lines.extend(
        [
            "",
            "## Placements",
            "",
            "| Block | X | Y | Width | Height | Start | End | Rotated |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    for placement in sorted(solution.placements.values(), key=lambda item: item.block_id):
        lines.append(
            f"| {placement.block_id} | {placement.x} | {placement.y} | {placement.width} | "
            f"{placement.height} | {placement.start} | {placement.end} | {placement.rotated} |"
        )

    lines.extend(["", "## Notes", ""])
    lines.append("- Score is based on the local placeholder scoring function until the official scorer is integrated.")
    lines.append("- Time-space reuse is allowed when block time intervals do not overlap.")

    return "\n".join(lines) + "\n"


def write_solution_report(solution: Solution, path: str | Path, evaluation: Evaluation | None = None) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_solution_report(solution, evaluation), encoding="utf-8")
    return output_path
