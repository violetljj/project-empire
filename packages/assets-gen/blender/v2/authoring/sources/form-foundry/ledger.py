"""Assigned parts, keyed by foundry stamp. Generate the sketches before fitting."""

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

here = Path(__file__).resolve().parent
out = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Foundry"
concepts = here.parents[4] / "concepts" / "form-foundry"
# Role, local name, rig, helm, armor, field equipment. Stamps are not game IDs.
kits = {
    "Crucible": (
        "hand_cannoneer_guard",
        "火铳卫兵",
        "Gunner",
        "close",
        "flute",
        "全盔 · 密棱板甲 · 枪箱旗 · 铜箍重铳",
    ),
    "Spindle": ("spearman", "长枪兵", "Spear", "ridge", "brig", "长叶枪 · 短尾旗 · 半身铆甲"),
    "Tiller": ("archer", "弓箭手", "Archer", "cap", "hide", "反曲长弓 · 折沿帽 · 单侧臂鞲"),
    "Bastion": ("shield_swordsman", "重盾剑士", "Warden", "sallet", "flute", "角盾 · 阶梯护肩 · 横格剑"),
    "Wedge": ("militia", "民兵", "Levy", "wool", "quilt", "锻工帽 · 绗缝上衣 · 截尖短刃"),
    "Cleaver": ("halberdier", "长戟兵", "Spear", "comb", "flute", "斧钩戟 · 鸡冠盔 · 三片腰甲"),
    "Windlass": ("heavy_crossbowman", "重弩兵", "Arbalest", "brim", "brig", "钢臂弩 · 弩匣 · 平沿铁帽"),
    "Nettle": ("skirmisher", "散兵", "Skirmisher", "hood", "quilt", "鱼尾投矛 · 三铆皮盾 · 绕首巾"),
    "Breech": ("carbine_dragoon", "龙骑兵", "Knight", "brim", "brig", "领枪短骑铳 · 铜排药筒 · 双片鞍衣"),
    "Swift": ("hussar_raider", "翼骑兵", "Knight", "comb", "brig", "盔后鹰羽 · 弧刃马刀 · 长尾毡毯"),
    "Gable": ("knight", "骑士", "Knight", "close", "flute", "破阵枪 · 全盔 · 棱面马甲"),
    "Porter": ("scout_cavalry", "斥候骑兵", "Knight", "wool", "hide", "行囊 · 环首短刀 · 斜挎毯卷"),
    "Mallet": ("field_pioneer", "战垒工兵", "Pioneer", "cap", "hide", "木桩架 · 双刃鹤嘴锄 · 裙兜"),
    "Match": (
        "hand_cannoneer",
        "火铳手",
        "Gunner",
        "morion",
        "hide",
        "翘檐盔 · 风巾 · 肩带药筒 · 细管火绳铳",
    ),
    "Salve": (
        "hospitaller_standard",
        "掌旗医官",
        "Order",
        "white",
        "quilt",
        "白布头巾 · 药壶 · 双齿药旗",
    ),
    "Master": ("king", "国王", "Regent", "crown", "flute", "三尖冠 · 黄铜绶链 · 铸印权杖"),
    "Vigil": ("monk", "僧侣", "Friar", "cowl", "wool", "麻灰风帽 · 长袍绳结 · 典籍与杖"),
    "Bulwark": ("pavise_warden", "塔盾卫士", "Pavise", "ridge", "flute", "折面塔盾 · 铁脊盔 · 八棱锤"),
    "Kiln": ("petard", "爆破兵", "Petard", "hood", "hide", "厚皮双耳手套 · 点火雷桶 · 防火围挡"),
}


driver = "foundry.py"
review = ("Bastion", "Wedge", "Tiller", "Windlass", "Cleaver", "Spindle")


def uid(tag):
    return "v2_" + kits[tag][0] + "_ironforge_guild"


def roster():
    rows = []
    for tag, (_, cn, *_) in kits.items():
        draft = concepts / (tag + ".svg")
        rows.append(
            {
                "key": uid(tag),
                "tag": tag,
                "cn": cn,
                "draft": draft.as_posix(),
                "pic": (out / (tag + "Front.png")).as_posix(),
                "model": (out / (tag + ".blend")).as_posix(),
            }
        )
    return rows


if __name__ == "__main__":
    from plates import draw

    out.mkdir(exist_ok=True, parents=True)
    concepts.mkdir(exist_ok=True, parents=True)
    for i, tag in enumerate(kits):
        document = draw(tag, kits[tag], i)
        ET.fromstring(document)
        (concepts / (tag + ".svg")).write_text(document, encoding="utf-8")
    (out / "Roster.json").write_text(json.dumps(roster(), ensure_ascii=False, indent=2), encoding="utf-8")
