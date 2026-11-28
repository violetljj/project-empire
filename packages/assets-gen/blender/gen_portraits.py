"""Photograph the exported GLBs for the HUD and the illustrated collection plates.

Run with Blender 5.3 in background mode, followed by -- <assets root> <previews>.
Cycles, ImBuf, BLF, the fonts and NumPy all ship with Blender.
"""

import argparse
from dataclasses import dataclass
from math import ceil, cos, hypot, radians, sin, tan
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
    "stone_gate": "石城门", "palisade_gate": "木城门",
    "neutral_market": "中立古商驿", "outpost": "侦察哨站",
}
UNITS = {
    "villager": "村民",
    "militia": "民兵",
    "spearman": "长矛兵",
    "shield_swordsman": "重盾剑士", "halberdier": "重戟禁卫", "royal_longbowman": "皇家长弓手",
    "archer": "弓箭手",
    "scout_cavalry": "斥候骑兵",
    "hussar_raider": "翼骠骑兵",
    "knight": "骑士",
    "trade_cart": "贸易马车", "king": "国王",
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
    "sheep": "绵羊", "sacred_site": "神圣遗址",
}
PROPS = {
    "prop_rock_cluster": "苔岩", "prop_flowers_grass": "野花草簇", "prop_bridge_wood": "浅滩木桥",
    "prop_tree_stump": "伐木树桩", "prop_scaffold_frame": "木作脚手架",
    "prop_carry_wood": "原木捆", "prop_carry_gold": "金矿袋",
    "prop_carry_stone": "石料捆", "prop_carry_food": "麦穗浆果筐",
}
ECOLOGY = ["pine_tree", "oak_tree", "palm_tree", "deer", "gold_mine", "prop_rock_cluster",
           "prop_flowers_grass", "relic", "stone_mine", "berry_bush", "farm", "prop_bridge_wood"]
