"""Twelve briefs for the Crescent merchants. Run this file before Blender."""

import json
import os
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
AT = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Crescent"
CONCEPTS = HERE.parents[4] / "concepts" / HERE.name


class Brief(NamedTuple):
    code: str
    role: str
    title: str
    node: str
    tool: str
    helm: str
    grade: int
    color: str
    emblem: str
    note: str
    base: str = ""
    mount: str = "-"

    @property
    def asset(self):
        return f"v2_{self.role}_desert_oasis"

    @property
    def mounted(self):
        return self.node == "Knight"


DRAFTS = [
    Brief(
        "Hilal",
        "imperial_camel",
        "沙海重驼兵",
        "Knight",
        "sabre",
        "spire",
        3,
        "#244b8b",
        "星垣",
        "戴巾尖盔 · 金札甲与钴蓝披风 · 坠穗驼胸甲",
        "",
        "camel",
    ),
    Brief(
        "Naqa",
        "camel_rider",
        "轻装骆驼骑兵",
        "Knight",
        "sabre",
        "trail",
        1,
        "#2b7676",
        "流沙",
        "风巾斜披 · 轻弯刀 · 驼毛横织鞍褥与陶水壶",
        "",
        "camel",
    ),
    Brief(
        "Rumh",
        "spearman",
        "长枪兵",
        "Spear",
        "spear",
        "nose",
        2,
        "#986337",
        "棘叶",
        "窄鼻盔与靛蓝裹巾 · 劈衩护摆 · 铜套柳叶矛",
        "Dory",
    ),
    Brief(
        "Qaws",
        "archer",
        "弓箭手",
        "Archer",
        "bow",
        "leaf",
        1,
        "#906234",
        "白隼",
        "低帽压发 · 斜肩木箙与缠腕 · 骨角反曲弓",
        "Toxon",
    ),
    Brief(
        "Turs",
        "shield_swordsman",
        "重盾剑士",
        "Warden",
        "blade",
        "spire",
        3,
        "#29676b",
        "门庭",
        "缠巾钢盔 · 青铜八角星大盾 · 宽刃直剑",
        "Skouton",
    ),
    Brief(
        "Suq",
        "militia",
        "民兵",
        "Levy",
        "knife",
        "knot",
        0,
        "#a46541",
        "集市",
        "侧结短巾 · 工匠交领皮背心 · 手盾与短剑",
        "Chora",
    ),
    Brief(
        "Qand",
        "heavy_crossbowman",
        "重甲劲弩手",
        "Arbalest",
        "crossbow",
        "dome",
        3,
        "#6a4440",
        "铜轮",
        "低顶铆盔 · 分片护袖 · 黑檀弩机与脚踏环",
        "Cheira",
    ),
    Brief(
        "Harba",
        "skirmisher",
        "投矛手",
        "Skirmisher",
        "dart",
        "veil",
        1,
        "#9d5032",
        "雨燕",
        "赭色束巾 · 抛矛与备矛 · 青革小圆盾",
        "Akontion",
    ),
    Brief(
        "Rih",
        "scout_cavalry",
        "斥候骑兵",
        "Knight",
        "sabre",
        "veil",
        0,
        "#883e34",
        "西风",
        "高束面纱 · 铜护手快刀 · 赤褐马与马鞍卷毯",
        "",
        "roan",
    ),
    Brief(
        "Shifa",
        "hospitaller_standard",
        "掌旗医官",
        "Order",
        "flag",
        "leaf",
        0,
        "#317777",
        "甘泉",
        "青纱肩衣 · 医旗月纹 · 随身手提药罐",
        "Yao",
    ),
    Brief(
        "Malik",
        "king",
        "国王",
        "Regent",
        "orb",
        "royal",
        2,
        "#53284e",
        "紫夜",
        "宝石缠冠 · 长披风与金线翻领 · 月顶王杖",
    ),
    Brief(
        "Najm",
        "monk",
        "僧侣",
        "Friar",
        "staff",
        "scholar",
        0,
        "#45746a",
        "夜航",
        "素布高缠巾 · 曙色长袍 · 镂花杖与念珠",
    ),
]
TABLE = {r.code: r for r in DRAFTS}


def document():
    import caravan_draft

    AT.mkdir(exist_ok=True, parents=True)
    CONCEPTS.mkdir(exist_ok=True, parents=True)
    roster = []
    for index, r in enumerate(DRAFTS, 1):
        name = r.code + "Design.svg"
        svg = caravan_draft.draw(index, r)
        (CONCEPTS / name).write_text(svg, encoding="utf8", newline="\n")
        (AT / name).write_bytes((CONCEPTS / name).read_bytes())
        roster.append(
            {
                "key": r.asset,
                "tag": r.code,
                "cn": r.title,
                "draft": (AT / name).as_posix(),
                "pic": (AT / (r.code + "Front.png")).as_posix(),
                "model": (AT / (r.code + ".blend")).as_posix(),
            }
        )
    (AT / "Roster.json").write_text(
        json.dumps(roster, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    document()
