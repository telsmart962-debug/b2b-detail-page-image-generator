#!/usr/bin/env python3
"""Render restrained editorial copy and Rally Riders branding over an Image-2 visual."""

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
LIME = "#B8D040"
TEAL = "#142D34"
WHITE = "#FFFFFF"
MIN_EYEBROW_SIZE = 26
MIN_TITLE_SIZE = 56
MIN_BODY_SIZE = 36
MIN_VALUE_SIZE = 44
MIN_LABEL_SIZE = 28
MIN_SOURCE_SIZE = 20
MAX_LOGO_WIDTH = 160


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--visual", required=True, type=Path)
    parser.add_argument("--logo", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workflow-clock", required=True, type=Path)
    return parser.parse_args()


def load_font(size: int, bold: bool = False, condensed: bool = False) -> ImageFont.FreeTypeFont:
    candidates: list[Path] = []
    if sys.platform.startswith("win"):
        if bold:
            candidates.append(Path("C:/Windows/Fonts/arialbd.ttf"))
        if condensed:
            candidates.append(Path("C:/Windows/Fonts/bahnschrift.ttf"))
        candidates.extend(
            [
                Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
                Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
            ]
        )
    candidates.extend(
        [
            Path(
                "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
                if condensed
                else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
                if bold
                else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            ),
            Path(
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
                if bold
                else "/System/Library/Fonts/Supplemental/Arial.ttf"
            ),
        ]
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    raise SystemExit("No supported font was found.")


def rgba(value: str | list[int], alpha: int | None = None) -> tuple[int, int, int, int]:
    if isinstance(value, list):
        if len(value) == 4:
            return tuple(value)  # type: ignore[return-value]
        rgb = tuple(value[:3])
    else:
        hex_value = value.lstrip("#")
        if len(hex_value) != 6:
            raise ValueError(f"Expected #RRGGBB color, got {value}")
        rgb = tuple(int(hex_value[index : index + 2], 16) for index in (0, 2, 4))
    return rgb[0], rgb[1], rgb[2], 255 if alpha is None else alpha


def text_tokens(text: str) -> tuple[list[str], str]:
    stripped = text.strip()
    return (stripped.split(), " ") if " " in stripped else (list(stripped), "")


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    tokens, separator = text_tokens(text)
    if not tokens:
        return []
    lines: list[str] = []
    current = tokens[0]
    for token in tokens[1:]:
        candidate = current + separator + token
        if draw.textbbox((0, 0), candidate, font=font)[2] <= width:
            current = candidate
        else:
            lines.append(current)
            current = token
    lines.append(current)
    return lines


def fit_wrapped_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    width: int,
    size: int,
    max_lines: int,
    *,
    bold: bool = False,
    condensed: bool = False,
    min_size: int = 18,
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    for candidate_size in range(size, min_size - 1, -2):
        font = load_font(candidate_size, bold=bold, condensed=condensed)
        lines = wrap_lines(draw, text, font, width)
        if len(lines) <= max_lines:
            return font, lines
    raise ValueError(f"Text does not fit in {max_lines} lines: {text}")


def draw_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    x: int,
    y: int,
    width: int,
    font: ImageFont.FreeTypeFont,
    fill: str | list[int],
    gap: int,
    align: str = "left",
) -> int:
    color = rgba(fill)
    for line in lines:
        box = draw.textbbox((0, 0), line, font=font)
        line_width = box[2] - box[0]
        line_height = box[3] - box[1]
        if align == "right":
            line_x = x + width - line_width
        elif align == "center":
            line_x = x + (width - line_width) // 2
        else:
            line_x = x
        draw.text((line_x, y), line, font=font, fill=color)
        y += line_height + gap
    return y


def apply_gradient(overlay: Image.Image, item: dict) -> None:
    kind = item["kind"]
    extent = float(item.get("extent", 0.45))
    max_alpha = int(item.get("max_alpha", 170))
    color = rgba(item.get("color", TEAL))[:3]
    pixels = overlay.load()
    if kind in {"gradient-left", "gradient-right"}:
        span = max(1, int(WIDTH * extent))
        for offset in range(span):
            alpha = int(max_alpha * ((1 - offset / span) ** 1.7))
            x = offset if kind == "gradient-left" else WIDTH - 1 - offset
            for y in range(HEIGHT):
                pixels[x, y] = (*color, alpha)
    elif kind in {"gradient-top", "gradient-bottom"}:
        span = max(1, int(HEIGHT * extent))
        for offset in range(span):
            alpha = int(max_alpha * ((1 - offset / span) ** 1.7))
            y = offset if kind == "gradient-top" else HEIGHT - 1 - offset
            for x in range(WIDTH):
                pixels[x, y] = (*color, alpha)
    else:
        raise ValueError(f"Unsupported gradient kind: {kind}")


def draw_scrims(base: Image.Image, scrims: list[dict]) -> Image.Image:
    for item in scrims:
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        if item["kind"].startswith("gradient-"):
            apply_gradient(overlay, item)
        elif item["kind"] == "box":
            draw = ImageDraw.Draw(overlay)
            x, y = int(item["x"]), int(item["y"])
            w, h = int(item["w"]), int(item["h"])
            outline = rgba(item["outline"]) if item.get("outline") else None
            draw.rounded_rectangle(
                (x, y, x + w, y + h),
                radius=int(item.get("radius", 8)),
                fill=rgba(item.get("color", TEAL), int(item.get("alpha", 165))),
                outline=outline,
                width=int(item.get("outline_width", 1)),
            )
        else:
            raise ValueError(f"Unsupported scrim kind: {item['kind']}")
        base = Image.alpha_composite(base, overlay)
    return base


def draw_accents(draw: ImageDraw.ImageDraw, accents: list[dict]) -> None:
    for item in accents:
        kind = item["kind"]
        color = rgba(item.get("color", LIME), int(item.get("alpha", 255)))
        if kind == "bar":
            x, y = int(item["x"]), int(item["y"])
            draw.rectangle((x, y, x + int(item["w"]), y + int(item["h"])), fill=color)
        elif kind == "line":
            draw.line([tuple(point) for point in item["points"]], fill=color, width=int(item.get("width", 3)))
        elif kind == "polygon":
            draw.polygon([tuple(point) for point in item["points"]], fill=color)
        else:
            raise ValueError(f"Unsupported accent kind: {kind}")


def draw_copy(draw: ImageDraw.ImageDraw, spec: dict) -> None:
    x, y, width = int(spec["x"]), int(spec["y"]), int(spec["width"])
    align = spec.get("align", "left")
    if spec.get("eyebrow"):
        font = load_font(int(spec.get("eyebrow_size", 28)), bold=True, condensed=True)
        y = draw_lines(
            draw,
            [str(spec["eyebrow"]).upper()],
            x,
            y,
            width,
            font,
            spec.get("eyebrow_color", LIME),
            3,
            align,
        ) + int(spec.get("eyebrow_gap", 18))
    title_font, title_lines = fit_wrapped_font(
        draw,
        str(spec["title"]),
        width,
        int(spec.get("title_size", 68)),
        int(spec.get("title_max_lines", 3)),
        bold=True,
        condensed=bool(spec.get("condensed", True)),
        min_size=int(spec.get("title_min_size", 34)),
    )
    y = draw_lines(
        draw,
        title_lines,
        x,
        y,
        width,
        title_font,
        spec.get("title_color", WHITE),
        int(spec.get("title_gap", 5)),
        align,
    )
    if spec.get("subtitle"):
        y += int(spec.get("subtitle_top", 14))
        sub_font, sub_lines = fit_wrapped_font(
            draw,
            str(spec["subtitle"]),
            width,
            int(spec.get("subtitle_size", 36)),
            int(spec.get("subtitle_max_lines", 3)),
            bold=bool(spec.get("subtitle_bold", True)),
            min_size=int(spec.get("subtitle_min_size", MIN_BODY_SIZE)),
        )
        draw_lines(
            draw,
            sub_lines,
            x,
            y,
            width,
            sub_font,
            spec.get("subtitle_color", WHITE),
            5,
            align,
        )


def draw_logo(base: Image.Image, logo_path: Path, spec: dict) -> None:
    logo = Image.open(logo_path).convert("RGBA")
    width = int(spec.get("width", 140))
    logo.thumbnail((width, int(width * 0.55)), Image.Resampling.LANCZOS)
    x, y = int(spec["x"]), int(spec["y"])
    pad = int(spec.get("padding", 9))
    field = spec.get("field", "white")
    field_color = {"lime": LIME, "white": WHITE, "dark": TEAL, "none": None}.get(field)
    if field_color:
        ImageDraw.Draw(base).rounded_rectangle(
            (x - pad, y - pad, x + logo.width + pad, y + logo.height + pad),
            radius=int(spec.get("radius", 5)),
            fill=rgba(field_color, int(spec.get("alpha", 245))),
        )
    base.alpha_composite(logo, (x, y))


def draw_stats(draw: ImageDraw.ImageDraw, spec: dict) -> None:
    items = spec.get("items", [])
    if not items:
        return
    x, y, width = int(spec["x"]), int(spec["y"]), int(spec["width"])
    direction = spec.get("direction", "horizontal")
    style = spec.get("style", "minimal")
    gap = int(spec.get("gap", 14))
    item_width = width if direction == "vertical" else (width - gap * (len(items) - 1)) // len(items)
    item_height = int(spec.get("item_height", 94))
    for index, item in enumerate(items):
        item_x = x if direction == "vertical" else x + index * (item_width + gap)
        item_y = y + index * (item_height + gap) if direction == "vertical" else y
        if style in {"glass", "rail"}:
            fill = rgba(spec.get("fill", TEAL), int(spec.get("alpha", 175 if style == "glass" else 220)))
            draw.rounded_rectangle(
                (item_x, item_y, item_x + item_width, item_y + item_height),
                radius=int(spec.get("radius", 7)),
                fill=fill,
            )
        if style == "rail":
            draw.rectangle((item_x, item_y, item_x + 6, item_y + item_height), fill=rgba(spec.get("accent", LIME)))
        value_font = load_font(int(spec.get("value_size", 48)), bold=True, condensed=True)
        label_font = load_font(int(spec.get("label_size", 28)), bold=bool(spec.get("label_bold", True)))
        padding = int(spec.get("padding", 16))
        text_x = item_x + padding
        value_y = item_y + 12
        draw.text(
            (text_x, value_y),
            str(item["value"]),
            font=value_font,
            fill=rgba(spec.get("value_color", WHITE)),
        )
        value_box = draw.textbbox((text_x, value_y), str(item["value"]), font=value_font)
        label_y = value_y + (value_box[3] - value_box[1]) + 12
        label_lines = wrap_lines(draw, str(item["label"]), label_font, item_width - padding * 2)
        if len(label_lines) > 2:
            raise ValueError(f"Stat label exceeds two lines: {item}")
        label_end = draw_lines(
            draw,
            label_lines,
            text_x,
            label_y,
            item_width - padding * 2,
            label_font,
            spec.get("label_color", WHITE),
            2,
        )
        if label_end > item_y + item_height + 4:
            raise ValueError(f"Stat text exceeds item height: {item}")


def draw_chips(draw: ImageDraw.ImageDraw, spec: dict) -> None:
    x, y = int(spec["x"]), int(spec["y"])
    gap = int(spec.get("gap", 10))
    font = load_font(int(spec.get("size", 28)), bold=True, condensed=True)
    for label in spec.get("items", []):
        box = draw.textbbox((0, 0), str(label), font=font)
        width = box[2] - box[0] + 28
        height = int(spec.get("height", 40))
        draw.rounded_rectangle(
            (x, y, x + width, y + height),
            radius=height // 2,
            fill=rgba(spec.get("fill", TEAL), int(spec.get("alpha", 190))),
            outline=rgba(spec.get("outline", LIME)),
            width=1,
        )
        draw.text((x + 14, y + 8), str(label), font=font, fill=rgba(spec.get("color", WHITE)))
        if spec.get("direction", "horizontal") == "vertical":
            y += height + gap
        else:
            x += width + gap


def draw_source(draw: ImageDraw.ImageDraw, spec: dict) -> None:
    font = load_font(int(spec.get("size", 22)))
    lines = wrap_lines(draw, str(spec["text"]), font, int(spec["width"]))
    if len(lines) > 2:
        raise ValueError("Source note exceeds two lines")
    draw_lines(
        draw,
        lines,
        int(spec["x"]),
        int(spec["y"]),
        int(spec["width"]),
        font,
        spec.get("color", WHITE),
        2,
        spec.get("align", "left"),
    )


def validate_spec(spec: dict) -> None:
    if "page_number" not in spec:
        raise ValueError("Missing page_number")
    if "copy" not in spec or "title" not in spec["copy"]:
        raise ValueError("Missing copy.title")
    for key in ("copy", "logo"):
        block = spec.get(key, {})
        for coordinate in ("x", "y"):
            limit = WIDTH if coordinate == "x" else HEIGHT
            if coordinate in block and not 0 <= int(block[coordinate]) <= limit:
                raise ValueError(f"{key}.{coordinate} is outside the canvas")
    if len(spec.get("stats", {}).get("items", [])) > 4:
        raise ValueError("Use no more than four stats")
    if len(spec.get("chips", {}).get("items", [])) > 5:
        raise ValueError("Use no more than five chips")
    copy = spec["copy"]
    if copy.get("eyebrow") and int(copy.get("eyebrow_size", 28)) < MIN_EYEBROW_SIZE:
        raise ValueError(f"eyebrow_size must be at least {MIN_EYEBROW_SIZE} for desktop readability")
    if int(copy.get("title_size", 68)) < MIN_TITLE_SIZE:
        raise ValueError(f"title_size must be at least {MIN_TITLE_SIZE} for desktop readability")
    if copy.get("subtitle") and int(copy.get("subtitle_size", 28)) < MIN_BODY_SIZE:
        raise ValueError(f"subtitle_size must be at least {MIN_BODY_SIZE} for desktop readability")
    stats = spec.get("stats", {})
    if stats:
        if int(stats.get("value_size", 38)) < MIN_VALUE_SIZE:
            raise ValueError(f"value_size must be at least {MIN_VALUE_SIZE}")
        if int(stats.get("label_size", 20)) < MIN_LABEL_SIZE:
            raise ValueError(f"label_size must be at least {MIN_LABEL_SIZE}")
    chips = spec.get("chips", {})
    if chips and int(chips.get("size", 20)) < MIN_LABEL_SIZE:
        raise ValueError(f"chip size must be at least {MIN_LABEL_SIZE}")
    source = spec.get("source", {})
    if source and int(source.get("size", 16)) < MIN_SOURCE_SIZE:
        raise ValueError(f"source size must be at least {MIN_SOURCE_SIZE}")
    logo = spec.get("logo", {})
    if logo and int(logo.get("width", 140)) > MAX_LOGO_WIDTH:
        raise ValueError(f"logo width must not exceed {MAX_LOGO_WIDTH} without revising the renderer")


def render(spec: dict, visual_path: Path, logo_path: Path) -> Image.Image:
    validate_spec(spec)
    visual = Image.open(visual_path).convert("RGB")
    base = ImageOps.fit(visual, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS).convert("RGBA")
    base = draw_scrims(base, spec.get("scrims", []))
    draw = ImageDraw.Draw(base)
    draw_accents(draw, spec.get("accents", []))
    if spec.get("stats"):
        draw_stats(draw, spec["stats"])
    if spec.get("chips"):
        draw_chips(draw, spec["chips"])
    draw_copy(draw, spec["copy"])
    if spec.get("source"):
        draw_source(draw, spec["source"])
    if spec.get("logo"):
        draw_logo(base, logo_path, spec["logo"])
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
