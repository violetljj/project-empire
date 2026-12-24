"""The frontier workshops: vector shape studies, before tailoring. Python patterns.py."""

import os
from pathlib import Path

CATALOG = {
    "Long": ("carbine_dragoon", "龙骑", "朱绦短铳 · 鞍后火药匣", "挑眉兜鍪", "mount"),
    "Yu": ("cavalry_archer", "羽骑", "反曲角弓 · 斜插羽箙", "毡笠", "mount"),
    "Yi": ("hussar_raider", "翼骑", "雁翎长刀 · 双旄翼旗", "凤翅兜鍪", "mount"),
    "Tan": ("scout_cavalry", "探骑", "环首短刀 · 通关行囊", "束发头巾", "mount"),
    "Gong": ("field_pioneer", "战垒工兵", "开山斧 · 负桩藤架", "蒿草笠", "foot"),
    "Yan": ("hand_cannoneer", "火铳手", "铁箍火枪 · 焰纹护衣", "披颈铁盔", "foot"),
    "Yao": ("hospitaller_standard", "掌旗医官", "日轮药幡 · 回春药函", "医巾", "foot"),
    "Ping": ("pavise_warden", "塔盾卫士", "朱门大楯 · 玄铁短兵", "鎏金钵盔", "foot"),
    "Lei": ("petard", "爆破兵", "榫卯雷桶 · 厚毡护肩", "铜额包巾", "foot"),
    "Biao": ("skirmisher", "散兵", "短标枪 · 缚藤小盾", "束髻", "foot"),
    "Li": ("ward_official", "巡坊官吏", "笏板 · 文书与巡坊印", "展脚幞头", "foot"),
}
here = Path(__file__).resolve().parent
out = Path(os.getenv("EMPIRE_ATELIER", "F:/Atelier")) / "Frontier"
concepts = here.parents[4] / "concepts" / "form-frontier"


def uid(role):
    return "v2_" + CATALOG[role][0] + "_east_asia"


def sheet(k):
    _ident, title, item, hat, kind = CATALOG[k]
    s = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="840" height="980" viewBox="0 0 840 980">