NEW_CIVS = {
    "town_center_nordic_viking_dark": "霜狼公国 · 龙头长厅",
    "town_center_byzantine_med_dark": "紫宸拜占庭 · 拱廊宫",
    "town_center_meso_sun_dark": "曦阳神国 · 太阳祭坛",
    "university_west_europe_castle": "大学 · 观星学院",
    "house_nordic_viking_dark": "霜狼公国 · 草顶木屋",
    "house_byzantine_med_dark": "紫宸拜占庭 · 红瓦民居",
    "house_meso_sun_dark": "曦阳神国 · 茅顶民居",
    "wonder_west_europe_imperial": "奇观 · 金顶大教堂",
    "wonder_east_asia_imperial": "玄曜 · 皇极天坛祈年殿",
    "wonder_steppe_nomad_imperial": "苍穹 · 大汗金顶斡耳朵",
    "wonder_desert_oasis_imperial": "新月 · 智慧宫黄金碧穹圣殿",
    "wonder_meso_sun_imperial": "曦阳 · 太阳羽蛇神九阶金字塔",
    "wonder_nordic_viking_imperial": "霜狼 · 瓦尔哈拉英灵巨殿",
    "wonder_byzantine_med_imperial": "紫宸 · 圣索菲亚紫穹大圣堂",
    "wonder_ironforge_guild_imperial": "赤铁 · 帝国星盘大钟楼与蒸汽圣炉",
}
SIEGE_SUPPORT = {
    "organ_gun": "风琴炮",
    "springald": "重型弩炮", "bombard_cannon": "重型加农炮",
    "battering_ram": "包铁冲车", "mangonel": "配重投石车", "monk": "僧侣",
    "skirmisher": "标枪散兵", "cavalry_archer": "轻装骑射手", "trebuchet": "巨型配重投石机",
}
UNIQUE_UNITS = {
    "templar_paladin": "圣盾王国 · 圣殿骑士", "steppe_mangudai": "苍穹汗国 · 怯薛骑射手",
    "repeater_crossbowman": "玄曜皇朝 · 连弩卫士", "imperial_camel": "新月商邦 · 御甲战驼",
    "frost_berserker": "霜狼公国 · 狂战士", "cataphract": "紫宸拜占庭 · 具装圣骑",
    "jaguar_warrior": "曦阳神国 · 美洲豹战士", "hand_cannoneer_guard": "赤铁工坊邦 · 火铳近卫",
}
M8B_BUILDINGS = {
    "granary": "皇家粮仓", "guild_hall": "工匠行会", "arsenal": "皇家兵工厂", "keep_tower": "要塞箭堡",
    "chapter_house": "圣盾 · 骑士修会堂", "ovoo_pasture": "苍穹 · 大汗牧栏敖包",
    "imperial_academy": "玄曜 · 司天观星台", "caravanserai_palace": "新月 · 绿洲大巴扎",
    "mead_hall": "霜狼 · 英灵长厅", "aqueduct_cistern": "紫宸 · 帝国蓄水池",
    "sun_pyramid": "曦阳 · 太阳神金字塔", "steam_foundry": "赤铁 · 蒸汽鼓风高炉",
}
M8B_UNITS = {
    "heavy_crossbowman": "重甲劲弩手", "camel_rider": "轻装骆驼骑兵",
    "hand_cannoneer": "火绳枪手", "petard": "攻城爆破手",
    "eagle_scout": "曦阳 · 鹰羽斥候", "nomad_horse_archer": "苍穹 · 游牧轻弓骑",
}
M10_BUILDINGS = {
    "town_center_steppe_nomad_castle": "苍穹汗国 · 黄金大汗牙帐",
    "town_center_east_asia_castle": "玄曜皇朝 · 重檐琉璃宫殿",
    "town_center_desert_oasis_castle": "新月商邦 · 拱穹苏丹宫",
    "town_center_nordic_viking_castle": "霜狼公国 · 霜石龙头王厅",
    "town_center_byzantine_med_castle": "紫宸拜占庭 · 紫金圣穹宫廷",
    "town_center_meso_sun_castle": "曦阳神国 · 羽蛇太阳神庙宫",
    "house_west_europe_castle": "城堡时代 · 双山墙贵族民居",
    "barracks_west_europe_castle": "城堡时代 · 双塔演武堡",
    "landmark_feudal_eco": "皇家商会金库", "landmark_feudal_mil": "铁砧演武要塞",
    "landmark_castle_eco": "帝国圣辉大修院", "landmark_castle_mil": "雄狮皇家军学院",
    "landmark_imperial_eco": "万国大交易所", "landmark_imperial_mil": "皇家火药统帅部",
    "trade_waystation": "古商道驿站", "field_stakes": "野战拒马阵",
}
M10_NATURE = {
    "rich_gold_mine": "王者富金矿脉", "rich_stone_mine": "皇家富大理石矿",
}
M10_PROPS = {
    "turret_boiling_oil": "滚油城防槽", "turret_springald": "城楼扭力弩台",
    "turret_cannon": "城防加农炮座",
}
M11_WILDLIFE = {
    "wild_boar": "狂暴野猪", "gray_wolf": "灰狼", "brown_bear": "棕熊", "desert_lion": "荒漠雄狮",
    "shore_fish": "浅滩鱼群", "deep_fish": "深海鱼群",
}
M11_SHIPS = {
    "fishing_boat": "渔船", "transport_ship": "运输船", "war_galley": "桨帆战舰",
    "fire_ship": "喷火战船", "demolition_raft": "爆破火船", "cannon_galleon": "重炮盖伦",
}
GROUPS = {"buildings": BUILDINGS | WEST | CIVIC | NEW_CIVS | M8B_BUILDINGS | M10_BUILDINGS
                       | {"farm": "麦田", "dock": "码头", "harbor_fort": "海防炮台",
                          "castle_east_asia_castle": "玄曜 · 重檐瓮城", "castle_steppe_nomad_castle": "苍穹 · 汗廷大牙帐",
                          "castle_desert_oasis_castle": "新月 · 绿洲堡垒", "castle_nordic_viking_castle": "霜狼 · 龙首长厅",
                          "castle_byzantine_med_castle": "紫宸 · 八角帝堡", "castle_meso_sun_castle": "曦阳 · 羽蛇神殿",
                          "castle_ironforge_guild_castle": "赤铁 · 黄铜星堡"},
          "units": UNITS | SIEGE_SUPPORT | UNIQUE_UNITS | M8B_UNITS | M11_SHIPS,
          "nature": NATURE | M10_NATURE | M11_WILDLIFE, "props": PROPS | M10_PROPS}

