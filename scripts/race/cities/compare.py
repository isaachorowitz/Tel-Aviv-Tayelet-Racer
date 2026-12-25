"""Build an offline photo / previous / revised comparison with Pillow.

From the repository root, pass one explicit triple per invocation:

  .venv/bin/python scripts/race/cities/compare.py --title "David Street" \
      --progress 159 --photo photos/market.jpg \
      --before old/drive_jerusalem_0159.png --after new/drive_jerusalem_0159.png \
      --layout row --output compare/market.png

RaceMode records integer meters, not camera poses. For custom filenames the
caller supplies the distance and is responsible for matching the two views.
"""

import argparse
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def check_frames(before, after, progress):
    course = None
    for path in (before, after):
        match = re.fullmatch(r"drive_(.+)_(\d+)", path.stem)
        if match:
            name, meters = match.groups()
            if int(meters) != progress:
                raise ValueError(f"{path.name} does not match {progress} m")
            if course is not None and course != name:
                raise ValueError(f"Different courses: {course} and {name}")
            course = name


def read_image(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def compose(images, title, layout, width):
    """Use a common scale for the race views and preserve every image edge."""
    gap = max(8, width // 80)
    label = ImageFont.load_default(size=gap * 2)
    heading = ImageFont.load_default(size=gap * 3)
    photo, before, after = images
    height = round(width * max(im.height / im.width for im in (before, after)))
    step = height + 5 * gap
    photo_height = step + height if layout == "split" else height
    photo_width = min(2 * width, round(photo.width * photo_height / photo.height))
    if layout == "column":
        photo_width = width
        photo_height = min(2 * height, round(width * photo.height / photo.width))
    photo_width = max(photo_width, round(label.getlength("Photo")) + gap)
    sizes = [(photo_width, photo_height), (width, height), (width, height)]
    if layout == "row":
        origins = [(0, 0), (photo_width + gap, 0), (photo_width + width + 2 * gap, 0)]
    elif layout == "split":
        origins = [(0, 0), (photo_width + gap, 0), (photo_width + gap, step)]
    else:
        first = photo_height + 5 * gap
        origins = [(0, 0), (0, first), (0, first + step)]

    body_width = max(x + w for (x, _), (w, _) in zip(origins, sizes))
    body_height = max(y + h for (_, y), (_, h) in zip(origins, sizes))
    top = 10 * gap
    if heading.getlength(title) > body_width:
        raise ValueError("Use a shorter title or a wider layout")
    sheet = Image.new("RGB", (body_width + 4 * gap, body_height + top + 2 * gap), "#16222c")
    draw = ImageDraw.Draw(sheet)
    draw.text((2 * gap, 3 * gap), title, font=heading, anchor="lm", fill="white")
    for image, caption, (x, y), size in zip(images, ("Photo", "Previous", "Revised"), origins, sizes):
        tile = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
        left = x + 2 * gap + (size[0] - tile.width) // 2
        upper = y + top + (size[1] - tile.height) // 2
        draw.text((x + 2 * gap, upper - 2 * gap), caption, font=label, anchor="lm", fill="#c8dae7")
        sheet.paste(tile, (left, upper))
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ("photo", "before", "after", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--title", required=True, help="Landmark or street name")
    parser.add_argument("--progress", required=True, type=int, help="Whole meters along the course")
    parser.add_argument("--layout", choices=("row", "split", "column"), default="row",
                        help="Side by side, photo left of stacked frames, or all stacked")
    parser.add_argument("--width", type=int, default=1280, help="Race frame width in pixels")
    args = parser.parse_args()
    if args.progress < 0 or not 320 <= args.width <= 4096:
        parser.error("Use nonnegative progress and a frame width from 320 to 4096")
    if args.output.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        parser.error("Choose a PNG or JPEG output")
    paths = (args.photo, args.before, args.after)
    try:
        check_frames(args.before, args.after, args.progress)
        if args.before.samefile(args.after):
            parser.error("Choose separate previous and revised frames")
        if args.output.exists() and any(args.output.samefile(path) for path in paths):
            parser.error("Choose an output separate from the inputs")
        images = [read_image(path) for path in paths]
        sheet = compose(images, f"{args.title}   /   {args.progress} m", args.layout, args.width)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.output, quality=95, subsampling=0)
        print(f"{args.output} ({sheet.width} x {sheet.height})")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
