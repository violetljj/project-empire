"""Assemble the rendered material swatches into one review image."""

import json
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
PREVIEWS = ROOT / "previews"


def font(size, *, bold=False, chinese=False):
    if chinese:
        names = (Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts" / "msyh.ttc",
                 Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"))
    else:
        stem = "arialbd.ttf" if bold else "arial.ttf"
        names = (Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts" / stem,
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    for path in names:
        if path.is_file():
            return ImageFont.truetype(path, size)
    return None if chinese else ImageFont.load_default(size=size)


def trim_board(style, title):
    layout = json.loads((ROOT / "trims" / style / "layout.json").read_text(encoding="utf-8"))
    margin, header, row_h, label_w, strip_w = 24, 84, 112, 245, 1000
    height = header + len(layout["bands"]) * row_h + margin
    canvas = Image.new("RGB", (margin * 2 + label_w + strip_w, height), "#202327")
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 21), title, font=font(32, bold=True), fill="#EEE8DB")
    draw.text((margin, 57), "Building trims  ·  Golden hour  ·  U repeats", font=font(16), fill="#A9AEB3")
    draw.line((margin, 78, canvas.width - margin, 78), fill="#646762")
    name_font, scale_font = font(15, bold=True), font(13)
    with Image.open(PREVIEWS / f"trim_{style}.jpg") as image:
        ratio = image.height / layout["size"][1]
        for index, band in enumerate(layout["bands"]):
            _, top, _, bottom = band["rect_px_top_left"]
            strip = image.crop((0, round(top * ratio), image.width, round(bottom * ratio)))
            strip = strip.resize((strip_w, row_h - 9), Image.Resampling.LANCZOS)
            y = header + index * row_h
            canvas.paste(strip, (margin + label_w, y))
            draw.text((margin, y + 32), band["id"], font=name_font, fill="#ECE9DF")
            dimensions = f"{band['repeat_u_tiles']:g} × {band['height_tiles']:g} tiles"
            draw.text((margin, y + 55), dimensions, font=scale_font, fill="#C3A77E")
    canvas.save(PREVIEWS / f"trim_{style}_bands.jpg", quality=93, subsampling=0, optimize=True)


def main():
    specs = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["materials"]
    cols, card_w, image_h = 5, 312, 214
    gap, margin, header, label_h = 12, 27, 103, 47
    row_count = (len(specs) + cols - 1) // cols
    width = 2 * margin + cols * card_w + (cols - 1) * gap
    height = header + margin + row_count * (image_h + label_h) + (row_count - 1) * gap
    canvas = Image.new("RGB", (width, height), "#202327")
    draw = ImageDraw.Draw(canvas)
    title = font(34, bold=True)
    intro, identifier = font(17), font(16, bold=True)
    detail, native = font(12), font(13, chinese=True)
    draw.text((margin, 23), "Project Empire  /  Shared materials", font=title, fill="#EEE8DB")
    draw.text((margin, 68), f"{len(specs)} surfaces  ·  Golden hour  ·  AgX  ·  1 tile = 1 m", font=intro, fill="#A9AEB3")
    draw.line((margin, 94, width - margin, 94), fill="#646762")
    for index, entry in enumerate(specs):
        row, col = divmod(index, cols)
        x = margin + col * (card_w + gap)
        y = header + row * (image_h + label_h + gap)
        name = entry["id"]
        with Image.open(PREVIEWS / f"{name}.jpg") as image:
            scaled = ImageOps.fit(image, (card_w, image_h), Image.Resampling.LANCZOS)
            canvas.paste(scaled, (x, y))
        draw.rectangle((x, y + image_h, x + card_w - 1, y + image_h + label_h - 1), fill="#2A2D31")
        draw.text((x + 10, y + image_h + 6), name, font=identifier, fill="#ECE9DF")
        if native:
            draw.text((x + 10, y + image_h + 27), entry["name"], font=native, fill="#B3B8BB")
        u, v = entry["repeat_tiles"]
        draw.text((x + card_w - 10, y + image_h + 30), f"{u:g} × {v:g} tiles",
                  anchor="rs", font=detail, fill="#C3A77E")
    canvas.save(PREVIEWS / "overview.jpg", quality=92, subsampling=0, optimize=True)
    trim_board("west_europe", "Kingdom of Aegis")
    trim_board("steppe_nomad", "Khanate of the Steppe")


if __name__ == "__main__":
    main()