# Stage the character's signature gesture for the HUD, using only poses in
# the shipped GLB. Azimuth is measured from the front, elevation is always 38°.
PORTRAIT_POSES = {
    "springald": ("idle", 1, 52), "bombard_cannon": ("idle", 1, 54),
    "sheep": ("idle", 1, 43), "deer": ("walk", 4, 48), "sacred_site": ("idle", 1, 27),
    "militia": ("idle", 1, 24), "scout_cavalry": ("walk", 4, 46),
    # Look almost along the furrows so the dark channels survive the HUD's 40 px downsample.
    "farm": ("idle", 1, 6), "mill_dark": ("idle", 0, 22),
    "king": ("idle", 1, 25), "spearman": ("idle", 1, 24), "trade_cart": ("walk", 5, 53),
    "villager": ("idle", 1, 26), "archer": ("attack", 16, 42), "knight": ("idle", 1, 50),
    "royal_longbowman": ("attack", 16, -105),
    "cavalry_archer": ("attack", 14, -45), "steppe_mangudai": ("attack", 14, -45),
    "templar_paladin": ("idle", 1, 42), "cataphract": ("idle", 1, 42),
    "imperial_camel": ("idle", 1, 53), "monk": ("attack", 18, 33),
    "trebuchet": ("idle", 1, 68),
    "heavy_crossbowman": ("idle", 1, 30), "camel_rider": ("idle", 1, 50),
    "hand_cannoneer": ("idle", 1, 32), "petard": ("walk", 4, 28),
    "eagle_scout": ("walk", 4, 30), "nomad_horse_archer": ("attack", 14, -45),
    "wild_boar": ("idle", 1, 48), "gray_wolf": ("walk", 4, 55),
    "brown_bear": ("idle", 1, 35), "desert_lion": ("idle", 1, 45),
    "fishing_boat": ("idle", 1, 46), "transport_ship": ("idle", 1, 48),
    "war_galley": ("idle", 1, 55), "fire_ship": ("idle", 1, 48),
    "demolition_raft": ("idle", 1, 42), "cannon_galleon": ("idle", 1, 58),
}

# Spears and upright bows extend well above the face at queue size. Photograph these
# figures closer to eye level; the horse and weapon then read at 24 px as separate shapes.
HUD_UNIT_ANGLES = {
    "archer": (-66, 27), "halberdier": (18, 26), "royal_longbowman": (-105, 26),
    "skirmisher": (18, 26), "knight": (72, 27), "cataphract": (72, 27),
    "hussar_raider": (66, 27), "cavalry_archer": (-66, 27),
}

@dataclass
class Portrait:
    key: str
    name: str
    pixels: np.ndarray
    height: float
    contacts: tuple = ()


@dataclass(frozen=True)
class Plate:
    filename: str
    keys: dict | list
    title: str
    series: str
    columns: int
    hero: str | None = None
    sheep: bool = False

    def members(self):
        # The sheep portrait also appears in the title band of the starter unit plate.
        return set(self.keys) | ({"sheep"} if self.sheep else set())


PLATES = (
    Plate("buildings.png", BUILDINGS, "西欧建筑图册", "ARCHITECTURE", 4, hero="mill_dark"),
    Plate("units.png", UNITS, "兵种图册", "MUSTER ROLL", 3, sheep=True),
    Plate("civilizations.png", CIVIC, "四文明 · 城镇与民居", "CIVILIZATIONS", 4),
    Plate("western_landmarks.png", WEST, "圣盾王国 · 王廷与行会", "WESTERN REALM", 3),
    Plate("ecology.png", ECOLOGY, "山林、田野与浅滩", "FIELD STUDIES", 4),
    Plate("new_civs.png", NEW_CIVS, "三文明建筑、大学与奇观", "CITIES & MONUMENTS", 4),
    Plate("siege_monks.png", SIEGE_SUPPORT, "攻城、宗教与支援兵种", "SIEGE & SUPPORT", 3),
    Plate("unique_units.png", UNIQUE_UNITS, "八文明 · 城堡精锐", "CASTLE RETINUES", 4),
)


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


