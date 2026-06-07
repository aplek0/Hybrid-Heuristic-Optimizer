from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from model import Block, Instance, Yard


def parse_instance(path: str | Path) -> Instance:
    input_path = Path(path)
    suffix = input_path.suffix.lower()

    if suffix == ".json":
        return parse_json(input_path)
    if suffix == ".csv":
        return parse_csv(input_path)
    return parse_text(input_path)


def parse_json(path: Path) -> Instance:
    data = json.loads(path.read_text(encoding="utf-8"))
    yard_data = data.get("yard", data)
    yard = Yard(width=int(yard_data["width"]), height=int(yard_data["height"]))
    blocks = [_block_from_mapping(item, index) for index, item in enumerate(data["blocks"], start=1)]
    return Instance(yard=yard, blocks=blocks, name=str(data.get("name", path.stem)))


def parse_csv(path: Path) -> Instance:
    with path.open("r", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        raise ValueError("CSV input has no block rows")

    yard_width = _first_present(rows[0], ["yard_width", "W", "yardW"])
    yard_height = _first_present(rows[0], ["yard_height", "H", "yardH"])
    if yard_width is None or yard_height is None:
        raise ValueError("CSV requires yard_width and yard_height columns on each row")

    yard = Yard(width=int(yard_width), height=int(yard_height))
    blocks = [_block_from_mapping(row, index) for index, row in enumerate(rows, start=1)]
    return Instance(yard=yard, blocks=blocks, name=path.stem)


def parse_text(path: Path) -> Instance:
    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not lines:
        raise ValueError("Text input is empty")

    header = lines[0].split()
    if len(header) < 3:
        raise ValueError("Text header must be: yard_width yard_height block_count")

    yard = Yard(width=int(header[0]), height=int(header[1]))
    expected = int(header[2])
    blocks: list[Block] = []

    for index, line in enumerate(lines[1:], start=1):
        parts = line.split()
        if len(parts) < 5:
            raise ValueError(f"Block line {index} must have at least: id width height start end")

        block_id = parts[0]
        width, height, start, end = map(int, parts[1:5])
        deadline = int(parts[5]) if len(parts) > 5 else end
        ready = int(parts[6]) if len(parts) > 6 else start
        rotatable = _parse_bool(parts[7]) if len(parts) > 7 else True
        priority = float(parts[8]) if len(parts) > 8 else 1.0
        blocks.append(
            Block(
                block_id=block_id,
                width=width,
                height=height,
                start=start,
                end=end,
                deadline=deadline,
                ready=ready,
                rotatable=rotatable,
                priority=priority,
            )
        )

    if len(blocks) != expected:
        raise ValueError(f"Header says {expected} blocks but parsed {len(blocks)}")

    return Instance(yard=yard, blocks=blocks, name=path.stem)


def _block_from_mapping(data: dict[str, Any], index: int) -> Block:
    block_id = str(_first_present(data, ["id", "block_id", "name"]) or f"B{index}")
    start = int(_first_present(data, ["start", "start_time", "available", "ready"]) or 0)
    end = int(_first_present(data, ["end", "end_time", "due", "deadline"]) or start + 1)
    deadline_raw = _first_present(data, ["deadline", "due", "needed_by"])
    ready_raw = _first_present(data, ["ready", "ready_time", "available"])

    return Block(
        block_id=block_id,
        width=int(_first_present(data, ["width", "w"])),
        height=int(_first_present(data, ["height", "h"])),
        start=start,
        end=end,
        deadline=int(deadline_raw) if deadline_raw not in (None, "") else end,
        ready=int(ready_raw) if ready_raw not in (None, "") else start,
        rotatable=_parse_bool(_first_present(data, ["rotatable", "rotate", "can_rotate"], True)),
        priority=float(_first_present(data, ["priority", "weight"], 1.0)),
    )


def _first_present(data: dict[str, Any], keys: list[str], default: Any = None) -> Any:
    for key in keys:
        if key in data and data[key] not in (None, ""):
            return data[key]
    return default


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "n"}
