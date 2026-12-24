"""Qara / field fittings. Separate stock poses, never import an old runtime mesh."""

from pathlib import Path
from typing import NamedTuple


class Pattern(NamedTuple):
    part: str
    cn: str
    master: str
    role: str
    cap: str
    armour: int
    length: float
    beard: float
    note: str

    @property
    def asset(self):
        return f"v2_{self.part}_steppe_nomad"


line = [
    Pattern(
        "spearman",
        "长枪兵",
        "Jade/Qiang",
        "Spear",
        "铁盔",
        3,
        0.71,
        0.056,
        "包铁尖顶，垂耳锁片；尾穗收在枪颈下",
    ),
    Pattern(
        "archer", "弓箭手", "Jade/Gong", "Archer", "毡帽", 1, 0.65, 0, "双垂辫，弓背缠白角；袖口让开弦路"
    ),
    Pattern(
        "shield_swordsman",
        "重盾剑士",
        "Jade/Dun",
        "Warden",
        "钵盔",
        4,
        0.66,
        0.084,
        "铆接铁帘，盾心铜钉；腰下三片覆裙",
    ),
    Pattern(
        "militia",
        "民兵",
        "Jade/Min",
        "Levy",
        "羊皮",
        0,
        0.73,
        0.017,
        "羔裘外翻，赤褐厚袄；割草短镰配缠绳",
    ),
    Pattern(
        "halberdier", "长戟兵", "Jade/Ji", "Spear", "高缨", 4, 0.68, 0.045, "高缨点红，双肩皮甲；月刃外展"
    ),
    Pattern(
        "heavy_crossbowman",
        "重弩兵",
        "Jade/Nu",
        "Arbalest",
        "铁盔",
        2,
        0.745,
        0.028,
        "外翻短檐，右肩留空；弩臂端缠青绳",
    ),
    Pattern(
        "skirmisher",
        "散兵",
        "Court/Dart",
        "Skirmisher",
        "毡帽",
        1,
        0.725,
        0.09,
        "矛囊留于背侧，碗盾配弯钩雷纹",
    ),
    Pattern(
        "standard_bearer_spearman",
        "长枪掌旗兵",
        "Banner/HeraldPike",
        "HeraldPike",
        "高缨",
        3,
        0.655,
        0.074,
        "青罗垂幡，长枪独立；缨丝与旗缘错开",
    ),
    Pattern(
        "field_pioneer",
        "战垒工兵",
        "Banner/Pioneer",
        "Pioneer",
        "羊皮",
        1,
        0.765,
        0.052,
        "赤革围襟，背缚短桩；铁镐沉头",
    ),
    Pattern(
        "hospitaller_standard",
        "掌旗医官",
        "Banner/Order",
        "Order",
        "毡帽",
        0,
        0.6,
        0.103,
        "浅色长袍，单肩药囊；青白双带药幡",
    ),
    Pattern(
        "king", "大汗", "Jade/Di", "Regent", "金顶", 2, 0.485, 0.145, "乌貂卷檐，黄铜日轮；长袍压金边"
    ),
    Pattern("monk", "萨满", "Jade/Chan", "Friar", "祭冠", 0, 0.55, 0.136, "双翎青结，白毡法衣；杖环悬铃"),
    Pattern(
        "petard",
        "爆破兵",
        "Banner/Petard",
        "Petard",
        "羊皮",
        2,
        0.74,
        0.018,
        "深革护胸，紧缚双袖；双手提起铜箍火桶",
    ),
]
catalog = {p.master.split("/")[1]: p for p in line}
here = Path(__file__).resolve().parent
concepts = here.parents[4] / "concepts" / "form-khan"
