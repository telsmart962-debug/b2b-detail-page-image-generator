#!/usr/bin/env python3
"""Build a six-up contact sheet and a 390px-wide mobile strip for QA."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:
    raise SystemExit("Pillow is required. Install it in the active Python environment.") from exc

FINAL_PATTERN = re.compile(r"^(\d{2})_.+\.png$", re.IGNORECASE)
COLUMNS = 3
GAP = 12
LABEL_H = 28
OVERVIEW_WIDTH = 512
MOBILE_WIDTH = 390


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out-dir", type=Path, default=None)
    return parser.parse_args()


def load_label_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def list_finals(folder: Path) -> list[Path]:
    images = sorted(path for path in folder.iterdir() if path.is_file() and FINAL_PATTERN.match(path.name))
    if not 5 <= len(images) <= 6:
        raise SystemExit(f"Expected 5 or 6 numbered PNG finals (NN_name.png); found {len(images)}")
    return images


def labeled_thumb(image: Image.Image, label: str, thumb_w: int, font: ImageFont.ImageFont) -> Image.Image:
    thumb_h = int(image.height * (thumb_w / image.width))
    thumb = image.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (thumb_w, thumb_h + LABEL_H), (20, 45, 52))
    canvas.paste(thumb, (0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((8, thumb_h + 6), label, font=font, fill=(184, 208, 64))
    return canvas


def compose_grid(cells: list[Image.Image]) -> Image.Image:
    cell_w, cell_h = cells[0].size
    rows = (len(cells) + COLUMNS - 1) // COLUMNS
    width = COLUMNS * cell_w + (COLUMNS + 1) * GAP
    height = rows * cell_h + (rows + 1) * GAP
    sheet = Image.new("RGB", (width, height), (10, 22, 26))
    for index, item in enumerate(cells):
        row, col = divmod(index, COLUMNS)
        x = GAP + col * (cell_w + GAP)
        y = GAP + row * (cell_h + GAP)
        sheet.paste(item, (x, y))
    return sheet


def main() -> int:
    args = parse_args()
    folder = args.folder.resolve()
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")
    out_dir = (args.out_dir or folder).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = list_finals(folder)
    font = load_label_font(16)
    overview_cells: list[Image.Image] = []
    mobile_cells: list[Image.Image] = []
    for path in paths:
        with Image.open(path) as image:
            rgb = image.convert("RGB")
            overview_cells.append(labeled_thumb(rgb, path.name, OVERVIEW_WIDTH, font))
            mobile_cells.append(labeled_thumb(rgb, path.name, MOBILE_WIDTH, font))

    overview = out_dir / "contact-sheet.png"
    mobile = out_dir / "contact-sheet-390.png"
    compose_grid(overview_cells).save(overview, format="PNG", optimize=True)
    compose_grid(mobile_cells).save(mobile, format="PNG", optimize=True)
    print(f"Wrote {overview}")
    print(f"Wrote {mobile}")
    print("QA: inspect only these two sheets; regenerate the named cell if it fails.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
