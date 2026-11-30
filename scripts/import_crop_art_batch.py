#!/usr/bin/env python3
"""Import one GPT crop-art batch zip into the long-term art registry.

Usage:
    python scripts/import_crop_art_batch.py ~/Downloads/crop-art-batch-02.zip
    python scripts/import_crop_art_batch.py <batch.zip> --replace-existing

Safety rules:
- unknown keys are reported, never added;
- already illustrated keys are kept unless --replace-existing;
- missing/review items are recorded but never given a fake image;
- manifest is updated only after the local image decodes;
- CSS is rebuilt at the end.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART_DIR = ROOT / "opengrow/static/field-atlas/watercolor"
MAIN_MANIFEST = ROOT / "data/crop-art-manifest.json"
ATLAS_MANIFEST = ROOT / "data/crop-atlas/crop-art-manifest.json"


def load_manifest():
    return json.loads(ATLAS_MANIFEST.read_text(encoding="utf-8"))


def save_manifest(manifest):
    text = json.dumps(manifest, ensure_ascii=False, indent=1)
    ATLAS_MANIFEST.write_text(text, encoding="utf-8")
    MAIN_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_path")
    parser.add_argument("--replace-existing", action="store_true")
    args = parser.parse_args()
    zip_path = Path(args.zip_path).expanduser()
    if not zip_path.is_file():
        sys.exit(f"not found: {zip_path}")

    manifest = load_manifest()
    rows = {row["key"]: row for row in manifest["crops"]}
    copied, skipped, held, unknown = [], [], [], []

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp)
        tmp = Path(tmp)
        batch_manifest = next(tmp.rglob("batch-manifest.json"), None)
        if not batch_manifest:
            sys.exit("batch-manifest.json not found in zip")
        batch = json.loads(batch_manifest.read_text(encoding="utf-8"))
        for item in batch.get("items", []):
            key = item.get("key", "")
            if key not in rows:
                unknown.append(key)
                continue
            src = tmp / (item.get("path") or item.get("file") or "")
            # Newer GPT batches omit the `delivered` boolean. A real, existing
            # image with status illustrated_draft is delivered; explicit false
            # or review_required stays held.
            delivered = (
                item.get("delivered", True) is not False
                and item.get("status") != "review_required"
                and src.is_file()
            )
            if not delivered:
                held.append((key, item.get("review_note") or item.get("status") or "not delivered"))
                if item.get("status") == "review_required":
                    rows[key]["status"] = "review_required"
                    rows[key]["review_note"] = item.get("review_note", "")
                continue
            row = rows[key]
            already = row.get("status") == "illustrated_draft" and (ROOT / "opengrow/static" / row.get("asset", "")).is_file()
            if already and not args.replace_existing:
                skipped.append(key)
                continue
            try:
                with Image.open(src) as im:
                    im.verify()
            except Exception as exc:  # noqa: BLE001
                held.append((key, f"image decode failed: {exc}"))
                continue
            dest = ART_DIR / f"{key}.webp"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            row.update({
                "status": "illustrated_draft",
                "asset": f"field-atlas/watercolor/{key}.webp",
                "source_batch": f"batch-{batch.get('batch', '?')}",
                "review_note": item.get("review_note", "AI watercolour draft; visual screen only, not botanical review."),
                "width": item.get("width"),
                "height": item.get("height"),
            })
            copied.append(key)

    save_manifest(manifest)
    subprocess.run([sys.executable, str(ROOT / "scripts/rebuild_crop_atlas_css.py")], check=True)
    # Bump the stylesheet query so a hard refresh is not required after a batch.
    base = ROOT / "opengrow/templates/base.html"
    text = base.read_text(encoding="utf-8")
    import re
    stamp = str(int(time.time()))
    text = re.sub(r"(crop-atlas-v4\.css' %\}\?v=)[^\"<]+", r"\g<1>" + stamp, text)
    base.write_text(text, encoding="utf-8")
    print(json.dumps({
        "batch": zip_path.name,
        "copied": copied,
        "skipped_existing": skipped,
        "held": held,
        "unknown_keys": unknown,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
