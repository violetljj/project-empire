"""Purple / Themes — equipment drawings before V2 fitting. Run directly with Python 3."""

import os
from pathlib import Path

atelier = Path(os.environ.get("EMPIRE_ATELIER", "F:/Atelier")) / "Purple"
source = Path(__file__).resolve().parent
# File, registry stem, Chinese callout, kit, steel, wool, crown height, hair.
themes = {
    "Klibanos": (
        "cataphract",
        "甲骑具装",
        "四重护胸 · 斜披马铠 · 重骑枪",
        "#a6987b",
        "#762f49",
        74,
        True,
    ),
    "Dory": (
        "spearman",
        "长枪兵",
        "半覆鳞肩 · 八瓣盔 · 梭叶枪",
        "#788489",
        "#4a5476",
        57,
        True,
    ),
    "Toxon": (
        "archer",
        "弓箭手",
        "软帽 · 织锦缝衣 · 角弓",
        "#8f5836",
        "#865164",
        33,
        False,
    ),
    "Skouton": (
        "shield_swordsman",
        "重盾剑士",
        "圆盾镀带 · 沉肩鳞 · 双刃剑",
        "#b5a084",
        "#674364",
        59,
        True,
    ),
    "Chora": (
        "militia",
        "民兵",
        "窄毡帽 · 亚麻短衫 · 单手剑",
        "#997452",
        "#a47852",
        29,
        False,
    ),
    "Pelekys": (
        "halberdier",
        "长戟兵",
        "高脊盔 · 长衩垂甲 · 月牙戟",
        "#777881",
        "#723e55",
        72,
        True,
    ),
    "Cheira": (
        "heavy_crossbowman",
        "重弩兵",
        "卷边铁帽 · 护肩 · 角骨重弩",
        "#755847",
        "#664451",
        44,
        False,
    ),
    "Akontion": (
        "skirmisher",
        "散兵",
        "圆软帽 · 投矛 · 小皮盾",
        "#926342",
        "#685048",
        32,
        False,
    ),
}


def unit(k):
    return "v2_" + themes[k][0] + "_byzantine_med"


