"""The Eight Roads. Workshop cards and dye book. Run with Python before cutting cloth."""

from pathlib import Path
from typing import NamedTuple


class Pattern(NamedTuple):
    realm: str
    title: str
    hat: str
    coat: str
    footwear: str
    cloth: str
    lining: str
    edging: str
    hair: str
    skin: str
    veteran: float
    length: float


# sRGB dye swatches. The blue is a placeholder for the army colour at runtime.
BOOK = {
    "byzantine_med": Pattern(
        "紫宸",
        "陶窑匠",
        "茜红软毡帽",
        "肩盘与双绣襕",
        "翻口短靴",
        "D9BB8D",
        "873A3A",
        "D89B4D",
        "34251E",
        "B77954",
        0.47,
        0.734,
    ),
    "desert_oasis": Pattern(
        "新月",
        "引水人",
        "缠头与护颈",
        "沙色对襟袍",
        "绑带长筒",
        "E4D3AA",
        "326465",
        "B9863C",
        "392C26",
        "A36141",
        0.62,
        0.695,
    ),
    "east_asia": Pattern(
        "玄曜",
        "稻农",
        "竹篾斗笠",
        "交领窄袖褐",
        "青布行缠",
        "B69667",
        "405657",
        "D2AE68",
        "282322",
        "C5895F",
        0.23,
        0.769,
    ),
    "ironforge_guild": Pattern(
        "赤铁",
        "铜匠",
        "卷边皮帽",
        "护胸皮围裙",
        "铆钉靴",
        "A89676",
        "713F27",
        "C78343",
        "604432",
        "BC8161",
        0.68,
        0.796,
    ),
    "meso_sun": Pattern(
        "曦阳",
        "织席人",
        "束发与玉珠",
        "方领织锦衫",
        "织带短护胫",
        "F2D29B",
        "A14327",
        "2A9188",
        "251B1A",
        "9B583E",
        0.15,
        0.821,
    ),
    "nordic_viking": Pattern(
        "霜狼",
        "伐枝人",
        "风帽与辫须",
        "羊毛披肩",
        "毛边猎靴",
        "85755F",
        "744740",
        "DCCAAA",
        "B5753C",
        "D49777",
        0.55,
        0.746,
    ),
    "steppe_nomad": Pattern(
        "苍穹",
        "牧人",
        "毡冠皮卷边",
        "斜襟束带袍",
        "弯尖马靴",
        "598581",
        "743D30",
        "E8D5B1",
        "372719",
        "B77853",
        0.36,
        0.721,
    ),
    "west_europe": Pattern(
        "圣盾",
        "庄园佃户",
        "浅沿草帽",
        "系绳亚麻衫",
        "软皮绑腿",
        "DABD8B",
        "594333",
        "C38945",
        "815334",
        "C98562",
        0.32,
        0.792,
    ),
}
TEAM = "335890"


