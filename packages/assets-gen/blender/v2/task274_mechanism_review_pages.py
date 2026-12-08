"""Lay out the Blender readbacks without resizing individual states to fit."""
import argparse
from pathlib import Path
import json
import struct

from PIL import Image, ImageDraw

from task271_review_data import digest
from task271_review_pages import PAPER, INK, SUB, txt
from task274_batch_pages import glb
from task274_review_pages import html


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / "tmp/task-274/review-mechanisms"
OUT = HERE / "previews"
W = 1360
TILE = "#e4e1d5"
LINE = "#c4bba7"
KEY = "#884b37"
CELL = 384


def board(title, descriptor, h):
    canvas = Image.new("RGB", (W, h), PAPER)
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 6), fill=KEY)
    txt(d, 28, 28, title, 37, INK, True)
    txt(d, 29, 86, descriptor, 17, SUB)
    return canvas, d


def paste(canvas, image, x, y, size=None, *, pixels=False):
    im = image.convert("RGBA")
    if size:
        im = im.resize(size, Image.Resampling.NEAREST if pixels else Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y), im.getchannel("A"))


def area(canvas, d, name, row, column, extent, label, *, swatches=True):
    left, top, w, h = extent
    d.rectangle((left, top, left+w-1, top+h-1), fill=TILE)
    txt(d, left+16, top+14, label, 17, INK, True)
    with Image.open(WORK / (name + ".png")) as sheet:
        tile = sheet.crop((column*CELL, row*CELL, (column+1)*CELL, (row+1)*CELL))
    side = min(w - (70 if swatches else 12), h-44)
    margin = (w - side - (54 if swatches else 0)) // 2
    paste(canvas, tile, left+margin, top+37+(h-37-side)//2, (side, side))
    if swatches:
        with Image.open(WORK / f"{name}-{row}-{column}-24.png") as tiny:
            paste(canvas, tiny, left+w-50, top+h//2-35)
            paste(canvas, tiny, left+w-62, top+h//2, (48, 48), pixels=True)
        txt(d, left+w-62, top+h//2+57, "24 px", 12, SUB)


def publish(name, canvas):
    file = OUT / ("task274-mechanism-" + name + ".png")
    # Palette affects only the printed board, never the VAT or raw evidence.
    canvas.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(file, optimize=True)
    return file.name


def floor_bounds(path):
    doc, blob = glb(path)
    primitive, = doc["meshes"][0]["primitives"]
    accessor = doc["accessors"][primitive["attributes"]["POSITION"]]
    view = doc["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", 12)
    if accessor["componentType"] != 5126 or accessor["type"] != "VEC3":
        raise ValueError("Expected floating-point GLB positions")
    points = (struct.unpack_from("<fff", blob, start+i*stride) for i in range(accessor["count"]))
    floor = [(x, z) for x, y, z in points if abs(y) < .000001]
    return tuple((min(axis), max(axis)) for axis in zip(*floor, strict=True))


def temple(meta):
    extents = [floor_bounds(ROOT / path) for path in meta["sources"]]
    if not all(box == extents[0] for box in extents):
        raise ValueError("Pyramid floors are not aligned")
    (x0, x1), (z0, z1) = extents[0]
    canvas, d = board("曦阳  /  神殿加层", "37° 正交镜头　·　两排共用同一底面、观察点和世界比例。右侧为原生 24 px 及两倍最近邻放大。", 950)
    for row, seat in enumerate(("蓝方", "红方")):
        for col, stage in enumerate(("基座", "二阶", "三阶", "四阶")):
            area(canvas, d, "temple", row, col, (26+col*329, 128+row*275, 319, 263),
                 f"Stage {col+1}  /  {stage}　·　{seat}")
    area(canvas, d, "previous-altar", 0, 0, (26, 688, 319, 238), "原样片  /  带祭坛", swatches=False)
    area(canvas, d, "previous-altar", 0, 1, (355, 688, 319, 238), "当前 Stage 1  /  基座", swatches=False)
    txt(d, 708, 741, "最低一层", 24, INK, True)
    txt(d, 708, 790, "新基座撤去旧样片的独立祭坛，不移动台基。", 18, SUB)
    txt(d, 708, 833, f"四态地面中心 X/Z = ({(x1+x0)/2:g}, {(z1+z0)/2:g})；底面 {x1-x0:g} × {z1-z0:g} 格。", 18, SUB)
    return publish("temple", canvas)


def foundry(meta):
    normal, cold = (ROOT / path for path in meta["sources"])
    if floor_bounds(normal) != floor_bounds(cold):
        raise ValueError("Foundry floor changed")
    doc, _ = glb(cold)
    for m in doc["materials"]:
        if "emissiveTexture" in m or any(m.get("emissiveFactor", (0,0,0))):
            raise ValueError("Cold furnace has an emissive material")
    (x0, x1), (z0, z1) = floor_bounds(cold)
    canvas, d = board("赤铁  /  高炉停炉", "同一炉坊的正常态与停炉态。对齐场地边缘、烟道和水车轴，再比较炉口。", 819)
    for row, seat in enumerate(("蓝方", "红方")):
        for col, state in enumerate(("运行", "停炉")):
            area(canvas, d, "foundry", row, col, (26+col*384, 130+row*325, 373, 311), f"{state}　·　{seat}")
    for row, (state, caption) in enumerate((("hot", "正常态  /  炉口"), ("cold", "停炉态  /  炉口与积灰"))):
        x, y = 803, 130+325*row
        d.rectangle((x, y, x+528, y+310), fill=TILE)
        txt(d, x+16, y+15, caption, 17, INK, True)
        with Image.open(WORK / (state + "-mouth.png")) as im:
            paste(canvas, im, x+50, y+45, (428, 262))
    txt(d, 29, 778, f"底面 {x1-x0:g} × {z1-z0:g} 格，热冷中心一致。冷炉 GLB：自发光 RGB = (0, 0, 0)，无自发光贴图。", 17, SUB)
    return publish("foundry", canvas)


def captive(meta):
    canvas, d = board("俘虏  /  跪坐与短步", "旧版无此独立状态资产。下图直接解码出货 VAT；上排和中排保持相同的 37° 镜头与地面参照。", 946)
    for row, seat in enumerate(("蓝方", "红方")):
        for col, state in enumerate(("idle  /  低头跪坐", "walk  /  缚手短步")):
            area(canvas, d, "captive", row, col, (26+col*658, 124+row*238, 647, 228), f"{state}　·　{seat}")
    txt(d, 29, 624, "行进四相", 23, INK, True)
    fps, frames = meta["fps"], meta["walkFrames"]
    gait = meta["gait"]
    txt(d, 179, 629, f'{gait["stepsPerMinute"]:g} 步/分钟  ·  参考 {gait["speed"]:.2f} 格/秒  ·  连续支撑最大滑移 {gait["maxSlide"]:.5f} 格  ·  {fps} FPS', 16, SUB)
    for i, frame in enumerate(frames):
        area(canvas, d, "steps", 0, i, (26+i*329, 674, 319, 248), f"walk　F{frame:02d}", swatches=False)
    return publish("captive", canvas)


def streets(_):
    canvas, d = board("同国组合  /  游戏尺度", "同一三维场地实摆。左为曦阳坡地，右为赤铁聚落；建筑未独立缩放。", 603)
    for i, (image, title, caption) in enumerate((
            ("ridge", "神殿与梯田", "曦阳四阶神殿，旁为同国农业样片。"),
            ("yard", "炉坊与市镇", "赤铁高炉停炉态，后方为同国黑暗时代城镇中心。"))):
        x = 26+658*i
        d.rectangle((x, 125, x+647, 500), fill=TILE)
        with Image.open(WORK / (image + ".png")) as im:
            paste(canvas, im, x, 128, (647, 367))
        txt(d, x+4, 516, title, 22, INK, True)
        txt(d, x+4, 557, caption, 16, SUB)
    return publish("streets", canvas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions-sha", required=True, help="Positions SHA-256 signed by the gait check")
    parser.add_argument("--speed", type=float, required=True, help="Tile speed used for the gait check")
    parser.add_argument("--max-slide", type=float, required=True, help="Measured continuous support slide in tiles")
    args = parser.parse_args()
    items = []
    receipts = {}
    for group, title in (("temple", "神殿四层"), ("foundry", "高炉热冷态"), ("captive", "俘虏双动作"), ("streets", "同国组合")):
        meta = json.loads((WORK / (group + ".json")).read_text(encoding="utf-8"))
        for path, expected in (meta["sources"] | meta.get("previous", {})).items():
            if digest(ROOT / path) != expected:
                raise ValueError(f"Re-render {group}: source changed: {path}")
        if group == "captive":
            positions, = [sha for path, sha in meta["sources"].items() if path.endswith("/positions.png")]
            if positions != args.positions_sha:
                raise ValueError("Gait measurement does not match the photographed positions")
            vat = json.loads((ROOT / next(p for p in meta["sources"] if p.endswith("vat.json"))).read_text())
            walk, = [clip for clip in vat["clips"] if clip["name"] == "walk"]
            meta["gait"] = dict(speed=args.speed, maxSlide=args.max_slide, stepsPerMinute=120/walk["durationSeconds"])
        filename = {"temple": temple, "foundry": foundry, "captive": captive, "streets": streets}[group](meta)
        receipts[group] = dict(**meta, plate=filename, plateSha256=digest(OUT / filename))
        items.append((group, title, filename))
    intro = "<p>本轮交付四个神殿状态、一件俘虏和一件停炉态。审片图来自客户端资产文件；点图查看原始大小。</p>"
    nav = "<nav>" + "".join(f'<a href="#{key}">{title}</a>' for key, title, _ in items) + "</nav>"
    plates = "".join(f'<section id="{key}"><a href="{file}"><img src="{file}" alt="{title}审片卡"></a></section>'
                     for key, title, file in items)
    data = json.dumps(receipts, ensure_ascii=False, separators=(",", ":"))
    page = html("机制状态资产", intro + nav + plates + '<script type="application/json" id="signed-assets">' + data + "</script>")
    (OUT / "task274-mechanisms.html").write_text(page, encoding="utf-8")
