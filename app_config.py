from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "Grand Shipyard Puzzle Optimizer"
APP_VERSION = "1.0.0"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


APP_ROOT = Path(sys.executable).resolve().parent if is_frozen() else Path(__file__).resolve().parent
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", APP_ROOT))
SAMPLES_DIR = RESOURCE_ROOT / "samples"
DOCS_DIR = RESOURCE_ROOT / "docs"
EXPERIMENTS_DIR = APP_ROOT / "experiments"
CUSTOM_INSTANCES_DIR = APP_ROOT / "custom_instances"
LOG_DIR = APP_ROOT / "logs"
