"""Rework proof: three roof functions, one world scale, true 24×24 render targets.

TASK280_BUILDING_PASS=rework blender -b -P task280_roof_review.py
Then run task280_review_pages.py --index with the same environment.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from task280_review_data import OUT, WORK, current, dump, sha

MODELS = (("blacksmith", "铁匠铺"), ("siege_workshop", "攻城工坊"), ("market", "市场"))
SHEET = "task280-rework-roofs.png"


def photograph():
    import bpy
    import task271_review_studio as studio
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = WORK / "roofs"
    folder.mkdir(parents=True, exist_ok=True)
    shapes = []
    for role, label in MODELS:
        path = current(f"v2_{role}_ironforge_guild")
        shape = studio.static(path)
        centre, span = studio.view_frame([shape.points], studio.GAME_DIRECTION, 1, 1, .84)
        shapes.append((role, label, path, shape, centre, span))
    span = max(item[-1] for item in shapes)
    records = {}
    for role, label, path, shape, centre, _ in shapes:
        scene = bpy.data.scenes.new(label)
        studio.attach(scene, shape, "blue")
        file = folder / (role + ".png")
        studio.shoot(scene, file, (Vector(centre), span), 24, 24)
        records[role] = dict(model=sha(path), pixels=sha(file))
    dump(folder / "shot.json", dict(span=span, direction=list(studio.GAME_DIRECTION), records=records))


def gallery():
    import json
    from PIL import Image, ImageDraw
    from task271_review_pages import txt

    folder = WORK / "roofs"
    shot = json.loads((folder / "shot.json").read_text(encoding="utf8"))
    board = Image.new("RGB", (720, 255), "#f7f4e9")
    draw = ImageDraw.Draw(board)
    for i, (role, label) in enumerate(MODELS):
        path = folder / (role + ".png")
        row = shot["records"][role]
        if sha(path) != row["pixels"] or sha(current(f"v2_{role}_ironforge_guild")) != row["model"]:
            raise ValueError(f"Rephotograph {role}")
        im = Image.open(path).convert("RGBA")
        if im.size != (24, 24) or not im.getbbox():
            raise ValueError(f"Missing native portrait: {role}")
        alpha = im.getchannel("A")
        large = im.resize((96, 96), Image.Resampling.NEAREST)
        shadow = Image.new("RGB", (96, 96), "#312e29")
        x = i * 240 + 15
        txt(draw, x, 10, label, 21, bold=True)
        board.paste(im, (x, 51), alpha)
        board.paste(large, (x, 92), large.getchannel("A"))
        board.paste(shadow, (x+106, 92), large.getchannel("A"))
    txt(draw, 15, 213, "上：原生 24 px　　下：4 倍最近邻与同一帧的透明度剪影", 16)
    board.save(OUT / SHEET, optimize=True)
    return (f'<section><h2>屋顶用途 · 三栋同排</h2><p>三栋使用同一正交尺度、灯光和朝向，'
            f'分别直接渲染为 24 × 24；剪影只取该帧透明度。</p><a href="{SHEET}">'
            f'<img class="street" src="{SHEET}" width="720" height="255" alt="铁匠铺、攻城工坊和市场的同排实拍与剪影"></a>'
            '<p><a href="task280-index.html">上一轮已通过的街景</a> · '
            '<a href="task280-units.html">本轮 32 件单位、器械和舰船</a></p></section>')


if __name__ == "__main__":
    photograph()
