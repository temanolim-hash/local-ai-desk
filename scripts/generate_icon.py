#!/usr/bin/env python3
"""Generate the multi-resolution Windows icon for the desktop launcher."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


ROOT_DIR = Path(__file__).resolve().parents[1]
ICON_SIZES = (16, 32, 48, 64, 128, 256)
CANVAS_SIZE = 1024


def create_icon() -> Image.Image:
    image = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    margin = 28
    draw.rounded_rectangle(
        (margin, margin, CANVAS_SIZE - margin, CANVAS_SIZE - margin),
        radius=220,
        fill="#111827",
        outline="#256A91",
        width=16,
    )

    cyan = "#67E8F9"
    white = "#F8FAFC"
    stroke = 62
    draw.line(
        ((390, 350), (270, 512), (390, 674)),
        fill=cyan,
        width=stroke,
        joint="curve",
    )
    draw.line(
        ((500, 650), (695, 650)),
        fill=white,
        width=stroke,
    )
    draw.ellipse((680, 286, 756, 362), fill=cyan)
    return image.resize((256, 256), Image.Resampling.LANCZOS)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR / "assets" / "app.ico",
        help="Output .ico path (default: assets/app.ico)",
    )
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    create_icon().save(output, format="ICO", sizes=[(size, size) for size in ICON_SIZES])
    print(f"Generated {output} ({', '.join(map(str, ICON_SIZES))} px)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
