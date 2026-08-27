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


FINAL_PATTERN = re.compile(r"^\d{2}_.+\.(png|jpe?g|webp)$", re.IGNORECASE)
SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{20,}")
TEXT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".ps1", ".py"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--no-require-sources", action="store_true")
    parser.add_argument(
        "--secret-scan-root",
        type=Path,
        help="Optional project root whose text artifacts should be scanned for API keys.",
    )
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
    if not 5 <= len(images) <= 6:
        errors.append(f"Expected 5 or 6 numbered final images; found {len(images)}")
    page_numbers = [int(image.name[:2]) for image in images]
    if page_numbers and page_numbers != list(range(1, len(images) + 1)):
        errors.append(f"Final image page numbers must be consecutive from 01; found {page_numbers}")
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

    scan_root = args.secret_scan_root.resolve() if args.secret_scan_root else folder
    if not scan_root.is_dir():
        errors.append(f"Secret scan root not found: {scan_root}")
    else:
        for text_path in scan_root.rglob("*"):
            if not text_path.is_file() or text_path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            try:
                content = text_path.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:
                errors.append(f"Cannot inspect text artifact {text_path}: {exc}")
                continue
            if SECRET_PATTERN.search(content):
                errors.append(f"Possible API key found in text artifact: {text_path}")

    if errors:
        print("Package validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Package validation passed: {len(images)} unique 1536x1024 images plus sources.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
