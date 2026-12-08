"""Project paths. The project root is the directory containing pyproject.toml."""

from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    env = os.environ.get("TRACTWISE_HOME")
    if env:
        return Path(env).resolve()
    here = Path.cwd().resolve()
    for p in [here, *here.parents]:
        if (p / "pyproject.toml").is_file() and (p / "config").is_dir():
            return p
    # Fallback: repository layout relative to this file (src/tractwise/paths.py).
    return Path(__file__).resolve().parents[2]


ROOT = project_root()
CONFIG_DIR = ROOT / "config"
DOCS_DIR = ROOT / "docs"
REPORTS_DIR = ROOT / "reports"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
OUTCOMES_DIR = DATA_DIR / "outcomes"