def sheet(key):
    c = BOOK[key]
    i = list(BOOK).index(key)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="960" viewBox="0 0 840 960">',
        '<rect width="840" height="960" fill="#f1ebdf"/><g font-family="Microsoft YaHei, sans-serif" fill="#1c3243">',
        '<path d="M40 104H800M40 880H800M436 138V851" stroke="#b1a489"/>',
        f'<text x="43" y="69" font-size="36">{c.realm}　 /　{c.title}</text>',
        f'<text x="565" y="63" font-size="17" letter-spacing="3">ROADS　／　0{i + 1}</text>',
        '<text x="43" y="922" font-size="15" letter-spacing="2">FORM Ⅱ　 ·　 WORKWEAR　 / 　COSTUME STUDY</text>',
        '<text x="670" y="922" font-size="14">村民　·　剪裁稿</text>',
    ]

    def path(d, f, edge="49382F", w=2):
        svg.append(
            f'<path d="{d}" fill="{("#" + f) if f else "none"}" stroke="#{edge}" stroke-width="{w}" stroke-linejoin="round"/>'
        )

    def dot(x, y, r, color):
        svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#{color}"/>')

    for j, (item, desc) in enumerate(
        zip(("头 饰", "剪 裁", "鞋 履", "工 具"), (c.hat, c.coat, c.footwear, "斧　木槌　双尖镐"))
    ):
        h = 187 + 109 * j
        svg.append(
            f'<text x="485" y="{h}" font-size="15" fill="#9b6334">0{j + 1}　{item}</text><text x="485" y="{h + 43}" font-size="29">{desc}</text>'
        )
    for j, col in enumerate([c.cloth, c.lining, c.edging, c.hair, TEAM]):
        dot(505 + j * 53, 810, 21, col)
    for x in [536, 615, 703]:
        path(f"M{x} 740l2 -126 10 -3 1 127Z", "935834")
    path("M529 602l45 2 6 30 -20 -2 -31 -10Z", "65747C")
    path("M593 598h55v29h-55Z", "87502B")
    path("M662 633Q701 575 756 629Q701 608 662 633Z", "73858D")
    svg.append('<g transform="translate(232 815) scale(3.55 -3.55)">')

    def shape(d, fill, stroke="453636", width=0.49):
        path(d, fill, stroke, width)

    h = c.length * 100
    for sign in [-1, 1]:
        svg.append(f'<g transform="scale({sign} 1)">')
        shape("M2 89L19 95Q27 75 21 48L18 12 7 12 5 46Z", c.lining if i != 3 else "474137")
        top = [32, 39, 40, 32, 24, 36, 42, 35][i]
        shape(f"M5 {top}L21 {top + 1}L19 10Q31 4 28 0H7Z", "614332")
        shape(f"M4 {top + 2}L22 {top + 3}L22 {top - 3}L5 {top - 4}Z", c.edging)
        for y in [14, 20, 26]:
            if y < top - 2:
                shape(f"M7 {y}L19 {y + 2}", None, "B5936D", 1.35)
        shape("M21 143L29 132 33 110 35 87 37 76Q37 70 31 74L28 84 26 98 15 127Z", c.skin)
        shape("M13 149Q25 151 28 140L33 114 19 110 12 127Z", c.cloth)
        shape("M19 114L34 117 35 109 18 106Z", TEAM)
        svg.append("</g>")
    shape(f"M-7 151L-22 146 -16 103 -24 {h} Q0 {h - 4} 24 {h + 2}L16 104 22 146 7 151Z", c.cloth)
    for x in [-11, -5, 4, 12]:
        shape(f"M{x} 127L{x * 0.75} 100 {x * 1.65} {h + 3}", None, c.lining, 0.65)
    shape(f"M-24 {h + 4}Q-1 {h + 1} 24 {h + 6}", None, c.edging, 2.1)
    if i == 0:
        for s in [-1, 1]:
            shape(f"M{s * 12} 146L{s * 10} 103", None, c.lining, 4)
            dot(s * 17, 141, 5, c.lining)
            dot(s * 17, 141, 2.5, c.edging)
    if i in [1, 2, 6]:
        shape(
            "M-10 149L11 128M9 149L-16 111" if i != 1 else "M-8 149L0 140 0 105M8 149L0 140",
            None,
            c.lining,
            5,
        )
    if i == 3:
        shape("M-9 142L-13 121 13 121 9 142", None, c.lining, 3)
        shape("M-14 132L14 132 17 106 18 70 -18 68 -17 104Z", c.lining)
        shape("M-12 96L12 96V83H-12Z", "9D5436")
    if i == 4:
        shape("M-14 146V130H14V146", None, c.edging, 5)
    if i == 5:
        shape("M-8 150Q-25 150 -29 131L-6 125 8 121 29 134 17 146 8 150Z", c.edging)
    if i == 7:
        shape("M-4 145L4 141 -4 137 4 133 -3 129", None, c.lining, 1.7)
    shape("M-19 108L19 105 20 95 -19 98Z", TEAM)
    shape("M-17 104L18 101", None, c.edging, 1.5)
    shape("M-9 161L-7 153V148Q0 143 7 148V154L10 163 9 172 -8 172Z", c.skin)
    shape("M-9 160Q-16 178 0 178Q14 177 10 159L7 168 -2 166 -7 168Z", c.hair)
    if i in [0, 1, 3, 5, 6]:
        shape("M-9 161L-4 156 0 157 5 155 9 161 7 151 0 146 -8 152Z", c.hair)
        if i == 5:
            shape("M-2 150L0 134 3 150Z", c.hair)
    for x in (-4, 4):
        dot(x, 162, 0.88, "251817")
    hat = [
        "M-10 167Q-19 179 -6 180Q10 184 12 171L9 167Z",
        "M-12 167Q-16 184 0 182Q16 182 12 166L6 166Z",
        "M-21 166L0 184 23 166Z",
        "M-11 167L-8 178Q1 181 9 176L11 167Z",
        "M-5 175Q-13 190 0 189Q11 188 4 175Z",
        "M-13 149L-13 175Q0 191 14 173L14 147 8 153 8 168 -8 168 -8 152Z",
        "M-12 166Q-10 179 0 185Q9 180 12 166Z",
        "M-19 166L-11 170 -8 178 9 178 12 170 20 166Z",
    ][i]
    shape(hat, [c.lining, c.cloth, c.edging, c.lining, c.hair, c.lining, c.edging, c.edging][i])
    if i in [0, 1, 3, 4, 6]:
        shape("M-11 167L11 169", None, TEAM if i in [0, 1, 4] else c.lining, 4)
    if i == 1:
        shape("M-11 171L10 177", None, "BEA77D", 2)
    if i == 7:
        shape("M-11 172H11", None, TEAM, 3)
    svg.append("</g></g></svg>")
    return "\n".join(svg)


if __name__ == "__main__":
    dest = Path(__file__).resolve().parents[5] / "concepts" / "form-civic"
    dest.mkdir(exist_ok=True, parents=True)
    for name in BOOK:
        (dest / (name + ".svg")).write_text(sheet(name), encoding="utf8")
