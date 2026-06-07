# Hybrid Heuristic Optimizer

Python solver for shipyard block spatial allocation with scheduling constraints. The model treats each block as a 2D rectangle that occupies yard space during a time interval. Two blocks conflict only when their time windows overlap and their rectangles overlap.

## What It Implements

- Priority preprocessing by area, deadline, slack, duration, and weighted difficulty
- Greedy bottom-left constructive placement
- Spatial-time feasibility checking
- Repair by removing conflicting or invalid blocks and reinserting them
- Local search with compaction, rotation, and remove/reinsert moves
- Simulated annealing
- Large Neighborhood Search
- Multiple randomized attempts under a runtime limit

## Production Run

For normal use, double-click:

```txt
run_gui.bat
```

Or run from PowerShell:

```powershell
python gui.py
```

The app writes logs to `logs/app.log`.

CLI sample run:

```powershell
python main.py samples/sample_instance.json -o experiments/solution.json --format json -t 5 --seed 7 --verbose
```

Production smoke test:

```powershell
python scripts/smoke_test.py
```

Benchmark all included samples:

```powershell
python scripts/benchmark.py -t 1 --seeds 1,2,3
```

Build a Windows desktop executable:

```powershell
scripts\build_windows.bat
```

The executable is created in `dist\GrandShipyardPuzzleOptimizer`.

The GUI is the easiest way to use the solver. It includes:

- Grand Shipyard Puzzle branded header
- Responsive layout with a scrollable control panel
- One-click JSON and text sample loading
- Custom instance builder for typing yard and block data directly
- Input browsing for JSON, CSV, and TXT instances
- Output path and output format selection
- Fast, Balanced, and Competition presets
- Toggles for LNS and simulated annealing
- Run status, progress indicator, and log panel
- Save current solution as JSON or TXT
- Validate input before solving
- Export a Markdown solution report
- Run a benchmark across all included examples
- Open input file, output file, or output folder
- Placement table
- Yard visualization with time slider and playback
- CLI command preview with copy-to-clipboard

For a step-by-step guide, see `docs/USER_GUIDE.md`.

## Included Examples

All examples are in `samples/` and can be loaded from the GUI dropdown.

- `sample_instance.json`: balanced baseline with 10 blocks
- `sample_instance.txt`: same style using the whitespace text format
- `easy_time_reuse.json`: demonstrates reusing the same yard area at different times
- `dense_yard.json`: tighter packing case for LNS and simulated annealing
- `rotation_test.json`: shows why rotating blocks matters
- `csv_example.csv`: CSV input format example

## Creating Your Own Input In The GUI

Click `Create Custom Instance`, then enter:

- Yard name, width, and height
- One row per block: ID, width, height, start, end, deadline, ready time, rotation option, and priority

Click `Add / Update` for each block, then `Save and Load`. The GUI saves the instance as JSON, loads it, and you can run the solver immediately.

Text output:

```bash
python main.py samples/sample_instance.txt -o solution.txt -t 3
```

The process exits with code `0` when all blocks are placed feasibly and `2` when the best found solution still has missing or invalid blocks.

## Input Formats

JSON:

```json
{
  "yard": { "width": 20, "height": 12 },
  "blocks": [
    { "id": "B01", "width": 8, "height": 4, "start": 0, "end": 4, "deadline": 4, "ready": 0, "rotatable": true, "priority": 1.2 }
  ]
}
```

Whitespace text:

```txt
yard_width yard_height block_count
id width height start end deadline ready rotatable priority
```

CSV requires `yard_width`, `yard_height`, `id`, `width`, `height`, `start`, and `end` columns. Optional columns: `deadline`, `ready`, `rotatable`, `priority`.

When the official OGC format is available, adapt `parser.py` while keeping the solver modules unchanged.

## Output

Text format:

```txt
count
block_id x y rotated start end
```

JSON output includes score, feasibility, utilization, placements, unplaced blocks, and conflicts.

## Architecture

```txt
Input instance
  -> parser.py
  -> construction.py bottom-left initial solution
  -> repair.py feasibility repair
  -> local_search.py compaction and reinsert improvements
  -> lns.py destroy and repair
  -> simulated_annealing.py escape local optima
  -> scoring.py evaluation
  -> output.py solution writer
```

## Next Competitive Upgrades

- Add official scorer once released
- Add instance-type detection for dense vs sparse yards
- Cache active time-window conflicts for faster placement checks
- Add CP-SAT or MILP repair for selected congested subproblems
- Run parallel seeds and keep the best output
