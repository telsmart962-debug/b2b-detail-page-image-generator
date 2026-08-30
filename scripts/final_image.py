#!/usr/bin/env python3
"""Write a final B2B page as an atomic, size-bounded PNG."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PIL import Image


FINAL_SIZE = (1536, 1024)
MAX_FILE_BYTES = 5_000_000


def save_final_png(
    image: Image.Image,
    output_path: Path,
    *,
    max_file_bytes: int = MAX_FILE_BYTES,
) -> int:
    """Save without metadata and publish only after format, size, and byte checks pass."""
    if output_path.suffix.lower() != ".png":
        raise ValueError("Final detail pages must use the .png extension")
    if image.size != FINAL_SIZE:
        raise ValueError(f"Final image must be {FINAL_SIZE[0]}x{FINAL_SIZE[1]}; got {image.size}")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{output_path.stem}-",
        suffix=".part.png",
        dir=output_path.parent,
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        image.convert("RGB").save(
            temporary_path,
            format="PNG",
            optimize=True,
            compress_level=9,
        )
        file_bytes = temporary_path.stat().st_size
        if file_bytes > max_file_bytes:
            raise ValueError(
                f"Final PNG is {file_bytes:,} bytes; limit is {max_file_bytes:,}. "
                "Revise the visual and rerender without lowering resolution or Image-2 quality."
            )
        with Image.open(temporary_path) as rendered:
            if rendered.format != "PNG":
                raise ValueError(f"Final image format is {rendered.format}, expected PNG")
            if rendered.size != FINAL_SIZE:
                raise ValueError(f"Final image is {rendered.size}, expected {FINAL_SIZE}")
            rendered.verify()
        os.replace(temporary_path, output_path)
        return file_bytes
    finally:
        temporary_path.unlink(missing_ok=True)