def photograph(path, category, temp_png, pose=None, *, with_contacts=False):
    # Blender resolves render paths against the .blend file. Headless callers
    # also use this function directly, so anchor both paths before resetting it.
    path = Path(path).resolve()
    temp_png = Path(temp_png).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    scene = bpy.context.scene
    pose = pose or PORTRAIT_POSES.get(path.stem)
    clip, frame = pose[:2] if pose else ("idle", 1)
    for obj in scene.objects:
        anim = obj.animation_data
        track = anim.nla_tracks.get(clip) if anim else None
        if track and track.strips:
            anim.action = track.strips[0].action
            anim.action_slot = track.strips[0].action_slot
    scene.frame_set(frame)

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
    if any(path.stem in series for series in (CIVIC, WEST, ECOLOGY, NEW_CIVS, SIEGE_SUPPORT, UNIQUE_UNITS)):
        direction = Vector((.93, -1.0, hypot(.93, 1.0) * tan(radians(38))))
    if pose:
        azimuth = radians(pose[2])
        direction = Vector((sin(azimuth),-cos(azimuth),tan(radians(38))))
    if path.stem in HUD_UNIT_ANGLES:
        azimuth, elevation = (radians(value) for value in HUD_UNIT_ANGLES[path.stem])
        direction = Vector((sin(azimuth), -cos(azimuth), tan(elevation)))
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
    if path.stem in HUD_UNIT_ANGLES:
        studio_lamp("Portrait fill", target, direction * 2.7 + Vector((0, 0, 1)), 3.0, 180, (.94, .95, 1.0), span)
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
    scene.view_settings.exposure = .25 if path.stem in HUD_UNIT_ANGLES else -.5
    scene.render.filepath = str(temp_png)
    bpy.ops.render.render(write_still=True)
    buffer = imbuf.load(str(temp_png))
    with buffer.with_buffer() as view:
        pixels = np.asarray(view)[::-1].copy()
    buffer.free()
    yy, xx = np.where(pixels[:, :, 3] > 32)
    if not len(xx):
        raise ValueError(f"Portrait render contains no silhouette: {path}")
    x0, y0 = max(0, xx.min()-2), max(0, yy.min()-2)
    crop = pixels[y0:yy.max()+3, x0:xx.max()+3]
    height = float(np.ptp(coords[:, 2]))
    if not with_contacts:
        return crop, height
    # Orthographically project the actual contact points. A single blob at the
    # bottom of the silhouette makes the rear feet of a horse appear to float.
    floor = coords[coords[:,2] <= coords[:,2].min() + min(.025,.03*height)].copy()
    floor[:,2] = coords[:,2].min()
    cells = np.floor(floor[:,:2]/max(.032,span*.075)).astype(int)
    unique, group = np.unique(cells,axis=0,return_inverse=True)
    points = np.asarray([floor[group==i].mean(axis=0) for i in range(len(unique))]) @ basis
    middle = (upper+lower)*.5
    scale = pixels.shape[0]/camera.data.ortho_scale
    contacts = tuple(((pixels.shape[1]*.5+(p[0]-middle[0])*scale-x0)/crop.shape[1],
                      (pixels.shape[0]*.5-(p[1]-middle[1])*scale-y0)/crop.shape[0])
                     for p in points)
    return crop, height, contacts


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


def composite_model(canvas, pixels, bounds, outline, contacts=()):
    left, top, width, height = bounds
    ratio = min((width - 6) / pixels.shape[1], (height - 6) / pixels.shape[0])
    w, h = max(1, round(pixels.shape[1]*ratio)), max(1, round(pixels.shape[0]*ratio))
    src = resize(pixels, w, h)
    x, y = left + (width-w)//2, top + (height-h)//2
    # The contact shadow is restricted to the plate and is independent of the HUD background.
    yy, xx = np.ogrid[:height, :width]
    shadow = np.exp(-((xx-width*0.51)/max(w*0.41, 1))**2 - ((yy-(y-top+h-3))/max(h*0.037, 2))**2)
    if contacts:
        shadow *= .48
        # Cast a short cool contact shadow under each hoof, wheel and stone foot.
        local = np.zeros_like(shadow)
        radius = max(w,h)*.055
        for u,v in contacts:
            dx = (xx-(x-left+w*u+radius*.12))/radius
            dy = (yy-(y-top+h*v+radius*.07))/max(1,radius*.37)
            np.maximum(local,np.exp(-dx*dx-dy*dy),out=local)
        shadow = np.maximum(shadow, local*1.65)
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


