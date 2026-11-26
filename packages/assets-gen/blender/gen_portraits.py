"""Photograph the exported GLBs for the HUD and the two illustrated muster sheets.

Run with Blender 5.3 in background mode, followed by -- <assets root> <previews>.
Cycles, ImBuf, BLF, the fonts and NumPy all ship with Blender.
"""

from dataclasses import dataclass
from math import ceil, hypot, radians, tan
from pathlib import Path
import sys
import tempfile

import blf
import bpy
import imbuf
import numpy as np
from mathutils import Vector


BUILDINGS = {
    "mill_dark": "风车磨坊",
    "house_west_europe_dark": "茅顶民居",
    "house_west_europe_feudal": "瓦顶民居",
    "barracks_west_europe_dark": "木栅兵营",
    "barracks_west_europe_feudal": "石基兵营",
    "lumber_camp_dark": "伐木场",
    "mining_camp_dark": "采矿场",
    "town_center_west_europe_dark": "城镇中心",
    "archery_range_west_europe_feudal": "射箭场",
    "stable_west_europe_feudal": "马厩",
    "watch_tower_feudal": "瞭望塔",
    "palisade_wall": "木栅墙",
    "stone_wall": "石城墙",
}
UNITS = {
    "villager": "村民",
    "militia": "民兵",
    "spearman": "长矛兵",
    "archer": "弓箭手",
    "scout_cavalry": "斥候骑兵",
    "knight": "骑士",
}
WEST = {
    "town_center_west_europe_dark": "黑暗时代 · 议事长屋",
    "town_center_west_europe_feudal": "封建时代 · 石门公馆",
    "town_center_west_europe_castle": "城堡时代 · 双塔市政厅",
    "town_center_west_europe_imperial": "帝王时代 · 皇家议政厅",
    "castle_west_europe_castle": "圣盾城堡",
    "blacksmith_west_europe_feudal": "铁匠铺",
    "market_west_europe_feudal": "市集",
    "monastery_west_europe_castle": "修道院",
    "siege_workshop_west_europe_castle": "器械工坊",
}
CIVIC = {
    "town_center_west_europe_dark": "圣盾王国 · 城镇中心",
    "town_center_steppe_nomad_dark": "苍穹汗国 · 大汗金帐",
    "town_center_east_asia_dark": "玄曜皇朝 · 重檐殿堂",
    "town_center_desert_oasis_dark": "新月商邦 · 拱廊宫苑",
    "house_west_europe_dark": "圣盾王国 · 茅顶民居",
    "house_steppe_nomad_dark": "苍穹汗国 · 白毡家帐",
    "house_east_asia_dark": "玄曜皇朝 · 青瓦民居",
    "house_desert_oasis_dark": "新月商邦 · 沙岩庭院",
}
NATURE = {
    "pine_tree": "风折松", "oak_tree": "老橡树", "palm_tree": "绿洲棕榈", "deer": "梅花鹿",
    "gold_mine": "金矿脉", "relic": "圣物匣", "stone_mine": "花岗石矿", "berry_bush": "浆果丛",
    "sheep": "绵羊",
}
PROPS = {"prop_rock_cluster": "苔岩", "prop_flowers_grass": "野花草簇", "prop_bridge_wood": "浅滩木桥"}
ECOLOGY = ["pine_tree", "oak_tree", "palm_tree", "deer", "gold_mine", "prop_rock_cluster",
           "prop_flowers_grass", "relic", "stone_mine", "berry_bush", "farm", "prop_bridge_wood"]
GROUPS = {"buildings": BUILDINGS | WEST | CIVIC | {"farm":"麦田"}, "units": UNITS,
          "nature": NATURE, "props": PROPS}


@dataclass
class Portrait:
    key: str
    name: str
    pixels: np.ndarray
    height: float


