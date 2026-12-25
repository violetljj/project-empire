"""Design briefs, before garment fitting. By default write to F:/Atelier/Porphyry."""

import json
import os
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
AT = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Porphyry"
CONCEPTS = HERE.parents[4] / "concepts" / HERE.name


class Taxis(NamedTuple):
    code: str
    role: str
    title: str
    tool: str
    mount: str
    helm: str
    grade: int
    emblem: str
    note: str
    color: str

    @property
    def asset(self):
        return "v2_" + self.role + "_byzantine_med"

    @property
    def mounted(self):
        return self.mount != "-"

    @property
    def node(self):
        return "Knight" if self.mounted else self.mountrole

    @property
    def mountrole(self):
        return {
            "Doma": "Pioneer",
            "Siphon": "Gunner",
            "Ambrosia": "Order",
            "Basileus": "Regent",
            "Stavros": "Friar",
            "Porta": "Pavise",
            "Krater": "Petard",
        }[self.code]


REGIMENT = [
    Taxis(
        "Brontes",
        "carbine_dragoon",
        "火铳龙骑",
        "gun",
        "grey",
        "kettle",
        2,
        "雷云",
        "盘檐铁盔 · 黄铜火铳与弹药带 · 烟灰战马",
        "#6e353d",
    ),
    Taxis(
        "Toxotes",
        "cavalry_archer",
        "弓骑兵",
        "bow",
        "roan",
        "soft",
        1,
        "南风",
        "红顶软帽 · 胶角反曲弓 · 鞍后斜箙",
        "#267576",
    ),
    Taxis(
        "Aetos",
        "hussar_raider",
        "骠骑兵",
        "sabre",
        "ink",
        "eagle",
        2,
        "鹰羽",
        "鹰翎骠盔 · 银刃长弯刀 · 青黑马与朱披风",
        "#8b293c",
    ),
    Taxis(
        "Tagma",
        "knight",
        "骑士",
        "spear",
        "bay",
        "vault",
        3,
        "禁军",
        "双绺马鬃盔 · 镀金马面 · 凤尾长枪",
        "#532747",
    ),
    Taxis(
        "Vigla",
        "scout_cavalry",
        "斥候骑兵",
        "sabre",
        "cream",
        "coil",
        0,
        "拂晓",
        "卷边短帽 · 角柄短刀 · 腰号与卷毯",
        "#ad6440",
    ),
    Taxis(
        "Dromas",
        "camel_rider",
        "骆驼骑兵",
        "spear",
        "camel",
        "linen",
        1,
        "沙舟",
        "麻巾护面 · 单峰鞍桥 · 皮水囊与流苏驼毡",
        "#756449",
    ),
    Taxis(
        "Doma",
        "field_pioneer",
        "战垒工兵",
        "axe",
        "-",
        "felt",
        0,
        "营造",
        "窄毡帽 · 阔背木斧 · 皮革围腰与木桩架",
        "#956235",
    ),
    Taxis(
        "Siphon",
        "hand_cannoneer",
        "火铳手",
        "tube",
        "-",
        "kettle",
        2,
        "火种",
        "铁帽鳞颈 · 黑铁长铳 · 三段铜箍与引线",
        "#853437",
    ),
    Taxis(
        "Ambrosia",
        "hospitaller_standard",
        "掌旗医官",
        "flag",
        "-",
        "linen",
        0,
        "济世",
        "白巾金额 · 绛边圣旗 · 皮质医囊与绑带",
        "#dfceac",
    ),
    Taxis(
        "Basileus",
        "king",
        "国王",
        "orb",
        "-",
        "crown",
        0,
        "紫室",
        "珠帘穹冠 · 金绣领带 · 权杖与帝王紫长袍",
        "#582547",
    ),
    Taxis(
        "Stavros",
        "monk",
        "僧侣",
        "staff",
        "-",
        "black",
        0,
        "圣山",
        "黑冠垂纱 · 象牙十字杖 · 深褐法衣饰金带",
        "#473335",
    ),
    Taxis(
        "Porta",
        "pavise_warden",
        "塔盾卫士",
        "shield",
        "-",
        "vault",
        3,
        "城门",
        "拱顶鼻盔 · 金钉塔盾 · 八棱铁锤与护肩",
        "#67384a",
    ),
    Taxis(
        "Krater",
        "petard",
        "爆破兵",
        "cask",
        "-",
        "coil",
        1,
        "陶瓮",
        "皮盔缠带 · 铜箍雷桶 · 防焰皮褂与厚手套",
        "#9b492c",
    ),
]
TABLE = {r.code: r for r in REGIMENT}


def document():
    AT.mkdir(exist_ok=True, parents=True)
    CONCEPTS.mkdir(exist_ok=True, parents=True)
    from mosaic import sheet

    roster = []
    for index, r in enumerate(REGIMENT, 1):
        name = r.code + "Design.svg"
        svg = sheet(r, index)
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
        json.dumps(roster, ensure_ascii=False, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    document()
