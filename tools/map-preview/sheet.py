"""Paint certified MapDocument thumbnails with seat and draw markers at their actual tiles."""
import json
import math
import os
from pathlib import Path
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont


PAPER = "#172329"
PANEL = "#233239"
WHITE = "#e8efed"
MUTED = "#a8bdbb"
LUCK = "#85f2ed"
ALERT = "#ef8477"
LEGEND = [
    ("block", "#88a069", "Land"), ("block", "#2b513c", "Forest"),
    ("block", "#ba9263", "Road"), ("block", "#767e84", "Ridge"),
    ("block", "#32658b", "Water"), ("block", "#fcc430", "Gold"),
    ("block", "#dfe1e4", "Stone"), ("block", "#d16343", "Food"),
    ("cross", "#d1a4ff", "Sacred / relic"), ("start", WHITE, "Spawn"),
    ("ring", LUCK, "Drawn site"),
]


def font(size, bold=False, chinese=False):
    windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    names = (["msyhbd.ttc" if bold else "msyh.ttc", "NotoSansCJK-Regular.ttc"]
             if chinese else ["segoeuib.ttf" if bold else "segoeui.ttf",
                              "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"])
    for name in names:
        for path in (windows / name, Path("/usr/share/fonts/opentype/noto") / name, name):
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                pass
    return None if chinese else ImageFont.load_default(size)


def marker(draw, style, color, x, y, radius):
    box = (x - radius, y - radius, x + radius, y + radius)
    if style == "block":
        draw.rectangle(box, fill=color)
    elif style == "ring":
        draw.ellipse(box, outline=PAPER, width=2)
        draw.ellipse((box[0] + 1, box[1] + 1, box[2] - 1, box[3] - 1), outline=color, width=1)
    elif style == "cross":
        draw.line((x - radius, y, x + radius, y), fill=PAPER, width=3)
        draw.line((x, y - radius, x, y + radius), fill=PAPER, width=3)
        draw.line((x - radius, y, x + radius, y), fill=color, width=1)
        draw.line((x, y - radius, x, y + radius), fill=color, width=1)
    elif style == "start":
        draw.polygon([(x, y-radius), (x+radius, y), (x, y+radius), (x-radius, y)],
                     fill=color, outline=PAPER, width=1)
        draw.point((x, y), fill=PAPER)


def paint_tile(sheet, draw, scratch, row, meta, left, top, pixels, small):
    attempt = row["attempts"][-1] if row["attempts"] else {}
    if row["passed"]:
        with Image.open(scratch / f"{row['seed']}.ppm") as thumb:
            sheet.paste(thumb.resize((pixels, pixels), Image.Resampling.NEAREST), (left, top))
        scale = pixels / meta["size"]

        def point(entry):
            return (left + int((entry["tileX"] + 0.5) * scale),
                    top + int((entry["tileY"] + 0.5) * scale))

        for deal in attempt["draws"]:
            for pick in deal["picks"]:
                if pick["shared"]:
                    continue
                x, y = point(pick)
                if deal["siteId"] in meta["luckSites"]:
                    marker(draw, "ring", LUCK, x, y, max(4, round(2.7 * scale)))
                if deal["kind"] in ("relic", "sacred_site"):
                    marker(draw, "cross", "#eaceff", x, y, max(2, round(1.3 * scale)))
        for start in row["starts"]:
            marker(draw, "start", WHITE, *point(start), max(4, round(2.3 * scale)))
    else:
        draw.rectangle((left, top, left + pixels - 1, top + pixels - 1),
                       fill="#422c30", outline=ALERT, width=2)
        draw.text((left + 8, top + 8), "GENERATION FAILED", font=small, fill=ALERT)
        reason = row.get("error") or attempt.get("error") or "Floor failed"
        lines = textwrap.wrap(reason, width=max(10, pixels // 8 - 2))
        draw.multiline_text((left + 8, top + 32), "\n".join(lines[:max(1, (pixels - 40) // 17)]),
                            font=small, fill=WHITE, spacing=3)
    y = top + pixels
    draw.rectangle((left, y, left + pixels - 1, y + 23), fill=PANEL)
    draw.text((left + 6, y + 3), f"#{row['seed']}", font=small, fill=WHITE)
    count = len(row["attempts"])
    if count > 1 or not row["passed"]:
        label = f"{count} tries"
        draw.text((left + pixels - draw.textlength(label, font=small) - 6, y + 3),
                  label, font=small, fill=MUTED if row["passed"] else ALERT)


def page(scratch, meta, rows, name):
    cols = min(len(rows), math.ceil(math.sqrt(len(rows) * 1.15)))
    pixels = max(144, min(560, 560 // cols))
    margin, gutter = 22, 8
    width = max(604, margin * 2 + cols * pixels + (cols - 1) * gutter)
    title = meta["name"]
    title_font = font(25, True, True)
    if title_font is None:
        title = meta["skeleton"].replace("_", " ").title()
        title_font = font(25, True)
    sub_font, small = font(15), font(13, True)
    legend_row, pos, legend = 0, margin, []
    for style, color, label in LEGEND:
        span = 32 + int(sub_font.getlength(label))
        if pos + span > width - margin:
            legend_row += 1
            pos = margin
        legend.append((style, color, label, pos, 86 + legend_row * 22))
        pos += span
    header = 110 + legend_row * 22
    row_height = pixels + 24 + gutter
    height = header + math.ceil(len(rows) / cols) * row_height + margin - gutter
    sheet = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(sheet)
    draw.text((margin, 12), title, fill=WHITE, font=title_font)
    mode = "competitive" if meta["competitive"] else "independent draws"
    summary = (f"{meta['seats']} seats   /   {meta['size']} x {meta['size']} tiles   /   {mode}"
               f"   /   seeds {rows[0]['seed']} to {rows[-1]['seed']}")
    draw.text((margin, 53), summary, fill=MUTED, font=sub_font)
    verdict = f"{meta['passed']} / {meta['to'] - meta['from'] + 1} passed"
    draw.text((width - margin - draw.textlength(verdict, font=sub_font), 23), verdict,
              fill=LUCK if meta["passed"] == meta["to"] - meta["from"] + 1 else ALERT, font=sub_font)
    for style, color, label, x, y in legend:
        marker(draw, style, color, x + 5, y + 2, 4)
        draw.text((x + 15, y - 9), label, fill=MUTED, font=sub_font)
    for index, row in enumerate(rows):
        left = margin + index % cols * (pixels + gutter)
        top = header + index // cols * row_height
        paint_tile(sheet, draw, scratch, row, meta, left, top, pixels, small)
    sheet.save(scratch / name, format="PNG", compress_level=2)


def main():
    scratch = Path(sys.argv[1])
    meta = json.loads((scratch / "sheet-meta.json").read_text(encoding="utf-8"))
    rows = json.loads((scratch / "rows.json").read_text(encoding="utf-8"))
    for index, name in enumerate(meta["sheets"]):
        page(scratch, meta, rows[200 * index:200 * (index + 1)], name)


if __name__ == "__main__":
    main()
