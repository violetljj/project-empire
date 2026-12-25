"""The Calendar Guard. Pattern book in the order of the two Solaris muster rolls."""

from pathlib import Path
from typing import NamedTuple


class Pattern(NamedTuple):
    part: str
    cn: str
    source: str
    role: str
    crown: str
    ground: str
    weapon: str
    hem: float
    plumes: int
    note: str
    grip: str

    @property
    def asset(self):
        return "v2_" + self.part + ("" if self.part == "captive" else "_meso_sun")

    @property
    def stock(self):
        return self.source.split("/")[-1]

    @property
    def totem(self):
        return self.crown in ("豹", "鹰")


roll = {
    "Balam": Pattern(
        "jaguar_warrior",
        "烈阳豹武士",
        "Jade/Dun",
        "Warden",
        "豹",
        "豹纹",
        "黑曜石刃棒",
        0.707,
        0,
        "耳盘、斑环、象牙犬齿。上颚压额，双眼不藏入兽口。",
        "长棒双沿嵌刃，盾背双扣，绿羽垂在前缘。",
    ),
    "Kot": Pattern(
        "eagle_scout",
        "鹰羽斥候",
        "Jade/Dun",
        "Warden",
        "鹰",
        "翡翠",
        "短刃羽盾",
        0.761,
        9,
        "金喙下露面，碧羽向后掠。肩背三重飞羽，奔跑时分层。",
        "短刃让出膝前空间，圆盾以日芒为记，轻装疾行。",
    ),
    "Chert": Pattern(
        "solar_captive_laborer",
        "神殿采石工",
        "Civic/meso_sun",
        "Civic",
        "巾",
        "白棉",
        "短柄凿镐",
        0.754,
        0,
        "石粉积在围腰下缘，左肩垫布承重，靛青布结收在后脑。",
        "空手行走。采石时再取镐，修筑换木槌，石料另挂。",
    ),
    "Ceiba": Pattern(
        "spearman",
        "长枪兵",
        "Jade/Qiang",
        "Spear",
        "束",
        "翡翠",
        "缠线长枪",
        0.713,
        3,
        "三根直立的翠羽和玉石额片。胸前拼棉甲，后身系绳。",
        "枪头黑曜石，缠藤护口；后手压尾、前掌滑接。",
    ),
    "Reed": Pattern(
        "archer",
        "弓箭手",
        "Jade/Gong",
        "Archer",
        "巾",
        "赭红",
        "木弓",
        0.704,
        2,
        "红褐窄披肩，羽片偏向后脑；额带与耳坠避开弦路。",
        "弦靠颊，短袖让弦；背筒斜置，箭羽露在右肩。",
    ),
    "Shell": Pattern(
        "shield_swordsman",
        "重盾剑士",
        "Jade/Dun",
        "Warden",
        "阶",
        "靛青",
        "阶纹盾刃",
        0.684,
        5,
        "白贝阶梯压青冠，黄铜护耳，厚棉护腰及护胫。",
        "大圆盾外圈交错的玉片，宽刃黑曜石棒有止滑尾扣。",
    ),
    "Maize": Pattern(
        "militia",
        "民兵",
        "Jade/Min",
        "Levy",
        "束",
        "玉米",
        "石斧",
        0.761,
        0,
        "粗麻短衣，绑腿和赤足皮底鞋。腰带是唯一的大块染色。",
        "楔形石斧绑在木柄上，刃口朝向挥击面。",
    ),
    "Obsidian": Pattern(
        "halberdier",
        "重戟禁卫",
        "Jade/Ji",
        "Spear",
        "阶",
        "玄黑",
        "双翼戟",
        0.702,
        7,
        "暗棉甲上横置三层镶金胸片，头顶是七羽放射冠。",
        "石刃与銎错层绑扎，后手留出杠杆，拦马时压低。",
    ),
    "Copal": Pattern(
        "heavy_crossbowman",
        "重甲劲弩手",
        "Jade/Nu",
        "Arbalest",
        "兜",
        "白棉",
        "重弩短机",
        0.677,
        1,
        "短檐护额，双层白绗甲。右锁骨空出弩托贴肩的凹面。",
        "弓臂两端绑色绳；托手在弩机下，不触发射弦。",
    ),
    "Dawn": Pattern(
        "skirmisher",
        "投矛手",
        "Court/Dart",
        "Skirmisher",
        "束",
        "赭红",
        "投矛",
        0.787,
        4,
        "轻量半披，冠羽向后侧散开，腰间备用绳绕两圈。",
        "盾只护前臂；投矛出手前，掌心、矛杆、上臂共面。",
    ),
    "Bound": Pattern(
        "captive",
        "俘虏",
        "Civic/meso_sun",
        "Civic",
        "发",
        "沙麻",
        "腕绳",
        0.782,
        0,
        "低头束发，留原队色布条。麻衣宽下摆，膝盖自由折叠。",
        "双腕在身前受缚，放松时绳索下垂。跪姿与押送分开。",
    ),
    "Lintel": Pattern(
        "field_pioneer",
        "战垒工兵",
        "Banner/Pioneer",
        "Pioneer",
        "巾",
        "沙麻",
        "长柄镐",
        0.717,
        0,
        "磨损的皮围兜和额带，背架绑短木桩，前身保持净空。",
        "镐头重端朝外，右肩引导劈落，背架避开肘关节。",
    ),
    "Balm": Pattern(
        "hospitaller_standard",
        "赭衣掌旗医官",
        "Banner/Order",
        "Order",
        "阶",
        "赭红",
        "药幡",
        0.571,
        3,
        "深朱长衣，白金领。冠饰不高过幡杆，药瓶系在离手一侧。",
        "幡杆由手托举，黄铜瓶套和宽皮带分散重量。",
    ),
    "Zenith": Pattern(
        "king",
        "日轮王",
        "Jade/Di",
        "Regent",
        "日",
        "翡翠",
        "权杖",
        0.497,
        15,
        "冠后双层绿羽组成完整日盘；胸前玉牌，金线垂穗及长袍。",
        "短金杖握于杖首之下，袍侧开缝，迈步不绊脚。",
    ),
    "Eclipse": Pattern(
        "monk",
        "司历祭司",
        "Jade/Chan",
        "Friar",
        "月",
        "白棉",
        "历环法杖",
        0.508,
        5,
        "白棉礼袍，赤黑遮阳边。竖直暗羽与半蚀金轮叠合。",
        "法杖顶环留负形；垂饰上收，不擦手背与前臂。",
    ),
    "Cinder": Pattern(
        "petard",
        "攻城爆破手",
        "Banner/Petard",
        "Petard",
        "兜",
        "玄黑",
        "箍桶",
        0.746,
        0,
        "烟黑防火短衣，黄铜窄额罩、短领、赭红结绳。",
        "两掌扣桶两侧，肘部下沉；火捻指向外侧。",
    ),
}
here = Path(__file__).resolve().parent
concepts = here.parents[4] / "concepts" / "form-solar"
