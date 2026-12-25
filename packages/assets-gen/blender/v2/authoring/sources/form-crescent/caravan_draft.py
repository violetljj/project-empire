"""Plate drawings in quarter-view for mounted poses, frontal for foot. Distinct woven trims."""


def draw(i, r):
    ink = "#2b3736"
    sand = "#ebe0ca"
    ivory = "#fff2d6"
    brass = "#d7a456"
    indigo = "#204669"
    accent = r.color
    steel = "url(#steel)"
    hide = "#75432b"
    dark = "#492c27"
    mail = "url(#mail)"
    skin = "#b16e46"
    heavy = r.grade >= 2
    cloth = ivory if r.helm not in ("dome", "nose", "veil") else accent
    flag = r.tool == "flag"
    court = r.node in ("Regent", "Friar")
    draft = [
        f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="980" height="1010">
    <defs>
    <linearGradient id="steel"><stop stop-color="#344145"/><stop offset=".35" stop-color="#f2e1b4"/><stop offset=".65" stop-color="#a39476"/><stop offset="1" stop-color="#526066"/></linearGradient>
    <pattern id="mail" width="19" height="22" patternUnits="userSpaceOnUse"><path d="M0 0H19V16L10 22L0 16Z" stroke="#574432" fill="url(#steel)"/><circle cx="9" cy="6" r="1.7" fill="#66421f"/></pattern>
    <pattern id="silk" width="27" height="27" patternUnits="userSpaceOnUse"><rect width="27" height="27" fill="{accent}"/><path d="M0 14L14 0L27 14L14 27Z" stroke="{brass}" stroke-width="2" fill="none"/><path d="M7 14L14 7L21 14L14 21Z" fill="{ivory}"/></pattern>
    <g id="star"><circle r="26" fill="{indigo}" stroke="{brass}" stroke-width="4"/><path d="M0-21L6-12L15-15L12-6L21 0L12 6L15 15L6 12L0 21L-6 12L-15 15L-12 6L-21 0L-12-6L-15-15L-6-12Z" fill="{brass}"/><circle r="7" fill="#307b75"/></g>
    <g id="moon"><path d="M13-20A24 24 0 1 0 13 20A22 22 0 0 1 13-20Z" fill="{brass}"/><path d="M13-10L16-3L23 0L16 3L13 10L10 3L3 0L10-3Z" fill="{ivory}"/></g>
    </defs>
    <rect width="980" height="1010" fill="#f6efe0"/><path d="M40 94H940M40 900H940M690 110V875M45 944H935" stroke="#ba915d"/>
    <path d="M59 865V375Q70 231 362 121Q634 224 661 373V865Z" fill="{sand}"/>
    <g stroke="{ink}" fill="none" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">'''
    ]
    add = draft.append

    def p(d, f="none", s=ink, w=3):
        add(f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}"/>')

    def mark(x, y, s=1, k="star"):
        add(f'<use xlink:href="#{k}" transform="translate({x} {y}) scale({s})"/>')

    def title(x, y, line, size=23, f=ink):
        add(
            f'<text x="{x}" y="{y}" fill="{f}" stroke="none" font-family="Microsoft YaHei" font-size="{size}">{line}</text>'
        )

    def start(transform):
        add(f'<g transform="{transform}">')

    def end():
        add("</g>")

    mark(69, 51, 1.31, "moon")
    title(112, 65, "新月商邦    ·    " + r.title, 36)
    title(720, 61, f"{i:02d}     {r.code.upper()}", 25, hide)
    title(56, 933, r.note, 22)
    title(55, 979, "设计稿     /     " + r.emblem + "纹制", 21, hide)
    title(726, 975, "AL    QAMAR", 18, hide)
    title(722, 139, "头饰     /     器械", 21, hide)

    def helm():
        p("M-55-10L-42 99L-57 152L-98 182L-84 95L-78-22Z", cloth, hide)
        p("M-53-5Q0-52 49-15L47 22L60 42L49 46L39 78L8 89L-44 65Z", skin)
        p("M-9 30L2 57L43 48L45 73L20 99L-23 84L-45 46L-46-6L-27 5Z", dark)
        p("M14 16L36 13M23 24H30", s=dark, w=5)
        if heavy and r.helm != "royal":
            top = -114 if r.helm == "spire" else -75
            p(f"M-68-14Q-72-61 0 {top}Q68-57 66-14Z", steel)
            p(f"M0 {top}L8-13M0 {top}Q46-51 43-14", s=brass, w=4)
            p("M-65-8L-20-6L-21 82L-52 120L-74 92Z", mail)
        else:
            p("M-66-12Q-64-77-19-77L44-63L58-12Z", accent)
        n = {"royal": 5, "scholar": 6, "dome": 1, "spire": 2}.get(r.helm, 3)
        for j in range(n):
            y = -22 - 12 * j
            k = (-1) ** j
            p(
                f"M-72 {y - 13 * k}Q-13 {y + 15} 62 {y + 4 * k}L65 {y + 16 + 5 * k}Q-4 {y + 33}-76 {y + 19 - 11 * k}Z",
                cloth,
                hide,
                1.4,
            )
        if r.helm == "veil":
            p("M-36 49L55 36L51 96L5 126L-47 85Z", accent, brass)
        if r.helm == "nose":
            p("M45-13L53 44", s=brass, w=8)
        if r.helm == "royal":
            p("M-72-28L-64-63L-37-44L0-88L31-46L60-64L65-28Z", brass)
        if r.helm == "trail":
            p("M-52-34Q-134 97-212 25Q-158 103-64 63Z", accent, brass)
        if r.helm in ("royal", "spire", "nose", "leaf"):
            mark(0, -15, 0.54)

    def weapon():
        if r.tool in ["sabre", "blade", "knife"]:
            if r.tool == "sabre":
                p("M-13 101Q23-7-41-211Q50-113 12 102Z", steel)
                p("M-18-137Q10-77 4 67", s=brass)
            else:
                p("M-14 92L-16-117L0-181L16-117L14 92Z", steel)
                p("M0-160V83", s=ivory)
            p("M0 99V187", s=dark, w=17)
            p("M-48 88L-28 98L31 102L45 88", s=brass, w=11)
            mark(0, 185, 0.53)
        elif r.tool == "bow":
            p(
                "M-23-206Q-3-162 18-132Q-48-68-36 0Q-48 68 18 132Q-3 162-23 206",
                s=hide,
                w=15,
            )
            p("M-23-206L54 0L-23 206", s=dark)
            p("M-36-21V21", s=brass, w=18)
            p("M-107 0H68", s=dark, w=6)
            p("M-101-9L-126 0L-101 9Z", steel)
        elif r.tool == "crossbow":
            p("M-23-127L-15 87L-33 194L16 207L21-129Z", dark)
            p("M-129-82Q-91-132 0-115Q97-132 129-82", s=steel, w=19)
            p("M-126-78L0-6L126-78M-21-127L-26-191H24L19-127")
            p("M-23-126H21M-20-8H21M-24 160H19", s=brass, w=13)
            p("M0-19V-166", s=ivory, w=6)
        else:
            p("M0 282V-251", s=hide, w=10)
            p("M0-239V-205M0 247V279", s=brass, w=13)
            if r.tool in ["spear", "dart"]:
                p("M0-336L19-271L0-243L-19-271Z", steel)
                p("M0-318V-260", s=ivory)
            if r.tool in ["staff", "orb", "flag"]:
                p("M0-297Q-60-245 0-218Q60-245 0-297Z", accent, brass, 7)
                mark(0, -252, 1, "moon")
            if flag:
                p("M-16-218H118L97-70L43-96L-16-70Z", accent, brass)
                mark(42, -157, 1.64, "moon")

    if r.mounted:
        camel = r.mount == "camel"
        animal = "#c89b5d" if camel else "#854026"
        for x in [216, 259, 510, 569]:
            p(
                f"M{x - 34} 593H{x + 23}L{x + 8} 705L{x + 16} 805H{x - 8}L{x - 14} 716Z",
                animal,
            )
            p(
                f"M{x - 9} 791H{x + 14}L{x + 22} 817H{x - 42}Q{x - 42} 803 {x - 9} 791Z",
                dark,
            )
        p("M562 517Q646 508 625 719L593 687L564 598Z", dark)
        if camel:
            p(
                "M57 383L99 338Q127 320 155 359Q152 575 205 527Q252 481 367 500Q429 493 463 437Q533 368 562 475Q619 494 600 613Q564 665 525 651L312 676Q197 690 180 585Q98 570 117 393Q84 426 57 392Z",
                animal,
            )
            p("M127 336L149 313L151 353Z", animal)
            p("M81 369L115 393L147 344", s=hide, w=7)
            p("M103 354L109 353M70 392L88 391", s=dark, w=6)
            p("M105 392Q156 463 308 417", s=hide, w=6)
        else:
            p(
                "M64 523L128 376Q160 331 248 444Q283 501 491 471Q632 446 596 635L506 668L279 670Q165 670 198 470L111 558Z",
                animal,
            )
            p("M132 383L114 319L170 369Q224 347 279 479L244 472Z", dark)
            p("M141 403H148", s=ink, w=10)
            p("M79 515Q123 572 303 428", s=hide, w=7)
        p("M282 500L476 468L562 465L585 640L527 673L380 634L291 639Z", indigo, brass, 7)
        p("M407 580L574 576L577 619L420 627Z", "url(#silk)", brass)
        if heavy:
            p(
                "M114 426Q140 462 167 439Q157 507 242 503L214 607Q125 589 114 426Z",
                mail,
                brass,
            )
            for j in range(7):
                p(f"M{420 + j * 25} {637 + j * 3}l1 33", s="#9b402d", w=11)
        elif camel:
            p("M446 513H514L507 597H431Z", hide, brass)
            p(
                "M488 514Q524 489 538 533Q573 554 542 589Q496 604 488 565Z",
                "#986144",
                brass,
            )
        else:
            p("M445 487L566 491L586 532H463Z", ivory, brass)
        mark(503, 528, 0.89, "moon")
        start("translate(357 294) scale(.68)")
        p("M19 194L-125 295L-117 546H-55L-49 331L104 211Z", ivory)
        p("M-123 365H-51L-62 539H-167L-156 511L-119 492Z", dark, brass)
        p("M-112 339L-144 551H-53L-98 340", s=brass, w=7)
    else:
        start("translate(364 270) scale(.89)")
        for x in [-72, 65]:
            p(f"M{x - 73} 283H{x + 67}L{x + 43} 535H{x - 49}Z", ivory)
            p(
                f"M{x - 48} 484H{x + 47}L{x + 49} 619H{x - 90}Q{x - 98} 611 {x - 51} 584Z",
                hide,
            )
            p(f"M{x - 48} 494h92m-81 61h75", s=brass, w=6)

    if r.code in ["Hilal", "Malik", "Naqa"]:
        p(
            "M41 67Q171 71 281 261L357 226L271 300L113 276Z"
            if r.mounted
            else "M-98 80H110L210 578L-194 578Z",
            accent,
            brass,
            8,
        )
    if r.tool in ["bow", "crossbow", "dart"]:
        for j in range(4):
            p(f"M{78 + j * 26} 112L{139 + j * 19}-41", s=hide, w=9)
            p(
                f"M{139 + j * 19}-41l19-47 6 22 -9 31Z",
                steel if r.tool == "dart" else ivory,
            )
    if r.mounted:
        p("M-93 202Q-162 216-177 309Q-64 388 92 316L100 192Z", indigo, brass, 7)
    elif court:
        p("M-112 127H112L166 539Q0 581-166 539Z", indigo if heavy else ivory, brass, 6)
        p("M-43 196H43V550H-43Z", "url(#silk)", brass)
    else:
        p(
            "M-105 189L102 186L145 407L22 422L1 340L-28 422L-163 398Z",
            ivory if r.grade == 0 else indigo,
            brass,
            7,
        )
        p("M-144 358H137V391H-154Z", "url(#silk)", brass)
    p(
        "M-104 53Q-174 64-187 241L-116 259L-98 156L-96 287L101 277L109 131L132 254L196 235Q182 85 102 49Z",
        accent,
    )
    p(
        "M-104 59Q0 103 103 57L117 272L-114 280Z",
        mail if heavy else ivory if flag or court else accent,
        brass,
        6,
    )
    p("M84 69L110 91L-72 269L-91 246Z", "url(#silk)" if court or heavy else dark, brass)
    p("M-122 246H117V286H-121Z", hide, brass, 4)
    mark(0, 264, 0.87)
    p(
        "M-112 51Q-36 117 97 42L133 101Q31 167-146 104Z",
        accent if r.grade > 0 else indigo,
        brass,
        5,
    )
    start("scale(-1 1)" if r.mounted else "scale(1)")
    helm()
    end()
    if r.tool in ("blade", "knife", "dart"):
        scale = 1.11 if r.tool == "blade" else 0.68
        start(f"translate(151 245) scale({scale})")
        add(f'<circle r="135" fill="{indigo}" stroke="{brass}" stroke-width="8"/>')
        for j in range(12):
            start(f"rotate({j * 30})")
            p("M-25-119L0-57L25-119Z", accent, brass)
            end()
        mark(0, 0, 2.6)
        end()
    start(
        "translate(-185 138) rotate(-15) scale(.89)"
        if r.mounted
        else "translate(-174 115) scale(.87)"
        if r.tool in ("blade", "knife")
        else "translate(-182 210) scale(.9)"
        if r.tool in ("flag", "spear")
        else "translate(-184 210) scale(.77)"
    )
    weapon()
    end()
    p("M-195 199L-144 203L-144 264L-192 259Z", hide, brass)
    if flag:
        p("M130 241H187L211 331L125 324Z", accent, brass)
    end()
    start(
        "translate(850 245) scale(.74)"
        if r.helm == "trail"
        else "translate(814 245) scale(.92)"
    )
    helm()
    end()
    start("translate(820 622) scale(.75)")
    weapon()
    end()
    add("</g></svg>")
    return "".join(draft)