def transparent_hud_icon(pixels, filename):
    """Fit the subject to 119 of 128 pixels; filter coverage and colour together."""
    if Path(filename).stem in HUD_UNIT_ANGLES:
        # Trim only the sparse tip of upright weapons. Keep the head, shield, horse
        # and feet in frame while increasing their share of the small silhouette.
        coverage = pixels[:, :, 3].sum(axis=1, dtype=np.float64).cumsum()
        top = min(int(np.searchsorted(coverage, coverage[-1] * .016)), pixels.shape[0] // 6)
        pixels = pixels[top:]
    pixels = pixels.copy()
    pixels[:, :, :3] = np.rint(pixels[:, :, :3] * (pixels[:, :, 3:4].astype(float) / 255))
    scale = 476 / max(pixels.shape[:2])
    w, h = (max(1, round(v * scale)) for v in (pixels.shape[1], pixels.shape[0]))
    canvas = np.zeros((512, 512, 4), dtype=np.uint8)
    x, y = (512 - w) // 2, (512 - h) // 2
    canvas[y:y+h, x:x+w] = resize(pixels, w, h)
    out = canvas.reshape(128, 4, 128, 4, 4).mean(axis=(1, 3))
    out[:, :, :3] *= 255 / np.maximum(1, out[:, :, 3:4])
    buf = to_imbuf(np.rint(np.clip(out, 0, 255)).astype(np.uint8))
    try:
        imbuf.write(buf, filepath=str(filename))
    finally:
        buf.free()


def photograph_standalone(model, filename, exposure):
    """Use the same view for standalone models in a geometry build or a portrait-only refresh."""
    angle = 18 if model.stem == "prop_bamboo_bridge" else 25
    category = model.parent.name
    pose = None if model.stem in GROUPS[category] else ("idle", 1, angle)
    pixels, _ = photograph(model, category, exposure, pose)
    transparent_hud_icon(pixels, filename)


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
        composite_model(canvas, p.pixels, (x+13, y+7, w-26, h-78), 2 if p is hero else 1, p.contacts)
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


def main(asset_root, previews, only=None, skip_previews=False, source_root=None):
    source_root = source_root or asset_root
    available = set().union(*GROUPS.values())
    selected = available if only is None else set(only)
    # Additional rosters export their own icons during a model build. A portrait-only
    # refresh can use the already published GLB without invoking any geometry generator.
    extra = selected - available
    standalone = {}
    if extra:
        for root in (source_root, asset_root):
            for folder in GROUPS:
                for model in (root / "models" / folder).glob("*.glb"):
                    if model.stem in extra:
                        standalone[model.stem] = model
    unknown = extra - standalone.keys()
    if not selected or unknown:
        raise ValueError(f"Unknown or empty portrait selection: {sorted(unknown)}")
    plates = [] if skip_previews else [plate for plate in PLATES if selected & plate.members()]
    plate_members = set().union(*(plate.members() for plate in plates))
    needed = selected | plate_members
    icons = asset_root / "icons"
    icons.mkdir(exist_ok=True, parents=True)
    if plates:
        previews.mkdir(exist_ok=True, parents=True)
    portraits = []
    # Cycles writes display-transformed sRGB. Only the final plates/icons persist.
    with tempfile.TemporaryDirectory(prefix=".studio-", dir=icons) as temp:
        for key, model in sorted(standalone.items()):
            photograph_standalone(model, icons / f"{key}.png", Path(temp) / "exposure.png")
        for category, group in GROUPS.items():
            for key, name in group.items():
                if key not in needed:
                    continue
                relative = Path("models") / category / f"{key}.glb"
                model = asset_root / relative
                if not model.is_file():
                    model = source_root / relative
                if not model.is_file():
                    raise FileNotFoundError(model)
                contacts = key in plate_members and (
                    any(key in series for series in (NEW_CIVS, SIEGE_SUPPORT, UNIQUE_UNITS)) or
                    key in ("stone_mine", "berry_bush")
                )
                portrait = Portrait(key, name, *photograph(model, category, Path(temp) / "exposure.png",
                                                           with_contacts=contacts))
                if key in selected:
                    transparent_hud_icon(portrait.pixels, icons / f"{key}.png")
                if key in plate_members:
                    portraits.append(portrait)
    if plates:
        fonts = load_fonts()
        for plate in plates:
            draw_plate(portraits, previews / plate.filename, fonts, plate.keys, plate.title,
                       plate.series, plate.columns, hero_key=plate.hero, show_sheep=plate.sheep)
    print(f"[blender-gen] Rendered {len(selected)} HUD icons and {len(plates)} isometric plates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("assets", type=Path)
    parser.add_argument("previews", type=Path)
    parser.add_argument("--only")
    parser.add_argument("--skip-previews", action="store_true")
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    main(args.assets.resolve(), args.previews.resolve(),
         args.only.split(",") if args.only is not None else None,
         args.skip_previews, args.source_root.resolve() if args.source_root else None)