def studio_lamp(name, target, offset, size, power, color, span):
    lamp = bpy.data.lights.new(name, type="AREA")
    lamp.energy = power * span * span
    lamp.shape = "DISK"
    lamp.size = size * span
    lamp.color = color
    obj = bpy.data.objects.new(name, lamp)
    bpy.context.collection.objects.link(obj)
    obj.location = target + Vector(offset) * span
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def photograph(path, category, temp_png):
    # Blender resolves render paths against the .blend file. Headless callers
    # also use this function directly, so anchor both paths before resetting it.
    path = Path(path).resolve()
    temp_png = Path(temp_png).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    scene = bpy.context.scene
    for obj in scene.objects:
        anim = obj.animation_data
        idle = anim.nla_tracks.get("idle") if anim else None
        if idle and idle.strips:
            anim.action = idle.strips[0].action
            anim.action_slot = idle.strips[0].action_slot
    scene.frame_set(1)

    # Fit the actual vertices, including the rigid parts in their imported pose.
    coords = []
    deps = bpy.context.evaluated_depsgraph_get()
    # The importer creates a hidden Icosphere for bone display. Only the
    # evaluated renderable instances contribute to scale and camera framing.
    for instance in deps.object_instances:
        evaluated = instance.object
        if evaluated.type != "MESH" or evaluated.hide_render or not instance.show_self:
            continue
        vertices = evaluated.data.vertices
        pts = np.empty(3 * len(vertices), dtype=np.float32)
        vertices.foreach_get("co", pts)
        matrix = np.asarray(instance.matrix_world)
        coords.append(pts.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3])
    coords = np.concatenate(coords)
    direction = Vector((0.93, -1.0, 1.01) if category == "buildings" else (0.80, -1.15, 0.72))
    if path.stem in CIVIC or path.stem in WEST or path.stem in ECOLOGY:
        direction = Vector((.93, -1.0, hypot(.93, 1.0) * tan(radians(38))))
    if path.stem == "archer":  # Show the bowstring in silhouette beside the body.
        direction.x *= -1
    direction.normalize()
    camera = bpy.data.objects.new("Plate camera", bpy.data.cameras.new("Orthographic"))
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    rotation = (-direction).to_track_quat("-Z", "Y")
    camera.rotation_euler = rotation.to_euler()
    basis = np.asarray(rotation.to_matrix())
    projected = coords @ basis
    lower, upper = projected.min(axis=0), projected.max(axis=0)
    target = Vector(basis @ ((lower + upper) / 2))
    span = max((upper - lower)[:2])
    camera.location = target + direction * (span * 3)
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = span * 1.09
    camera.data.clip_start = 0.01
    studio_lamp("Warm key", target, (-1.5, -2.2, 3.8), 2.4, 295, (1.0, 0.83, 0.65), span)
    studio_lamp("Sky fill", target, (2.3, -0.2, 1.5), 2.9, 120, (0.69, 0.82, 1.0), span)
    studio_lamp("Rim", target, (-0.4, 2.2, 2.5), 1.4, 215, (1.0, 0.86, 0.60), span)
    scene.world = bpy.data.worlds.new("Overcast sky")
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.40, 0.46, 0.54, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.34
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 8
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.5
    scene.render.filepath = str(temp_png)
    bpy.ops.render.render(write_still=True)
    buffer = imbuf.load(str(temp_png))
    with buffer.with_buffer() as view:
        pixels = np.asarray(view)[::-1].copy()
    buffer.free()
    yy, xx = np.where(pixels[:, :, 3] > 32)
    if not len(xx):
        raise ValueError(f"Portrait render contains no silhouette: {path}")
    crop = pixels[max(0, yy.min()-2):yy.max()+3, max(0, xx.min()-2):xx.max()+3]
    return crop, float(np.ptp(coords[:, 2]))


def to_imbuf(pixels):
    height, width = pixels.shape[:2]
    buf = imbuf.new((width, height), planes=32)
    with buf.with_buffer(write=True) as view:
        np.asarray(view)[:] = pixels[::-1]
    return buf


def resize(pixels, width, height):
    buf = to_imbuf(pixels)
    buf.resize((width, height), method="BILINEAR")
    with buf.with_buffer() as view:
        result = np.asarray(view)[::-1].copy()
    buf.free()
    return result


def composite_model(canvas, pixels, bounds, outline):
    left, top, width, height = bounds
    ratio = min((width - 6) / pixels.shape[1], (height - 6) / pixels.shape[0])
    w, h = max(1, round(pixels.shape[1]*ratio)), max(1, round(pixels.shape[0]*ratio))
    src = resize(pixels, w, h)
    x, y = left + (width-w)//2, top + (height-h)//2
    # The contact shadow is restricted to the plate and is independent of the HUD background.
    yy, xx = np.ogrid[:height, :width]
    shadow = np.exp(-((xx-width*0.51)/max(w*0.41, 1))**2 - ((yy-(y-top+h-3))/max(h*0.037, 2))**2)
    patch = canvas[top:top+height, left:left+width, :3]
    patch[:] = patch * (1 - shadow[:, :, None]*0.24)
    alpha = src[:, :, 3].astype(float)/255
    border = np.pad(alpha, outline*2)
    diameter = outline*2
    stroke = np.maximum.reduce([
        border[dy:dy+h+diameter, dx:dx+w+diameter]
        for dy in range(diameter+1) for dx in range(diameter+1)
        if (dy-outline)**2 + (dx-outline)**2 <= outline**2
    ])[:, :, None] * 0.84
    dest = canvas[y-outline:y+h+outline, x-outline:x+w+outline, :3]
    dest[:] = dest*(1-stroke) + np.array((44, 38, 31))*stroke
    dest = canvas[y:y+h, x:x+w, :3]
    dest[:] = dest*(1-alpha[:, :, None]) + src[:, :, :3]*alpha[:, :, None]


