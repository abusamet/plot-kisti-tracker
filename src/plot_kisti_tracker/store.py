# SPDX-License-Identifier: MIT
"""JSON file store with backup and restore.

Author: Abu Samet Ibna Haque
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from .tracker import Tracker, empty_store


def load_store(path: str | Path) -> Tracker:
    """Load a tracker from *path*; a missing file means an empty store."""
    file = Path(path)
    if not file.exists():
        return Tracker()
    data = json.loads(file.read_text(encoding="utf-8"))
    validate(data)
    return Tracker(data)


def validate(data: object) -> None:
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("not a plot-kisti-tracker store (version 1)")
    for key in ("buyers", "payments", "cheques", "audit"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"store field {key!r} must be a list")


def save_store(tracker: Tracker, path: str | Path) -> Path:
    file = Path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(tracker.data, ensure_ascii=False, indent=2)
                    + "\n", encoding="utf-8")
    return file


def backup_store(path: str | Path,
                 backup_dir: str | Path | None = None) -> Path:
    """Copy the store to a timestamped backup file and return its path."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"no store to back up: {source}")
    validate(json.loads(source.read_text(encoding="utf-8")))
    target_dir = Path(backup_dir) if backup_dir else source.parent / "backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = target_dir / f"{source.stem}-{stamp}.json"
    counter = 1
    while target.exists():
        counter += 1
        target = target_dir / f"{source.stem}-{stamp}-{counter}.json"
    shutil.copyfile(source, target)
    return target


def restore_store(backup: str | Path, path: str | Path) -> Tracker:
    """Validate *backup* and replace the store at *path* with it."""
    data = json.loads(Path(backup).read_text(encoding="utf-8"))
    validate(data)
    tracker = Tracker(data)
    tracker._audit("restore", f"restored from {Path(backup).name}")
    save_store(tracker, path)
    return tracker


__all__ = ["load_store", "save_store", "backup_store", "restore_store",
           "validate", "empty_store"]
