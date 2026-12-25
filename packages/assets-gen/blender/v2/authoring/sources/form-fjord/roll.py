"""Fjord: the shore muster. Plot the illustrated rolls first, then fit in Blender."""

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

here = Path(__file__).resolve().parent
out = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Fjord"
concepts = here.parents[4] / "concepts" / "form-fjord"
# Game ID stem, local caption, rig, head, ground, silhouette and hand brief.
kits = {
    "Ulf": (
        "frost_berserker",
        "霜狼狂战士",
        "Spear",
        "wolf",
        "hide",
        "赤发战辫 · 单侧狼裘 · 阔须斧",
        "前手收短，刃走陡弧",
    ),
    "Skald": (
        "saga_champion",
        "战歌领主",
        "Spear",
        "gilt",
        "mail",
        "金眉盔 · 白狐肩帔 · 长柄战斧",
        "高执长柄，先压肩再劈下",
    ),
    "Ash": (
        "spearman",
        "长枪兵",
        "Spear",
        "nasal",
        "quilt",
        "护鼻盔 · 绗缝短甲 · 黑木叶枪",
        "托杆前送，枪穗不挡视线",
    ),
    "Pine": (
        "archer",
        "弓箭手",
        "Archer",
        "fold",
        "green",
        "折边帽 · 肩带箭箙 · 白木长弓",
        "侧身开弓，弓弦避开发梢",
    ),
    "Rim": (
        "shield_swordsman",
        "重盾剑士",
        "Warden",
        "mask",
        "mail",
        "镜盔 · 牛皮包边圆盾 · 短格剑",
        "左手握盾心，右手横斩",
    ),
    "Keel": (
        "militia",
        "民兵",
        "Levy",
        "bare",
        "clay",
        "短发 · 船钉皮围腰 · 直背刀",
        "低位持刃，手腕沿刀背",
    ),
    "Hook": (
        "halberdier",
        "长戟兵",
        "Spear",
        "crest",
        "mail",
        "筒盔 · 绕身铁札 · 鸟喙钩戟",
        "前手导向，刃先于钩落",
    ),
    "Rook": (
        "heavy_crossbowman",
        "重弩兵",
        "Arbalest",
        "rim",
        "hide",
        "宽檐盔 · 肩革 · 绞盘弩",
        "左手托机，弩臂留净空",
    ),
    "Spray": (
        "skirmisher",
        "散兵",
        "Skirmisher",
        "band",
        "green",
        "蓝绳巾 · 木圆盾 · 羽尾投枪",
        "亮出投掷肩，圆盾靠外",
    ),
    "Adze": (
        "field_pioneer",
        "战垒工兵",
        "Pioneer",
        "dock",
        "quilt",
        "海员软帽 · 皮风挡 · 双头鹤嘴",
        "错手持柄，斧口朝前",
    ),
    "Gull": (
        "hospitaller_standard",
        "掌旗医官",
        "Order",
        "linen",
        "cream",
        "白色头巾 · 药囊 · 燕尾信旗",
        "主手稳旗，左手托药匣",
    ),
    "Jarl": (
        "king",
        "国王",
        "Regent",
        "crown",
        "green",
        "船首王冠 · 雪裘 · 渡鸦权杖",
        "杖垂直，肩披落于肘后",
    ),
    "Rune": (
        "monk",
        "僧侣",
        "Friar",
        "hood",
        "clay",
        "靛灰风帽 · 结绳 · 日轮祷杖",
        "经珠随步摆动，手指不穿环",
    ),
    "Tar": (
        "petard",
        "爆破兵",
        "Petard",
        "wrap",
        "hide",
        "熏黑面罩 · 叠皮 · 缚绳雷桶",
        "双手负桶，桶腹让开膝盖",
    ),
}


driver = "fjord.py"
review = ("Ulf", "Skald", "Ash", "Pine", "Rim", "Keel", "Hook", "Rook")


def uid(k):
    return "v2_" + kits[k][0] + "_nordic_viking"


def roster():
    return [
        {
            "key": uid(k),
            "tag": k,
            "cn": spec[1],
            "draft": (concepts / (k + ".svg")).as_posix(),
            "pic": (out / (k + "Front.png")).as_posix(),
            "model": (out / (k + ".blend")).as_posix(),
        }
        for k, spec in kits.items()
    ]


if __name__ == "__main__":
    from design import draw

    out.mkdir(exist_ok=True, parents=True)
    concepts.mkdir(exist_ok=True, parents=True)
    for i, (k, s) in enumerate(kits.items()):
        svg = draw(k, s, i)
        ET.fromstring(svg)
        (concepts / (k + ".svg")).write_text(svg, encoding="utf8")
    (out / "Roster.json").write_text(json.dumps(roster(), ensure_ascii=False, indent=2), encoding="utf8")
