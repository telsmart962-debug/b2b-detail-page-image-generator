#!/usr/bin/env python3
"""Render every editorial page spec in a folder over matching visuals."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_editorial_page import HEIGHT, WIDTH, render  # noqa: E402

SPEC_NAME = re.compile(r"^(\d{2})\.json$")
NON_SLUG = re.compile(r"[^a-z0-9]+")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs", required=True, type=Path)
    parser.add_argument("--visuals", required=True, type=Path)
    parser.add_argument("--logo", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    return parser.parse_args()


def output_filename(spec: dict, number: str) -> str:
    if spec.get("filename"):
        name = Path(str(spec["filename"])).name
        if not name.lower().endswith(".png"):
            raise ValueError(f"filename must be a .png: {name}")
        prefix = name[:2]
        if prefix != number:
            raise ValueError(f"filename {name} must start with {number}")
        return name
    title = str(spec.get("copy", {}).get("title") or "page")
    slug = NON_SLUG.sub("_", title.lower()).strip("_")[:40] or "page"
    return f"{number}_{slug}.png"


def find_visual(visuals: Path, number: str) -> Path:
    exact = visuals / f"{number}.png"
    if exact.is_file():
        return exact
    matches = sorted(
        path
        for path in visuals.iterdir()
        if path.is_file()
        and path.suffix.lower() == ".png"
        and (path.stem == number or path.stem.startswith(f"{number}_"))
    )
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise FileNotFoundError(f"No visual for page {number} in {visuals}")
    raise FileNotFoundError(f"Multiple visuals for page {number}: {', '.join(path.name for path in matches)}")


def main() -> int:
    args = parse_args()
    if not args.specs.is_dir():
        raise SystemExit(f"Spec folder not found: {args.specs}")
    if not args.visuals.is_dir():
        raise SystemExit(f"Visual folder not found: {args.visuals}")
    if not args.logo.is_file():
        raise SystemExit(f"Logo not found: {args.logo}")

    spec_paths = sorted(path for path in args.specs.iterdir() if SPEC_NAME.match(path.name))
    if not 5 <= len(spec_paths) <= 6:
        raise SystemExit(f"Expected 5 or 6 files named NN.json; found {len(spec_paths)}")

    jobs: list[tuple[dict, Path, Path]] = []
    for spec_path in spec_paths:
        number = SPEC_NAME.match(spec_path.name).group(1)  # type: ignore[union-attr]
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        page_number = str(spec.get("page_number", "")).zfill(2)
        if page_number != number:
            raise SystemExit(f"{spec_path.name}: page_number {spec.get('page_number')!r} does not match filename")
        try:
            visual = find_visual(args.visuals, number)
            output = args.out_dir / output_filename(spec, number)
        except (ValueError, FileNotFoundError) as exc:
            raise SystemExit(f"{spec_path.name}: {exc}") from exc
        jobs.append((spec, visual, output))

    existing = [str(output) for _, _, output in jobs if output.exists()]
    if existing:
        raise SystemExit("Refusing to overwrite existing output:\n" + "\n".join(f"- {path}" for path in existing))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for spec, visual, output in jobs:
        try:
            image = render(spec, visual, args.logo)
        except (ValueError, FileNotFoundError) as exc:
            raise SystemExit(f"{output.name}: {exc}") from exc
        image.save(output, format="PNG", optimize=True)
        print(f"Rendered {output} ({WIDTH}x{HEIGHT})")
    print(f"Batch rendered {len(jobs)} pages into {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
