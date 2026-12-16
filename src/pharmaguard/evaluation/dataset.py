"""Synthetic dataset loader — master §13 (data/synthetic).

Documents are FICTIONAL (labeled per master §13). `load_synthetic_dataset()`
returns the dataset root, all document paths, and the investigation scenarios.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

DATA_SYNTHETIC = Path(__file__).resolve().parents[3] / "data" / "synthetic"


def load_synthetic_dataset() -> Dict[str, Any]:
    documents = sorted(
        p for p in (DATA_SYNTHETIC / "documents").rglob("*.pdf") if p.is_file()
    )
    scenarios = []
    for p in sorted((DATA_SYNTHETIC / "ground_truth" / "investigations").glob("*.json")):
        scenarios.append(json.loads(p.read_text(encoding="utf-8")))
    return {"root": DATA_SYNTHETIC, "documents": documents, "scenarios": scenarios}
