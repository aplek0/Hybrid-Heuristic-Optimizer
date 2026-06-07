# Hybrid Heuristic Optimizer Technical Report

## 1. Introduction

The solver targets shipyard block spatial allocation under scheduling constraints. Each block has a rectangular footprint and occupies yard space over a time interval. The goal is to produce high-quality feasible placements within a strict runtime budget.

## 2. Problem Understanding

The problem is modeled as 2D rectangle packing plus interval scheduling. A conflict exists only when two blocks overlap in both space and time. This allows the same physical area to be reused by blocks whose occupation intervals do not overlap.

## 3. Data Structures

`Block` stores size, start/end time, deadline, ready time, rotation permission, and priority weight. `Placement` stores coordinates, oriented size, and time interval. `Solution` stores placements, unplaced block IDs, score, penalty, and feasibility status.

## 4. Initial Construction Method

The initial solution uses priority orderings: largest area first, earliest deadline first, least slack first, difficulty first, and randomized priority. For each ordering, a bottom-left heuristic places each block at the lowest-leftmost feasible coordinate.

## 5. Feasibility Checking

The checker verifies yard boundaries and pairwise spatial-time conflicts. Two blocks conflict if their time intervals overlap and their rectangles overlap.

## 6. Local Search

Local search applies compaction, single-block reinsertion, and rotation moves. Compaction pushes blocks toward the origin, while reinsertion targets blocks contributing to distance and fragmentation penalties.

## 7. Large Neighborhood Search

LNS removes bad blocks, far-away blocks, and a random subset of placed blocks. Removed blocks are reinserted using the bottom-left heuristic with small coordinate jitter, then repaired.

## 8. Simulated Annealing

Simulated annealing mutates the solution through remove-and-reinsert moves. Worse moves may be accepted based on temperature, which helps escape local optima.

## 9. Runtime Management

The top-level solver loops until the time limit. Each attempt constructs, repairs, locally improves, runs LNS, and optionally runs simulated annealing. The best score found is retained.

## 10. Experimental Results

The sample instance is included in `samples/sample_instance.json`. Use:

```bash
python main.py samples/sample_instance.json -o solution.json --format json -t 5 --seed 7
```

## 11. Limitations

The parser is generic because the official input/output schema is not included in this repository. The objective function is also a contest-ready placeholder and should be aligned with the official scoring rules when released.

## 12. Future Improvements

Add official format adapters, active-interval indexing, parallel multi-seed runs, CP-SAT/MILP subproblem repair, and adaptive parameters based on instance density.