<defs><linearGradient id="lac" x2="1" y2=".2"><stop stop-color="#0e1d2a"/><stop offset=".56" stop-color="#3f5360"/>
<stop offset="1" stop-color="#192832"/></linearGradient><pattern id="plates" width="19" height="21" patternUnits="userSpaceOnUse">
<rect width="19" height="21" fill="url(#lac)" stroke="#142129"/><circle cx="9.5" cy="5" r="1.8" fill="#d5a654"/>
<path d="M3 16L7 13M16 16L12 13" stroke="#b34829" stroke-width="2"/></pattern></defs>
<rect width="840" height="980" fill="#f3eee2"/><path d="M42 115H798M42 859H798" stroke="#b1935c"/>
<circle cx="418" cy="475" r="280" fill="#eae2d2"/><g fill="#1e3543" font-family="Microsoft YaHei, sans-serif">"""
    ]

    def text(x, y, size, a):
        s.append(f'<text x="{x}" y="{y}" font-size="{size}">{a}</text>')

    def path(a, b, c="#271e19", w=3):
        s.append(f'<path d="{a}" fill="{b}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round"/>')

    def disc(x, y, r, c):
        s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#cf9a58" stroke-width="3"/>')

    red, ink, blue, metal, gold, skin, hide, light = (
        "#ae3624",
        "#1b2730",
        "#1d526e",
        "url(#lac)",
        "#cc9452",
        "#c88c66",
        "#64402c",
        "#efe0b8",
    )
    text(42, 76, 37, "玄曜皇朝   /   " + title)
    text(632, 76, 18, ("04" if kind == "foot" else "05") + "   .   " + k.upper())
    mounted = kind == "mount"
    if mounted:
        path("M655 526Q753 526 724 780L699 750L698 780L668 571Z", ink)
        for x in [225, 262, 575, 632]:
            path(f"M{x} 582l37 21 -9 103 8 88 -39 0 14-84Z", hide)
            path(f"M{x + 14} 784h25l-2 23h-41Z", ink)
        path(
            "M145 408Q181 331 230 365L340 456Q381 484 495 468Q712 421 680 600Q648 672 559 623Q432 654 296 649Q173 682 191 491L148 503Q85 544 73 496Z",
            hide,
        )
        path("M171 382Q154 310 179 351L200 366Q266 321 328 441L287 443Z", ink)
        path("M102 451L143 470L194 394L147 398Z", red)
        disc(156, 414, 6, ink)
        path("M126 493Q219 520 381 425M126 497Q209 550 385 432", "none", gold, 4)
        path("M284 422L351 465L555 455L602 574L485 591L318 554Z", blue, gold, 6)
        disc(548, 530, 28, ink)
        if k == "Yi":
            for x in [506, 542]:
                path(f"M{x} 436l104-249 8 62 42-30 -127 228Z", light, gold)
        if k == "Yu":
            for x in [520, 536, 552]:
                path(f"M{x - 36} 340l46-109", "none", hide, 5)
                path(f"M{x} 252l12-49 15 24 -30 45Z", light)
        s.append('<g transform="translate(97,42) scale(.76)">')
        path("M362 516L282 598L314 761H236L213 743L259 724L218 586L329 459Z", hide)
        path("M310 652L249 663L260 708L313 708Z", ink, gold)
    else:
        for x in [355, 474]:
            path(f"M{x - 39} 574h80l-11 135 4 84h-84l15-31Z", ink)
            path(f"M{x - 35} 671h71l-6 95 -59 3Z", hide, gold)
            path(f"M{x - 29} 748l60-31 -61-18", "none", ink, 5)
    if k == "Gong":
        for x in [499, 533, 565]:
            path(f"M{x - 17} 478l19-251 22-39 10 44 -28 249Z", hide)
    if k == "Yan":
        path("M374 465L192 258L161 236L191 211L220 247L401 432Z", metal, gold)
    if k == "Tan":
        path("M305 442L174 249L154 181L185 229L322 418Z", light)
    if k == "Yi":
        path("M306 435Q144 235 171 116Q143 172 274 441Z", light)
    if k == "Yu":
        path("M166 183Q35 337 162 627L156 671", "none", gold, 13)
        path("M166 183L253 436L156 671", "none", ink, 2)
    if k == "Long":
        path("M310 434L268 431L125 276L114 264L137 244L173 299L324 404Z", metal, gold)
    if k == "Biao":
        path("M240 195V758", "none", hide, 9)
        path("M240 107L224 180L240 202L256 180Z", metal)
    if k == "Gong":
        path("M253 224V643", "none", hide, 12)
        path("M274 243L149 196Q115 252 148 315L274 263Z", metal, gold)
    if k == "Yao":
        path("M227 142V781", "none", hide, 9)
        path("M227 157L105 171L128 309L170 271L232 293Z", red, gold)
        disc(172, 224, 30, light)
    if k == "Li":
        path("M284 473L251 316L281 304L311 462Z", light, gold)
    path(
        "M364 268L325 282L278 388L243 407L259 450L351 434L385 369M471 261L511 289L561 404L524 553L485 537L483 355Z",
        blue,
    )
    path("M252 396L295 371L329 429L256 453Z", hide, gold)
    disc(245, 428, 22, skin)
    disc(504, 552, 21, skin)
    torso = "url(#plates)" if k in ["Long", "Yi", "Ping", "Yan", "Biao"] else blue
    path("M372 255L319 294L359 449L296 615L511 607L474 446L500 293L449 254Z", torso, gold, 4)
    path("M363 260L460 352M461 274L361 394", "none", red, 16)
    path("M345 435L487 429L489 455L354 460Z", hide, gold)
    disc(421, 446, 16, gold)
    path("M367 187Q408 114 454 189L454 228L411 277L367 242Z", skin)
    path("M375 209h22m17 0h18M391 241h18", "none", ink, 4)
    path("M355 191Q401 101 466 189L467 211L341 198Z", metal, gold)
    if k == "Li":
        path("M359 186V131H458V186L558 160V177L454 207H362L263 180V163Z", ink)
    if k in ["Gong", "Yu"]:
        path("M289 194L409 129L531 201Z", gold if k == "Gong" else ink, gold)
    if k in ["Long", "Ping", "Yi", "Yan"]:
        path("M346 194L353 275L371 281V208L449 203L446 274L472 266L479 184Z", metal, gold)
        disc(410, 184, 14, red)
    if k in ["Biao", "Yao", "Lei", "Tan"]:
        path("M356 201L354 176L453 179L470 212Z", light if k == "Yao" else red)
        disc(408, 148, 23, ink)
    if k == "Yi":
        path("M448 176L536 121L514 172L480 192Z", gold)
    if k in ["Ping", "Biao"]:
        if k == "Ping":
            path("M483 337L573 306L665 343L653 707L472 711Z", ink, gold, 7)
        else:
            disc(538, 485, 97, hide)
        disc(564 if k == "Ping" else 538, 479, 55, red)
        disc(564 if k == "Ping" else 538, 479, 19, gold)
    if k == "Lei":
        path("M322 378Q427 344 511 382L515 548Q418 579 318 542Z", hide)
        for y in [396, 455, 513]:
            path(f"M321 {y}q95 22 194 0", "none", gold, 11)
        path("M406 365Q378 318 422 319", "none", red, 9)
    if k == "Yao":
        path("M445 471L569 460V546L453 561Z", hide, gold)
    if mounted:
        s.append("</g>")
    text(43, 915, 24, hat + "  /  " + item)
    for j, c in enumerate((ink, blue, red, gold, hide)):
        disc(602 + j * 42, 908, 15, c)
    s.append("</g></svg>")
    return "".join(s)


if __name__ == "__main__":
    for d in (out, concepts):
        d.mkdir(parents=True, exist_ok=True)
        for k in CATALOG:
            (d / (k + "Design.svg")).write_text(sheet(k), encoding="utf8")
