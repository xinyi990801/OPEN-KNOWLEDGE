#!/usr/bin/env python3
"""Watch ~/Downloads for new GPT crop-art batch zips and import them.

Safe by design: calls scripts/import_crop_art_batch.py, which validates keys,
decodes images, keeps existing art, records held items, and rebuilds CSS.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOWNLOADS = Path.home() / "Downloads"
LOG = Path("/tmp/crop-art-watch.log")
seen: set[str] = set()
# Batch 01 was imported manually before this watcher started.
seen.add("crop-art-batch-01.zip")


def log(message: str):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def stable(path: Path) -> bool:
    try:
        first = path.stat().st_size
        time.sleep(1.0)
        return first == path.stat().st_size and first > 0
    except OSError:
        return False


log("watcher started for ~/Downloads/crop-art-batch-*.zip")
while True:
    for path in sorted(DOWNLOADS.glob("crop-art-batch-*.zip")):
        if path.name in seen or not stable(path):
            continue
        log(f"found {path.name}; importing")
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/import_crop_art_batch.py"), str(path)],
            cwd=ROOT, capture_output=True, text=True,
        )
        log(f"import exit={result.returncode}")
        if result.stdout:
            log(result.stdout[-4000:])
        if result.stderr:
            log("stderr: " + result.stderr[-2000:])
        seen.add(path.name)
    time.sleep(20)
