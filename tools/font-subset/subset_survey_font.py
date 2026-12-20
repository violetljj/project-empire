"""Bake the field labels at their single HUD size, not a second full CJK font.
Uses Pillow's FreeType rasterizer and the HUD's Noto Serif SC (SIL OFL 1.1).
Regenerate after a building rename or a caption change. No runtime layout,
network fonts, additional Cargo features, or script segmentation data.
"""
import json
import pathlib
import re
import sys
from PIL import ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
RENDER = ROOT / 'crates/empire-render'
OUT = RENDER / 'fonts/survey.alpha'
SRC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r'C:\Windows\Fonts\NotoSerifSC-VF.ttf')
chars = set(chr(c) for c in range(32, 127)) | set('·×—（）ⅠⅡⅢⅣⅤ')
for source in ('crates/empire-client/src/host/registry.generated.json', 'packages/data/src/packs/desktop/content.json'):
    for entity in json.loads((ROOT / source).read_bytes())['entities']:
        if entity['kind'] == 'building':
            chars.update(entity['displayName'])
chars.update(re.findall(r'[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]', (RENDER / 'src/survey.rs').read_text('utf8')))
font = ImageFont.truetype(str(SRC), 16)
if 'Noto Serif SC' not in font.getname()[0]:
    raise ValueError('Expected the same Noto Serif SC VF source as the HUD.')
font.set_variation_by_axes([650])
result = bytearray()
# Fixed 18 x 22 cell, baseline at row 17; one pixel left bearing.
for c in sorted(chars):
    mask, (left, top) = font.getmask2(c, mode='L', anchor='ls')
    left += 1
    top += 17
    w, h = mask.size
    assert -1 <= left and left + w <= 19 and top >= 0 and top + h <= 22, c
    result.extend(ord(c).to_bytes(4, 'big'))
    result.append(round(font.getlength(c)))
    cell = bytearray(18 * 22)
    for i, alpha in enumerate(mask):
        x, y = left + i % w, top + i // w
        if 0 <= x < 18:
            cell[y*18+x] = alpha
    result.extend(cell)
OUT.parent.mkdir(exist_ok=True, parents=True)
OUT.write_bytes(result)
print(f'{len(chars)} glyphs, {len(result)} bytes -> {OUT.relative_to(ROOT)}')
