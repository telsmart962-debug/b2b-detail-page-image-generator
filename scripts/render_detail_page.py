#!/usr/bin/env python3
"""Legacy technical-panel renderer; the default workflow uses the editorial renderer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from final_image import save_final_png
from workflow_clock import require_time_remaining

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError as exc:
    raise SystemExit("Pillow is required. Install it in the active Python environment.") from exc


WIDTH = 1536
HEIGHT = 1024
PANEL_WIDTH = 660
MARGIN = 54
LIME = "#B8D040"
TEAL = "#142D34"
WHITE = "#FFFFFF"
MUTED = "#D7E0DE"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--visual", required=True, type=Path)
    parser.add_argument("--logo", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workflow-clock", required=True, type=Path)
    return parser.parse_args()


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if sys.platform.startswith("win"):
        candidates.extend(
            [
                Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
                Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
            ]
        )
    candidates.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"),
        ]
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    raise SystemExit("No supported Arial, Microsoft YaHei, or DejaVu Sans font was found.")


def tokens_for(text: str) -> list[str]:
    return text.split() if " " in text.strip() else list(text.strip())


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    tokens = tokens_for(text)
    if not tokens:
        return []
    separator = " " if " " in text.strip() else ""
    lines: list[str] = []
    current = tokens[0]
    for token in tokens[1:]:
        candidate = current + separator + token
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = token
    lines.append(current)
    return lines


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: str,
    max_width: int,
    line_gap: int,
    max_lines: int,
) -> int:
    lines = wrap_lines(draw, text, font, max_width)
    if len(lines) > max_lines:
        raise ValueError(f"Text exceeds {max_lines} lines: {text}")
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        box = draw.textbbox((x, y), line, font=font)
        y += box[3] - box[1] + line_gap
    return y


def validate_spec(spec: dict) -> None:
    required = ["page_number", "eyebrow", "title", "subtitle", "layout", "metrics", "bullets", "source"]
    missing = [key for key in required if key not in spec]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")
    if spec["layout"] not in {"left", "right"}:
        raise ValueError("layout must be 'left' or 'right'")
    if len(spec["metrics"]) > 4:
        raise ValueError("Use no more than four metrics")
    if len(spec["bullets"]) > 3:
        raise ValueError("Use no more than three bullets")


def render(spec: dict, visual_path: Path, logo_path: Path) -> Image.Image:
    validate_spec(spec)
    visual = Image.open(visual_path).convert("RGB")
    base = ImageOps.fit(visual, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS).convert("RGBA")
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    left = spec["layout"] == "left"
    panel_x = 0 if left else WIDTH - PANEL_WIDTH
    odraw.rectangle((panel_x, 0, panel_x + PANEL_WIDTH, HEIGHT), fill=(20, 45, 52, 242))
    accent_x = panel_x + PANEL_WIDTH - 10 if left else panel_x
    odraw.rectangle((accent_x, 0, accent_x + 10, HEIGHT), fill=(184, 208, 64, 255))
    base = Image.alpha_composite(base, overlay)
    draw = ImageDraw.Draw(base)
    content_x = panel_x + MARGIN
    content_width = PANEL_WIDTH - (MARGIN * 2)

    logo = Image.open(logo_path).convert("RGB")
    logo.thumbnail((235, 94), Image.Resampling.LANCZOS)
    logo_x = content_x
    logo_y = 42
    draw.rounded_rectangle((logo_x - 10, logo_y - 8, logo_x + logo.width + 10, logo_y + logo.height + 8), radius=8, fill=LIME)
    base.paste(logo, (logo_x, logo_y))

    page_font = load_font(22, bold=True)
    eyebrow_font = load_font(20, bold=True)
    title_font = load_font(48, bold=True)
    subtitle_font = load_font(23)
    metric_value_font = load_font(31, bold=True)
    metric_label_font = load_font(17)
    bullet_heading_font = load_font(18, bold=True)
    bullet_body_font = load_font(18)
    source_font = load_font(14)

    page_label = str(spec["page_number"]).zfill(2)
    page_box = draw.textbbox((0, 0), page_label, font=page_font)
    draw.text((panel_x + PANEL_WIDTH - MARGIN - (page_box[2] - page_box[0]), 55), page_label, font=page_font, fill=LIME)

    y = 165
    draw.text((content_x, y), spec["eyebrow"].upper(), font=eyebrow_font, fill=LIME)
    y += 40
    y = draw_wrapped(draw, (content_x, y), spec["title"], title_font, WHITE, content_width, 7, 3)
    y += 8
    y = draw_wrapped(draw, (content_x, y), spec["subtitle"], subtitle_font, MUTED, content_width, 5, 3)
    y += 22

    metrics = spec["metrics"]
    card_gap = 14
    card_width = (content_width - card_gap) // 2
    card_height = 91
    for index, metric in enumerate(metrics):
        row, col = divmod(index, 2)
        x = content_x + col * (card_width + card_gap)
        card_y = y + row * (card_height + card_gap)
        draw.rounded_rectangle((x, card_y, x + card_width, card_y + card_height), radius=8, fill=(31, 61, 67, 255), outline=(184, 208, 64, 255), width=2)
        draw.text((x + 16, card_y + 10), str(metric["value"]), font=metric_value_font, fill=WHITE)
        draw_wrapped(draw, (x + 16, card_y + 53), str(metric["label"]), metric_label_font, MUTED, card_width - 32, 2, 2)
    if metrics:
        y += ((len(metrics) + 1) // 2) * (card_height + card_gap) + 10

    for bullet in spec["bullets"]:
        draw.ellipse((content_x, y + 5, content_x + 10, y + 15), fill=LIME)
        draw.text((content_x + 24, y), str(bullet["heading"]).upper(), font=bullet_heading_font, fill=LIME)
        y += 25
        y = draw_wrapped(draw, (content_x + 24, y), str(bullet["body"]), bullet_body_font, WHITE, content_width - 24, 4, 3)
        y += 12

    source_y = HEIGHT - 62
    if y > source_y - 12:
        raise ValueError("Page content overlaps the source note; shorten copy or remove a block")
    draw.line((content_x, source_y - 13, content_x + content_width, source_y - 13), fill=(215, 224, 222, 90), width=1)
    draw_wrapped(draw, (content_x, source_y), spec["source"], source_font, MUTED, content_width, 2, 2)
    return base.convert("RGB")


def main() -> int:
    args = parse_args()
    try:
        require_time_remaining(args.workflow_clock.resolve(), "total")
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    for path in (args.spec, args.visual, args.logo):
        if not path.is_file():
            raise SystemExit(f"Input file not found: {path}")
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    output = render(spec, args.visual, args.logo)
    try:
        file_bytes = save_final_png(output, args.out)
    except (FileExistsError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    try:
        require_time_remaining(args.workflow_clock.resolve(), "total")
    except (ValueError, RuntimeError) as exc:
        args.out.unlink(missing_ok=True)
        raise SystemExit(str(exc)) from exc
    print(f"Rendered {args.out} ({WIDTH}x{HEIGHT}, {file_bytes:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
