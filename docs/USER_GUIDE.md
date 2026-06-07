# User Guide

## Start The GUI

Double-click `run_gui.bat`, or run:

```powershell
python gui.py
```

## Basic Workflow

1. Choose an example from the dropdown or click `Create Custom Instance`.
2. Pick a preset:
   - `Fast`: quick demo run.
   - `Balanced`: recommended default.
   - `Competition`: longer run for better search.
3. Click `Run Solver`.
4. Use the time slider or `Play` button to inspect which blocks are active at each time.
5. Save the solution as JSON or TXT.
6. Export a Markdown report when you need a summary for a presentation or submission.

## Custom Input

Click `Create Custom Instance`, enter yard dimensions, then add each block:

- `ID`: unique block identifier.
- `Width`, `Height`: rectangle size.
- `Start`, `End`: time interval when the block occupies the yard.
- `Deadline`, `Ready`: optional scheduling metadata used by ordering heuristics.
- `Rotatable`: whether the solver can rotate width/height.
- `Priority`: higher values make a block more important.

Click `Save and Load`, then `Run Solver`.

## Validation

Click `Validate Input` before solving to catch common issues:

- Duplicate block IDs.
- Invalid block width, height, or time windows.
- Blocks that cannot fit inside the yard in any allowed orientation.
- Empty instances.

## Reports

After a run, click `Export Report` to create a Markdown summary with:

- Feasibility status.
- Score, penalty, utilization, and makespan.
- Unplaced blocks, conflicts, and out-of-bounds blocks.
- Full placement table.

## Benchmark

Click `Run Benchmark` in the GUI to run all included sample instances with several seeds. Results are saved to:

```txt
experiments\benchmark.csv
```

From the command line:

```powershell
python scripts\benchmark.py -t 1 --seeds 1,2,3
```

## Build A Windows App

Run:

```powershell
scripts\build_windows.bat
```

The executable is created under `dist\GrandShipyardPuzzleOptimizer`.
