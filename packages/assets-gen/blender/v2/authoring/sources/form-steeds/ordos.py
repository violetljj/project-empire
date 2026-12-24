"""The Ten Riders • identity, palette and model brief. No roster aliases."""

import os
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
HOME = HERE.parents[6]
ART = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Steeds"
DESIGN = HERE.parents[4] / "concepts" / HERE.name


class Order(NamedTuple):
    code: str
    title: str
    role: str
    tool: str
    mount: str
    helm: str
    grade: int
    emblem: str
    note: str

    @property
    def asset(self):
        return "v2_" + self.role + "_steppe_nomad"


HERD = [
    Order(
        "Falcon",
        "怯薛弓骑",
        "steppe_mangudai",
        "bow",
        "ink",
        "plume",
        3,
        "苍鹰",
        "貂领黑翎铁冠 · 银角反曲弓 · 翼甲和重鞯",
    ),
    Order(
        "Lark",
        "游牧弓骑",
        "nomad_horse_archer",
        "bow",
        "dun",
        "felt",
        0,
        "云雀",
        "白毡翻边 · 斜襟羊皮长袍 · 鞍后驮囊",
    ),
    Order(
        "Gobi",
        "骆驼骑兵",
        "camel_rider",
        "spear",
        "camel",
        "veil",
        1,
        "沙海",
        "缠巾遮面 · 双峰鞍架 · 成对革囊与铃饰",
    ),
    Order(
        "Thunder",
        "火铳龙骑",
        "carbine_dragoon",
        "gun",
        "grey",
        "fur",
        2,
        "霹雳",
        "赤顶皮帽 · 铜舌短铳 · 胸挂药筒与撞针盒",
    ),
    Order(
        "Kite",
        "弓骑兵",
        "cavalry_archer",
        "bow",
        "roan",
        "cone",
        1,
        "红鸢",
        "薄铁锥帽 · 束口护臂 · 鞍侧桦皮箭箙",
    ),
    Order(
        "Wolf",
        "骠骑兵",
        "hussar_raider",
        "sabre",
        "sorrel",
        "fur",
        2,
        "苍狼",
        "毛领绣袍 · 新月弯刀 · 长飘尾与狼牙挑角",
    ),
    Order(
        "Iron",
        "骑士",
        "knight",
        "spear",
        "bay",
        "guard",
        3,
        "黑铁",
        "覆颊重盔 · 三棱枪 · 马额、肩、胯分甲",
    ),
    Order(
        "Swift",
        "斥候骑兵",
        "scout_cavalry",
        "sabre",
        "cream",
        "cap",
        0,
        "疾风",
        "便帽短褂 · 轻型马刀 · 牛角号与卷毡",
    ),
    Order(
        "Eagle",
        "重骑掌旗兵",
        "standard_bearer_heavy_cavalry",
        "banner",
        "seal",
        "plume",
        3,
        "金雕",
        "甲衣叠片 · 牙边苍穹大纛 · 双角牌鞯",
    ),
    Order(
        "Swallow",
        "轻骑掌旗兵",
        "standard_bearer_light_cavalry",
        "banner",
        "pale",
        "felt",
        1,
        "飞燕",
        "羊毡高冠 · 分尾小旗 · 叶形绣鞯",
    ),
]
COATS = {
    "ink": "282832",
    "dun": "b98249",
    "camel": "ac7649",
    "grey": "99928c",
    "roan": "8d4a32",
    "sorrel": "7b3721",
    "bay": "48271f",
    "cream": "d7b783",
    "seal": "372529",
    "pale": "b1ad9d",
}
