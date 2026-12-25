"""Cut-paper designs. Front silhouettes in uniform scale with a dedicated equipment study."""


def draw(k, spec, index):
    _, title, rig, hat, chest, note = spec
    mount = rig == "Knight"
    red = "#a63826"
    copper = "#bb7744"
    gold = "#e0b571"
    cream = "#eee2c2"
    black = "#201d1c"
    slate = "#373b40"
    steel = "#61686d"
    oak = "#78402a"
    blue = "#16517a"
    cloth = {"hide": oak, "flute": slate, "quilt": red, "wool": "#60554b", "brig": "#5e3424"}[chest]
    gear = {
        "Crucible": "gun",
        "Match": "gun",
        "Breech": "gun",
        "Tiller": "bow",
        "Windlass": "bow",
        "Spindle": "pike",
        "Cleaver": "pike",
        "Gable": "pike",
        "Salve": "banner",
        "Vigil": "banner",
        "Master": "staff",
        "Mallet": "pick",
        "Kiln": "bomb",
        "Bulwark": "shield",
        "Bastion": "shield",
        "Nettle": "dart",
    }.get(k, "blade")
    p = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="940" height="1050" viewBox="0 0 940 1050">
 <rect width="940" height="1050" fill="#efe7d8"/><path fill="#e4d9c8" d="M48 906V411A270 270 0 0 1 588 411V906Z"/>
 <g stroke="#32271f" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">"""
    ]

    def path(d, c="none", e=black, w=2):
        p.append(f'<path d="{d}" fill="{c}" stroke="{e}" stroke-width="{w}"/>')

    def circle(x, y, r, c):
        p.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')

    def text(x, y, n, v, color=slate):
        p.append(
            f'<text x="{x}" y="{y}" font-family="Microsoft YaHei, sans-serif" font-size="{n}" fill="{color}" stroke="none">{v}</text>'
        )

    def group(t):
        p.append('<g transform="' + t + '">')

    def end():
        p.append("</g>")

    text(46, 57, 18, "赤 铁 工 坊 邦    /    武 备 谱", red)
    text(45, 115, 40, title)
    text(656, 68, 23, f"{index + 1:02}    {k.upper()}", red)
    path("M46 140H896M46 928H896M621 162V902", e=copper, w=1)
    for y in range(280, 890, 80):
        path(f"M48 {y}h24m498 0h19", e=copper, w=1)
    if mount:
        path("M444 570Q582 519 579 837L552 786L546 842Q512 639 494 659Z", black)
        for x in [141, 202, 418, 482]:
            path(f"M{x} 625h49l-16 124 8 92 -21 37h-34l25-42 -10-80Z", oak)
        path(
            "M66 503Q121 367 171 411L256 507Q320 543 460 510Q555 490 522 656Q491 735 367 689Q179 721 141 604L133 501L88 551L54 543Z",
            oak,
        )
        path("M124 433L124 391L149 418L158 387L166 409Q195 415 261 504L223 495Z", black)
        path("M63 506L122 421L165 432L83 531Z", steel if k == "Gable" else red, gold, 3)
        path("M80 521Q171 591 289 450 M84 527Q151 623 293 451", e=copper, w=5)
        length = {"Gable": 218, "Breech": 121, "Swift": 180, "Porter": 80}[k]
        path(
            f"M210 512H496L519 {512 + length}L392 {492 + length} 256 {533 + length}Z",
            blue if k != "Porter" else oak,
            gold,
            5,
        )
        if k == "Gable":
            for t in range(5):
                path(f"M{154 + 11 * t} {441 + 20 * t}l49 -22 18 26 -62 20Z", slate, copper, 3)
            path("M206 504L252 537L245 685L176 637L146 541Z", blue, copper, 4)
            for i in range(3):
                path(f"M{368 + i * 44} 526l39 -3 13 57 -50 13Z", slate, copper, 4)
            for i in range(4):
                path(f"M196 {517 + i * 25}l69 31 5 30 -83 -26Z", steel, copper, 4)
        if k == "Breech":
            for i in range(5):
                path(f"M{397 + 18 * i} 514h12v54l-6 7 -6 -7Z", oak, copper, 3)
        if k == "Porter":
            path("M395 498h92v102h-92ZM396 532h91", oak)
        group("translate(90 55) scale(.756)")
    if k in ("Crucible", "Mallet", "Nettle"):
        for j in range(3):
            x = 385 + 18 * j
            y = 233 - 12 * j
            path(f"M{x} 450V{y}l6 -19 7 19V450Z", oak)
        if k == "Crucible":
            path("M421 182l87 16 -16 26 8 24 -79 -14Z", red, copper)
    if not mount:
        for d in [-1, 1]:
            group("translate(321 0) scale(" + str(d) + " 1)")
            path("M8 574H95L86 730L71 849L123 879V890H25L31 794L21 696Z", black)
            path("M17 706L91 694L69 844L119 872L115 881L26 870Z", steel if chest == "flute" else oak)
            path("M18 722L91 716M24 814L75 808", e=copper, w=6)
            end()
    else:
        path("M242 548L394 554L413 673L376 817H306L284 786L341 762L325 653Z", cloth)
    skirt = 756 if k == "Vigil" else 685 if k in ("Salve", "Master") else 624
    path(
        f"M232 478H410L449 {skirt - 11}L327 {skirt}L192 {skirt - 18}Z", red if chest == "flute" else cloth
    )
    path(f"M268 476L374 481L383 {skirt - 9}L248 {skirt - 11}Z", blue, copper, 3)
    path("M254 318Q323 344 386 318L432 373L392 506H241L210 363Z", cloth)
    for d in [-1, 1]:
        group("translate(320 0) scale(" + str(d) + " 1)")
        path("M95 344Q152 340 147 427L166 497L128 512L83 415Z", steel if chest == "flute" else blue)
        path("M111 428L150 419L169 488L130 495Z", oak, copper, 4)
        circle(152, 506, 19, black)
        if chest in ("flute", "brig"):
            for y in [363, 346, 329]:
                path(f"M63 {y}q79 -24 94 33l-77 7Z", slate, copper)
        end()
    if chest == "flute":
        for x in range(-3, 4):
            path(f"M{320 + 18 * x} 351Q{320 + 28 * x} 422 {320 + 13 * x} 489", e=steel, w=6)
    if chest == "brig":
        for y in range(373, 481, 19):
            for x in range(254, 393, 19):
                circle(x, y, 3, copper)
    path("M222 361Q301 293 410 352L314 379Z", blue, gold, 4)
    path("M225 478L403 478V504H226Z", black)
    path("M303 477H334V504H303Z", oak, copper, 5)
    if gear in ("gun", "pick", "blade", "dart"):
        path("M247 335L404 467L382 487L228 358Z", oak, copper)
        if gear == "gun":
            for j in range(5):
                path(f"M{249 + 20 * j} {359 + 17 * j}v42h11v-42Z", gold)
    if k == "Master":
        for x in range(-3, 4):
            circle(317 + 21 * x, 405 - x * x * 5, 10, gold)
    if k == "Vigil":
        path("M336 412L451 394V494L338 505Z", oak, gold, 5)
    path("M279 227L364 226L359 307L322 330L281 302Z", "#bc815b")
    path("M287 270l19 4m23-1 18-6M305 301l25-1", e=black, w=4)
    if hat in ("cowl", "hood", "white", "wool", "cap"):
        path(
            "M259 268Q247 167 349 194Q383 198 386 273L348 246L276 251Z",
            cream if hat == "white" else red if hat in ("cap", "wool") else cloth,
        )
        path("M258 264Q322 231 381 260", e=oak, w=10)
        if hat == "cowl":
            path("M264 232L232 327L318 355L403 329L375 222L359 310L315 329L278 304Z", cloth)
    else:
        path("M266 258Q265 183 320 194Q373 195 378 257Z", steel, copper, 4)
        path("M317 191V242", e=copper, w=7)
        if hat in ("brim", "morion"):
            path("M227 224Q319 261 412 224L394 262H244Z", slate, copper, 4)
        if hat in ("sallet", "close"):
            path("M259 245H383L363 305L322 324L269 304Z", slate, copper, 4)
            path("M270 263H369", e=black, w=9)
        if hat == "comb":
            path("M323 224Q324 137 425 172L357 185Z", red)
        if hat == "crown":
            path("M258 257L256 188L295 224L320 161L343 221L389 187L376 254Z", gold)
        if k == "Match":
            path("M267 295L321 275L369 288L365 337L318 359L272 326Z", black)

    # Copper assay: crossed hammers, repeated in the armor and saddle tooling.
    def mark(x, y, r):
        circle(x, y, r, slate)
        group(f"translate({x} {y}) scale({r / 30})")
        for angle in [-40, 40]:
            group(f"rotate({angle})")
            path("M-3 20V-16H3V20Z", oak)
            path("M-10 -18H12V-10H-10Z", gold)
            end()
        end()

    if k in ("Crucible", "Bastion", "Gable", "Master", "Bulwark"):
        mark(320, 412, 29)
    if k == "Nettle":
        for r, c in [(82, copper), (75, red), (70, oak), (53, black), (49, red)]:
            circle(466, 500, r, c)
        mark(466, 500, 29)
    if k == "Salve":
        path("M447 498h50v48l25 37 -55 16 -47 -20 27 -42Z", oak, gold, 5)
        path("M433 559h76M444 511h56", e=gold, w=6)
    if k in ("Bastion", "Bulwark"):
        group("translate(166 502) rotate(-21)")
        path("M0 34V-26", e=oak, w=16)
        path("M-32 -26H32", e=copper, w=9)
        path(
            "M-12 -28L-10 -170L0 -224L11 -170L12 -28Z"
            if k == "Bastion"
            else "M-6 -24L-6 -127L-31 -144L-23 -190L23 -190L31 -144L6 -127L6 -24Z",
            steel,
        )
        end()
    if k == "Tiller":
        for n in range(4):
            path(f"M{406 + 7 * n} 335l{20 + 11 * n} -123", e=oak, w=5)
            path(f"M{426 + 18 * n} 212l-9 17 9 5 6 -19Z", cream)
    if k == "Swift":
        for i in range(5):
            path(
                f"M356 236Q412 {198 + i * 6} {471 - i * 6} {165 + i * 16}L397 {233 + i * 5}Z",
                cream,
                copper,
            )
    if k == "Master":
        path("M262 297L321 315L368 294L344 364L287 347Z", slate)

    def item():
        if gear == "gun":
            path(
                "M-137 -23H119V-6H-76L-111 36H-147Z"
                if k == "Crucible"
                else "M-138 30L-91 -15H113V-5H-83L-119 39Z",
                oak,
            )
            width = 30 if k == "Crucible" else 14
            path("M-79 -24H153", e=slate, w=width)
            for dx in [-66, 83, 141]:
                path(f"M{dx} -42v34", e=copper, w=7)
            path("M-55 -12q-9 -58 33 -27M-48 1q13 40 27 -1", e=black, w=5)
        if gear in ("pike", "banner", "pick", "staff", "dart"):
            path("M0 -184V183", e=oak, w=12)
            if gear in ("pike", "dart"):
                path("M0 -229L-14 -182L0 -157L14 -182Z", steel)
            if k == "Cleaver":
                path("M0 -172L-58 -197Q-103 -172 -81 -99L0 -126L50 -106L37 -146Z", slate)
            if k == "Mallet":
                path("M-102 -144Q-26 -200 101 -137L102 -110Q12 -165 -102 -144Z", steel)
            if k == "Salve":
                path("M0 -183H83V-57L47 -82L7 -57Z", cream, copper, 3)
                path("M33 -153H53V-138H68V-118H53V-99H33V-118H18V-138H33Z", red)
            if k in ("Gable", "Spindle"):
                path("M0 -183L65 -173L44 -142L65 -116L0 -122Z", blue, gold)
            if k == "Master":
                path("M-61 -147L-61 -189H27L65 -161H22L22 -147Z", slate, copper, 5)
                mark(0, -168, 14)
            if k == "Vigil":
                circle(0, -167, 29, gold)
                circle(0, -167, 17, red)
        if gear == "shield":
            if k == "Bulwark":
                path("M-112 -161L-80 -206H82L109 -164L89 251L63 292H-60L-94 252Z", slate, copper, 7)
                for side in (-1, 1):
                    for x in [64, 78]:
                        path(f"M{x * side} -162L{(x - 6) * side} 248", e=copper, w=6)
                path("M0 -187V272", e=steel, w=18)
                mark(0, 37, 48)
                return
            bottom = 100
            path(f"M-88 -108L0 -148L88 -108L75 {bottom}L0 {bottom + 24}L-75 {bottom}Z", blue, copper, 6)
            path("M0 -142V92M-78 -72H78", e=steel, w=12)
            mark(0, -12, 39)
        if gear == "blade":
            path("M0 57V-36", e=oak, w=12)
            path("M-42 -31H42", e=gold, w=9)
            path(
                "M-12 -32Q-14 -173 34 -231Q7 -163 10 -32Z"
                if k in ("Swift", "Porter")
                else "M-14 -32L-8 -180L0 -222L12 -176L13 -32Z",
                steel,
            )
        if gear == "bow":
            path("M7 -182Q-94 2 7 182Z", e=oak, w=10)
            path("M7 -182V182", e=black, w=3)
            if k == "Windlass":
                path("M-79 0H94V11H-70Z", oak)
        if gear == "bomb":
            path("M-69 -64H69L77 63H-77Z", oak, copper, 4)
            path("M-69 -42H71M-74 42H74", e=black, w=9)
            path("M14 -65Q34 -121 72 -102", e=red, w=6)

    if gear in ("gun", "bomb"):
        delta = 117 if gear == "gun" else 75
        for d in (-1, 1):
            path(f"M{320 + 141 * d} 460L{320 + delta * d} 502", e=oak, w=39)
            circle(320 + d * delta, 501, 21, black)
    group(
        "translate("
        + ("462" if gear == "shield" else "317" if gear in ("gun", "bomb") else "166")
        + " 504) scale("
        + ("1.54" if gear in ("pike", "banner", "staff") else "1.08")
        + ")"
    )
    item()
    end()
    if mount:
        end()
    group("translate(754 530) scale(.83) rotate(" + ("-42" if gear == "gun" else "12") + ")")
    item()
    end()
    text(649, 223, 17, "装备研究    /    " + gear.upper(), red)
    for i, color in enumerate([slate, copper, red, blue, cloth]):
        circle(665 + i * 45, 813, 17, color)
    text(44, 983, 24, note)
    text(47, 1021, 14, "工坊制式     /     造型研究 · 装备比例以握持复核为准", red)
    return "".join(p) + "</g></svg>"
