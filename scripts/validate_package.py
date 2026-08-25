#!/usr/bin/env python3
"""Validate a final Rally Riders B2B detail-page image package."""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow is required. Install it in the active Python environment.") from exc


FINAL_PATTERN = re.compile(r"^(\d{2})_.+\.png$", re.IGNORECASE)
REJECTED_PATTERN = re.compile(r"^\d{2}_.+\.(jpe?g|webp)$", re.IGNORECASE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--no-require-sources", action="store_true")
    return parser.parse_args()


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def main() -> int:
    args = parse_args()
    folder = args.folder.resolve()
    errors: list[str] = []
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")

    images = sorted(path for path in folder.iterdir() if path.is_file() and FINAL_PATTERN.match(path.name))
    for path in folder.iterdir():
        if path.is_file() and REJECTED_PATTERN.match(path.name):
            errors.append(f"{path.name}: finals must be PNG")
    if not 5 <= len(images) <= 6:
        errors.append(f"Expected 5 or 6 numbered final PNGs named NN_*.png; found {len(images)}")
    else:
        numbers = [int(FINAL_PATTERN.match(path.name).group(1)) for path in images]  # type: ignore[union-attr]
        expected = list(range(1, len(images) + 1))
        if numbers != expected:
            names = ", ".join(path.name for path in images)
            errors.append(f"Expected consecutive 01_ through {len(images):02d}_ filenames; got {names}")
    if not args.no_require_sources and not (folder / "sources.md").is_file():
        errors.append("Missing sources.md")

    seen_hashes: dict[str, str] = {}
    for image_path in images:
        try:
            with Image.open(image_path) as image:
                width, height = image.size
                image.verify()
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Unreadable image {image_path.name}: {exc}")
            continue
        if (width, height) != (1536, 1024):
            errors.append(f"{image_path.name}: expected 1536x1024, got {width}x{height}")
        file_hash = digest(image_path)
        if file_hash in seen_hashes:
            errors.append(f"Duplicate image content: {seen_hashes[file_hash]} and {image_path.name}")
        else:
            seen_hashes[file_hash] = image_path.name

    if errors:
        print("Package validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    sources_note = "plus sources.md" if (folder / "sources.md").is_file() else "without sources.md"
    print(f"Package validation passed: {len(images)} unique 1536x1024 PNGs {sources_note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
