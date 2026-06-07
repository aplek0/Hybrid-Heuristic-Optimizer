from __future__ import annotations

import json
from pathlib import Path

from model import Placement, Solution
from scoring import evaluate


def write_solution(solution: Solution, path: str | Path, fmt: str | None = None) -> None:
    output_path = Path(path)
    output_format = (fmt or output_path.suffix.lstrip(".") or "txt").lower()

    if output_format == "json":
        write_json(solution, output_path)
    else:
        write_text(solution, output_path)


def write_text(solution: Solution, path: Path) -> None:
    lines = [str(len(solution.placements))]
    for placement in sorted(solution.placements.values(), key=lambda item: item.block_id):
        lines.append(_placement_line(placement))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_json(solution: Solution, path: Path) -> None:
    evaluation = evaluate(solution)
    payload = {
        "instance": solution.instance.name,
        "score": evaluation.score,
        "feasible": evaluation.feasible,
        "utilization": evaluation.utilization,
        "placements": [
            {
                "id": placement.block_id,
                "x": placement.x,
                "y": placement.y,
                "width": placement.width,
                "height": placement.height,
                "start": placement.start,
                "end": placement.end,
                "rotated": placement.rotated,
            }
            for placement in sorted(solution.placements.values(), key=lambda item: item.block_id)
        ],
        "unplaced": sorted(evaluation.missing),
        "conflicts": [{"a": conflict.a, "b": conflict.b} for conflict in evaluation.conflicts],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _placement_line(placement: Placement) -> str:
    rotated = 1 if placement.rotated else 0
    return f"{placement.block_id} {placement.x} {placement.y} {rotated} {placement.start} {placement.end}"
