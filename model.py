from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Iterable


@dataclass(frozen=True, slots=True)
class Block:
    """A shipyard block with a 2D footprint and occupation time window."""

    block_id: str
    width: int
    height: int
    start: int
    end: int
    deadline: int | None = None
    ready: int | None = None
    rotatable: bool = True
    priority: float = 1.0

    @property
    def area(self) -> int:
        return self.width * self.height

    @property
    def duration(self) -> int:
        return max(0, self.end - self.start)

    @property
    def slack(self) -> int:
        ready = self.ready if self.ready is not None else self.start
        deadline = self.deadline if self.deadline is not None else self.end
        return deadline - ready

    def oriented_sizes(self) -> list[tuple[int, int, bool]]:
        base = [(self.width, self.height, False)]
        if self.rotatable and self.width != self.height:
            base.append((self.height, self.width, True))
        return base


@dataclass(frozen=True, slots=True)
class Yard:
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class Instance:
    yard: Yard
    blocks: list[Block]
    name: str = "instance"


@dataclass(frozen=True, slots=True)
class Placement:
    block_id: str
    x: int
    y: int
    width: int
    height: int
    start: int
    end: int
    rotated: bool = False

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def top(self) -> int:
        return self.y + self.height


@dataclass(slots=True)
class Solution:
    instance: Instance
    placements: dict[str, Placement] = field(default_factory=dict)
    unplaced: set[str] = field(default_factory=set)
    score: float = float("-inf")
    penalty: float = float("inf")
    feasible: bool = False

    def copy(self) -> Solution:
        return Solution(
            instance=self.instance,
            placements=dict(self.placements),
            unplaced=set(self.unplaced),
            score=self.score,
            penalty=self.penalty,
            feasible=self.feasible,
        )

    def placed_blocks(self) -> Iterable[Block]:
        for block in self.instance.blocks:
            if block.block_id in self.placements:
                yield block

    def with_replaced_placement(self, placement: Placement) -> Solution:
        clone = self.copy()
        clone.placements[placement.block_id] = placement
        clone.unplaced.discard(placement.block_id)
        return clone


def block_by_id(instance: Instance) -> dict[str, Block]:
    return {block.block_id: block for block in instance.blocks}


def rotated_block(block: Block) -> Block:
    return replace(block, width=block.height, height=block.width)