def plate(k, index):
    _, name, note, steel, woven, height, crest = themes[k]
    equip = {
        "Toxon": '<path d="M144 192Q91 241 119 362Q89 484 146 586" stroke="#774125" fill="none" stroke-width="9"/><path d="M144 192L146 586" stroke="#5a3a27"/>',
        "Cheira": '<path d="M124 195L113 500" stroke="#552615" stroke-width="20"/><path d="M23 282Q118 216 222 282" stroke-width="12" fill="none"/><path d="M24 282L119 392L222 282" fill="none"/>',
        "Pelekys": '<path d="M118 66V688" stroke="#57311c" stroke-width="11"/><path d="M118 32L110 108L75 129Q49 116 50 107Q28 154 57 189Q67 144 117 168L142 169L171 118L124 121Z" fill="url(#s)"/>',
        "Skouton": '<path d="M119 112L106 164V335H77V344H110V410H127V344H163V335H131V161Z" fill="url(#s)"/>',
        "Chora": '<path d="M134 185L118 205L105 347L78 346V355L106 357L102 407L114 411L124 354H151V346H124Z" fill="url(#s)"/>',
    }.get(
        k,
        '<path d="M118 68V688" stroke="#753d22" stroke-width="10"/><path d="M118 15L103 70L118 94L132 70Z" fill="url(#s)"/><path d="M113 90V133H125V90Z" fill="#ad8242"/>',
    )
    sides = ""
    for d in [-1, 1]:
        sides += f"""<g transform="translate(282,0) scale({d},1)">
        <path d="M9 390L17 544L67 541L79 388Z" fill="#453a39"/>
        <path d="M17 514L23 666Q13 675 24 689H104Q105 666 66 652L72 514Z" fill="#653b2d"/>
        <path d="M20 522H69M24 545H68M25 633H68" stroke="#c38d49" stroke-width="6"/>
        <path d="M55 232Q112 214 120 318L140 365L106 385L70 324Z" fill="{woven}"/>
        <path d="M94 310L126 307L146 361L113 371Z" fill="url(#s)"/>
        <path d="M46 208Q117 191 125 268L77 281Z" fill="url(#scale)"/>
        <path d="M70 264L121 254" stroke="#f1c371" stroke-width="6"/>
        </g>"""
    shield = ""
    if k in ["Skouton", "Akontion"]:
        radius = 117 if k == "Skouton" else 75
        shield = f"""<g transform="translate(401 370) scale({radius / 100})"><circle r="100" fill="#395579" stroke="#e1b569" stroke-width="9"/>
        <circle r="81" fill="none" stroke="#d4a15c" stroke-width="5"/>
        <path d="M-93 0H93M0 -93V93" stroke="#9e3d48" stroke-width="24"/>
        <circle r="30" fill="url(#s)" stroke="#e4bb6e" stroke-width="8"/></g>"""
    armor = "url(#scale)" if crest else "url(#linen)"
    plume = (
        '<path d="M280 86Q231 30 317 16Q376 8 392 68Q342 26 292 86" fill="#82334d"/>'
        if k in ["Klibanos", "Pelekys"]
        else ""
    )
    skirt = (
        "".join(
            f'<path d="M{215 + i * 17} 357l{-22 + i * 6} 90h18l{19 - i * 6} -90" fill="{steel}" stroke="#744330"/>'
            for i in range(8)
        )
        if crest
        else ""
    )
    horse = ""
    if k == "Klibanos":
        horse = """<g transform="translate(559,489) scale(0.76)"><path d="M89 49L50 123L20 111L56 21L103 14L172 73L296 79Q387 66 361 161L332 244H306L304 177L201 159L162 254H128L133 152Z" fill="#403330"/>
        <path d="M109 16L182 72L303 82Q391 53 361 187L230 174L144 192L85 115L68 99Z" fill="url(#scale)"/>
        <path d="M221 73L271 79L308 195L236 192Z" fill="#365a84" stroke="#edbc70" stroke-width="5"/>
        <path d="M47 18L87 18L45 96L19 88Z" fill="url(#s)"/></g>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 770" width="920" height="770">
    <defs><linearGradient id="s"><stop stop-color="#493936"/><stop offset=".46" stop-color="#fff2c9"/><stop offset="1" stop-color="{steel}"/></linearGradient>
    <pattern id="scale" width="16" height="12" patternUnits="userSpaceOnUse"><rect width="16" height="12" fill="#413531"/><path d="M1 0V5Q8 17 15 5V0" fill="{steel}" stroke="#efd49d" stroke-width="1.3"/></pattern>
    <pattern id="linen" width="12" height="18" patternUnits="userSpaceOnUse"><rect width="12" height="18" fill="{steel}"/><path d="M0 9L6 18L12 9L6 0Z" fill="none" stroke="#573628"/></pattern></defs>
    <rect width="920" height="770" fill="#f1e8d5"/><path d="M526 38V731M35 710H490M552 289H883" stroke="#b4996f"/>
    <g stroke="#392839" stroke-width="1.9" stroke-linejoin="round">{sides}
    <path d="M222 218L338 213L376 312L353 357L384 470L180 470L206 356L184 279Z" fill="{woven}"/>
    <path d="M203 227Q273 183 361 227L350 350L211 350Z" fill="{armor}"/>
    <path d="M213 217L278 293L347 215L326 213L280 251L235 208Z" fill="#305075" stroke="#dca55e" stroke-width="4"/>
    <path d="M214 231L337 339" stroke="#74402c" stroke-width="14"/>
    <path d="M188 449L378 449L384 467H181Z" fill="#365a84" stroke="#ebb658" stroke-width="4"/>
    {skirt}<path d="M201 337H354V365H201Z" fill="#542e27"/><rect x="259" y="335" width="39" height="34" rx="8" fill="#c09458"/><path d="M271 340l9 10-9 10M288 340l-9 10 9 10" stroke="#814535" fill="none" stroke-width="4"/>
    <path d="M237 121L331 119L342 203L293 224L219 208Z" fill="{armor}"/>
    <path d="M251 118Q230 188 284 198Q315 185 313 127Z" fill="#bd815d"/>
    <path d="M254 152L269 154M293 153L304 152M282 156L276 169L283 170M270 181H292" fill="none"/>
    {plume}<path d="M232 138Q226 {144 - height} 280 {131 - height}Q340 {142 - height} 330 137Z" fill="{"url(#s)" if crest or k == "Cheira" else woven}"/>
    <path d="M278 {132 - height}Q254 {148 - height} 251 131M282 {132 - height}Q306 {148 - height} 311 131M281 {134 - height}V130" fill="none" stroke="#b37f39" stroke-width="4"/>
    <path d="M233 131H331" stroke="#c89446" stroke-width="9"/>
    <path d="M113 355Q91 372 119 387L184 360L173 334Z" fill="#582e1a"/><path d="M393 365L404 389L411 407L418 406L422 417L431 415L432 390L425 358Z" fill="#784839"/><path d="M417 409L414 390M428 411L423 388" stroke="#4b291f" stroke-width="3"/>{equip}<path d="M124 355Q90 362 118 382L137 379V359Z" fill="#784839"/><path d="M112 362L130 361M110 369L133 368M112 376L131 375" stroke="#3e2725" stroke-width="2"/>
    <g fill="#efc462"><circle cx="280" cy="277" r="14"/><circle cx="280" cy="277" r="9" fill="#9c3744"/><path d="M276 270L283 270V284H276Z" fill="#f3de9d"/></g>
    {shield}{horse}</g>
    <g font-family="Microsoft YaHei, sans-serif" fill="#4b293e">
    <text x="566" y="91" font-size="22">紫 宸 拜 占 庭　 /　 0{index}</text>
    <text x="565" y="172" font-size="51" font-weight="bold">{name}</text>
    <text x="567" y="222" font-family="Georgia" font-size="26" letter-spacing="4">{k.upper()}</text>
    <text x="568" y="339" font-size="19">{note}</text>
    <text x="568" y="400" font-size="15" letter-spacing="4">CHROMA　/　THEMES</text>
    <text x="35" y="743" font-size="17" letter-spacing="2">V2　 /　 装具分解　·　正面设色</text></g>
    {"".join(f'<rect x="{568 + 60 * i}" y="417" width="55" height="40" fill="{co}"/>' for i, co in enumerate([steel, woven, "#dca55e", "#365a84", "#392839"]))}</svg>"""


if __name__ == "__main__":
    repo = source.parents[4] / "concepts/form-purple"
    for root in [repo, atelier]:
        root.mkdir(exist_ok=True, parents=True)
        for i, role in enumerate(themes, start=1):
            (root / (role + "Design.svg")).write_text(plate(role, i), encoding="utf8")