def hud_icon(pixels, filename):
    # Four samples per axis preserve the chamfer tips and slim gold engravings at 128 px.
    size = 512
    yy, xx = np.mgrid[:size, :size].astype(float) / 4
    edge = np.minimum.reduce([xx, yy, 127.75-xx, 127.75-yy])
    chamfer = (np.minimum(xx, 127.75-xx) + np.minimum(yy, 127.75-yy) - 9) * 0.7071
    rim = np.minimum(edge, chamfer)
    field_light = np.exp(-((xx-48)/57)**2 - ((yy-44)/65)**2)
    tooth = np.sin(xx*8.3+yy*6.3) * np.cos(yy*3.6-xx*2.3)
    rgb = np.array((40, 45, 41)) + np.array((49, 48, 34))*field_light[:, :, None] + tooth[:, :, None]*1.4
    # A fine, incised compass rose behind the figure, like a painted shield boss.
    distance = np.hypot(xx-64, yy-66)
    for radius in (45, 47):
        ring = (np.abs(distance-radius) < .34) & (rim > 7)
        rgb[ring] += 9
    glint = (1.0 - (xx+yy)/256)[:, :, None]
    rgb[rim < 5.8] = (39, 29, 23)
    rgb[rim < 4.5] = (185, 141, 81)
    rgb[rim < 3.6] = (67, 48, 31)
    bronze = np.array((104, 72, 42)) + glint*np.array((127, 112, 80))
    rgb[rim < 3.0] = bronze[rim < 3.0]
    rgb[rim < 1.0] = (48, 34, 24)
    u, v = np.minimum(xx, 127.75-xx), np.minimum(yy, 127.75-yy)
    corner = (np.abs(u-9)+np.abs(v-9) < 2.4) & (rim > 4.5)
    rgb[corner] = (217, 179, 111)
    rgb[(np.abs(u-9)+np.abs(v-9) < 1.0) & corner] = (255, 224, 163)
    canvas = np.empty((size, size, 4), dtype=np.uint8)
    canvas[:, :, :3] = np.clip(rgb, 0, 255)
    canvas[:, :, 3] = np.where(rim >= 0, 255, 0)
    composite_model(canvas, pixels, (25, 26, 462, 458), outline=3)
    # Box-filter all 16 spatial samples; ImBuf's bilinear resize would skip samples.
    out = canvas.reshape(128, 4, 128, 4, 4).mean(axis=(1, 3)).round().astype(np.uint8)
    buf = to_imbuf(out)
    imbuf.write(buf, filepath=str(filename))
    buf.free()


def load_fonts():
    directory = Path(bpy.utils.system_resource("DATAFILES", path="fonts"))
    return tuple(blf.load(str(directory / name)) for name in
                 ("Noto Sans CJK Regular.woff2", "Inter.woff2", "DejaVuSansMono.woff2"))


def draw_text(buf, font, size, x, baseline, color, copy):
    blf.size(font, size)
    blf.position(font, x, buf.size[1]-baseline, 0)
    blf.color(font, *(channel/255 for channel in color), 1)
    with blf.bind_imbuf(font, buf):
        blf.draw_buffer(font, copy)


