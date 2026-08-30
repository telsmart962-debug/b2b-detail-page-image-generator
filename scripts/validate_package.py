#!/usr/bin/env python3
"""Validate a final six-image Rally Riders B2B delivery folder."""

from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

from workflow_clock import require_time_remaining

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow is required. Install it in the active Python environment.") from exc


EXPECTED_COUNT = 6
EXPECTED_SIZE = (1536, 1024)
MAX_FILE_BYTES = 5_000_000
FINAL_PATTERN = re.compile(r"^(0[1-6])_.+\.png$", re.IGNORECASE)
SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_-]{20,}")
TEXT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".ps1", ".py"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workflow-clock", required=True, type=Path)
    parser.add_argument(
        "--secret-scan-root",
        type=Path,
        help="Optional work root whose text artifacts should be scanned for API keys.",
    )
    return parser.parse_args()


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def validate_delivery(folder: Path) -> list[str]:
    errors: list[str] = []
    entries = sorted(folder.iterdir(), key=lambda path: path.name.casefold())
    directories = [entry.name for entry in entries if entry.is_dir()]
    if directories:
        errors.append(f"Delivery folder must not contain subdirectories: {directories}")

    files = [entry for entry in entries if entry.is_file()]
    invalid_names = [entry.name for entry in files if not FINAL_PATTERN.fullmatch(entry.name)]
    if invalid_names:
        errors.append(f"Delivery folder contains non-final files: {invalid_names}")
    images = [entry for entry in files if FINAL_PATTERN.fullmatch(entry.name)]
    if len(images) != EXPECTED_COUNT:
        errors.append(f"Expected exactly {EXPECTED_COUNT} numbered PNG files; found {len(images)}")
    page_numbers = [int(FINAL_PATTERN.fullmatch(image.name).group(1)) for image in images]
    if page_numbers != list(range(1, EXPECTED_COUNT + 1)):
        errors.append(f"Final image page numbers must be exactly 01-06; found {page_numbers}")

    seen_hashes: dict[str, str] = {}
    for image_path in images:
        file_bytes = image_path.stat().st_size
        if file_bytes > MAX_FILE_BYTES:
            errors.append(
                f"{image_path.name}: {file_bytes:,} bytes exceeds the {MAX_FILE_BYTES:,}-byte limit"
            )
        try:
            with Image.open(image_path) as image:
                image_format = image.format
                width, height = image.size
                image.verify()
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Unreadable image {image_path.name}: {exc}")
            continue
        if image_format != "PNG":
            errors.append(f"{image_path.name}: expected real PNG content, got {image_format}")
        if (width, height) != EXPECTED_SIZE:
            errors.append(
                f"{image_path.name}: expected {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]}, got {width}x{height}"
            )
        file_hash = digest(image_path)
        if file_hash in seen_hashes:
            errors.append(f"Duplicate image content: {seen_hashes[file_hash]} and {image_path.name}")
        else:
            seen_hashes[file_hash] = image_path.name
    return errors


def scan_secrets(scan_root: Path) -> list[str]:
    errors: list[str] = []
    if not scan_root.is_dir():
        return [f"Secret scan root not found: {scan_root}"]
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
    return errors


def main() -> int:
    args = parse_args()
    folder = args.folder.resolve()
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")
    errors = validate_delivery(folder)
    try:
        require_time_remaining(args.workflow_clock.resolve(), "total")
    except (ValueError, RuntimeError) as exc:
        errors.append(str(exc))
    if args.secret_scan_root:
        errors.extend(scan_secrets(args.secret_scan_root.resolve()))
    if errors:
        print("Package validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(
        "Package validation passed: exactly 6 unique 1536x1024 PNG files, "
        "each at or below 5,000,000 bytes, with no extra delivery artifacts"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
