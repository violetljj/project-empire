"""Check the exported heraldry against the game's eight seat colors at 24 pixels."""

import json
from pathlib import Path
import re

from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
REVIEW = ROOT / "packages/client/public/assets/models/v2/review"


def luminance(rgb):
    values = [channel/255.0 for channel in rgb]
    linear = [value/12.92 if value <= .04045 else ((value+.055)/1.055)**2.4 for value in values]
    return sum(value*weight for value,weight in zip(linear,(.2126,.7152,.0722),strict=True))


def contrast(a,b):
    return (max(a,b)+.05)/(min(a,b)+.05)


def readable_pixels(glyph,color):
    base = luminance(color)
    visible = 0
    for r,g,b,a in glyph.getdata():
        if a < 224:
            continue
        mixed = tuple(round(src*a/255+dst*(1-a/255)) for src,dst in zip((r,g,b),color,strict=True))
        if contrast(luminance(mixed),base) >= 3.0:
            visible += 1
    return visible


def main():
    contract = (ROOT/"packages/contracts/src/primitives.ts").read_text(encoding="utf-8")
    start = contract.index("export const TEAM_COLORS")
    hexes = re.findall(r"'(#[0-9a-fA-F]{6})'",contract[start:contract.index("] as const",start)])
    if len(hexes) != 8:
        raise ValueError("Expected eight player seats")
    canvas = Image.new("RGB",(1176,332),"#202327")
    draw = ImageDraw.Draw(canvas)
    title, small = ImageFont.load_default(size=28), ImageFont.load_default(size=14)
    draw.text((26,19),"Civilization decals / Seat colors",font=title,fill="#EEE8DB")
    draw.text((27,54),"Each large emblem is paired with a native 24 px sample.",font=small,fill="#B3B7BE")
    result = {}
    for row,(style,label) in enumerate((("west_europe","Aegis"),("steppe_nomad","Steppe"))):
        with Image.open(REVIEW/f"emblem_{style}.png") as image:
            large = image.convert("RGBA").resize((58,58),Image.Resampling.LANCZOS)
            tiny = image.convert("RGBA").resize((24,24),Image.Resampling.LANCZOS)
        result[style] = {}
        for seat,hex_color in enumerate(hexes):
            color = ImageColor.getrgb(hex_color)
            count = readable_pixels(tiny,color)
            if count < 30:
                raise ValueError(f"{style}: {seat} has only {count} high-contrast pixels at 24 px")
            result[style][hex_color] = count
            x,y=134+seat*128,88+row*107
            draw.rectangle((x,y,x+114,y+73),fill=hex_color)
            canvas.paste(large,(x+3,y+7),large)
            canvas.paste(tiny,(x+73,y+24),tiny)
            if row == 0:
                draw.text((x,285),f"P{seat}  {hex_color.upper()}",font=small,fill="#ECE9DF")
        draw.text((26,114+row*107),label,font=small,fill="#EEE8DB")
    canvas.save(REVIEW/"seat_readability.jpg",quality=94,subsampling=0)
    (REVIEW/"seat_readability.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("Both decals passed all eight seat colors at 24 px")


if __name__ == "__main__":
    main()