def draw_plate(portraits, path, fonts, keys, title, series, cols, hero_key=None, show_sheep=False):
    by_key = {p.key: p for p in portraits}
    subjects = [by_key[key] for key in keys if key in by_key]
    if not subjects:
        return
    sheep = by_key.get("sheep") if show_sheep else None
    col_w = 357 if show_sheep else 337 if hero_key else 414
    row_h = 346 if show_sheep else 261 if hero_key else 322
    hero = by_key.get(hero_key) if len(subjects) >= 5 else None
    occupied = {(0, 0), (1, 0), (0, 1), (1, 1)} if hero else set()
    slots = [(hero, 0, 0, 2, 2)] if hero else []
    for p in subjects:
        if p is hero:
            continue
        idx = 0
        while (idx % cols, idx // cols) in occupied:
            idx += 1
        c, r = idx % cols, idx // cols
        slots.append((p, c, r, 1, 1))
        occupied.add((c, r))
    rows = ceil((max(r*cols+c for c, r in occupied)+1) / cols)
    margin, header, footer = 31, 125, 38
    width, height = col_w*cols+margin*2, row_h*rows+header+footer
    yy, xx = np.ogrid[:height, :width]
    paper = (3.2*np.sin(xx*0.023 + yy*0.012) + 1.6*np.sin(yy*0.18+xx*0.04)
             + 1.0*np.sin(xx*1.31)*np.cos(yy*0.83))
    canvas = np.full((height, width, 4), 255, dtype=np.uint8)
    canvas[:, :, :3] = np.array((221, 207, 177))+paper[:, :, None]
    canvas[:header-9, :, :3] = (38, 47, 43)
    canvas[header-12:header-9, :, :3] = (166, 130, 78)
    labels = [
        (1, 14, margin, 30, (222, 180, 113), "PROJECT EMPIRE     /     " + series),
        (0, 38, margin-1, 84, (248, 237, 208), title),
    ]
    if sheep:
        composite_model(canvas, sheep.pixels, (width-183, 7, 110, 97), 1)
        labels.append((0, 15, width-70, 77, (232, 213, 175), "绵羊"))
    for p, c, r, across, down in slots:
        x, y = margin+c*col_w, header+r*row_h
        w, h = col_w*across, row_h*down
        canvas[y+8:y+h-5, x:x+1, :3] = (188, 170, 140)
        canvas[y+h-2:y+h-1, x+10:x+w-10, :3] = (155, 137, 108)
        composite_model(canvas, p.pixels, (x+13, y+7, w-26, h-78), 2 if p is hero else 1)
        labels.extend([
            (0, 23, x+15, y+h-36, (47, 48, 39), keys[p.key] if isinstance(keys, dict) else p.name),
            (2, 11, x+16, y+h-16, (80, 71, 55), p.key),
            (2, 12, x+w-90, y+h-38, (87, 75, 57), f"H {p.height:.2f} m"),
        ])
    labels.append((0, 13, margin+4, height-13, (76, 68, 54), "图中单体独立取景  ·  H 为模型高度  ·  1 米对应 1 逻辑瓦片"))
    buf = to_imbuf(canvas)
    for font, size, x, baseline, color, copy in labels:
        draw_text(buf, fonts[font], size, x, baseline, color, copy)
    imbuf.write(buf, filepath=str(path))
    buf.free()


def main(asset_root, previews):
    icons = asset_root / "icons"
    icons.mkdir(exist_ok=True, parents=True)
    previews.mkdir(exist_ok=True, parents=True)
    portraits = []
    # Cycles writes display-transformed sRGB. Only the final plates/icons persist.
    with tempfile.TemporaryDirectory(prefix=".studio-", dir=previews) as temp:
        for category, group in GROUPS.items():
            for key, name in group.items():
                model = asset_root / "models" / category / f"{key}.glb"
                if not model.is_file():
                    raise FileNotFoundError(model)
                pixels, height = photograph(model, category, Path(temp) / "exposure.png")
                hud_icon(pixels, icons / f"{key}.png")
                portraits.append(Portrait(key, name, pixels, height))
    if not portraits:
        raise RuntimeError(f"No pack GLBs were found under {asset_root}")
    fonts = load_fonts()
    draw_plate(portraits, previews / "buildings.png", fonts, BUILDINGS, "西欧建筑图册",
               "ARCHITECTURE", 4, hero_key="mill_dark")
    draw_plate(portraits, previews / "units.png", fonts, UNITS, "兵种图册", "MUSTER ROLL", 3, show_sheep=True)
    draw_plate(portraits, previews / "civilizations.png", fonts, CIVIC, "四文明 · 城镇与民居", "CIVILIZATIONS", 4)
    draw_plate(portraits, previews / "western_landmarks.png", fonts, WEST, "圣盾王国 · 王廷与行会", "WESTERN REALM", 3)
    draw_plate(portraits, previews / "ecology.png", fonts, ECOLOGY, "山林、田野与浅滩", "FIELD STUDIES", 4)
    print(f"[blender-gen] Rendered {len(portraits)} HUD icons and isometric plates")


if __name__ == "__main__":
    assets, output = sys.argv[sys.argv.index("--") + 1:]
    main(Path(assets).resolve(), Path(output).resolve())
