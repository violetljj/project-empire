"""Draft a tiled figure and a separate weapon study. No Blender dependency."""


def sheet(r, i):
    gold, steel, blue, ink, white, sun, skin, oak = (
        "#cca052",
        "url(#armor)",
        "#28527a",
        "#322630",
        "#f7edcf",
        "#a63347",
        "#c29370",
        "#603b2a",
    )
    dress = r.color
    items = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="962" height="1024" viewBox="0 0 962 1024">
<defs><linearGradient id="silver" x1="0" y1="0" x2="1" y2=".2"><stop stop-color="#5c5360"/><stop offset=".51" stop-color="#e4cf9f"/><stop offset=".76" stop-color="#88776c"/><stop offset="1" stop-color="#524049"/></linearGradient>
<pattern id="armor" width="17" height="23" patternUnits="userSpaceOnUse"><path d="M0 0H17V17Q8 29 0 17Z" stroke="#473033" fill="url(#silver)"/><path d="M2 16Q8 24 15 16" fill="none" stroke="#ffd690" stroke-width="2"/><circle cx="8" cy="4" r="2" fill="#493236"/></pattern>
<g id="rose"><circle r="26" fill="#542640" stroke="#c8954a" stroke-width="3"/>"""
    ]
    items.extend(
        f'<ellipse transform="rotate({45 * j})" cy="-12.5" rx="3" ry="8" fill="#eec889"/>'
        for j in range(8)
    )
    items += [
        """<circle r="4" fill="#b8d9ca"/></g></defs>
<rect width="962" height="1024" fill="#f4eddf"/><path stroke="#bc9355" d="M42 110H920M42 904H920M692 138V878"/>
<path d="M60 876V415Q60 189 353 131Q650 189 650 415V876Z" fill="#e9dcc4" stroke="#d1bb8c" stroke-width="2"/>
<g stroke-linejoin="round" stroke-linecap="round">"""
    ]

    def p(d, fill="none", s=ink, w=3):
        items.append(f'<path d="{d}" fill="{fill}" stroke="{s}" stroke-width="{w}"/>')

    def rose(x, y, z):
        items.append(f'<use href="#rose" transform="translate({x} {y}) scale({z})"/>')

    def txt(x, y, string, size, color=ink):
        items.append(
            f'<text x="{x}" y="{y}" font-family="Microsoft YaHei" font-size="{size}" fill="{color}">{string}</text>'
        )

    def wrap(t):
        items.append(f'<g transform="{t}">')

    def end():
        items.append("</g>")

    txt(42, 75, "紫宸拜占庭    /    " + r.title, 37)
    txt(697, 70, f"{i:02d}    {r.code.upper()}", 23, oak)
    txt(43, 965, r.note, 25)
    txt(735, 961, "PORPHYRA", 21, oak)
    rose(891, 953, 0.76)
    if r.mounted:
        animal = {
            "grey": "#a69d98",
            "roan": "#7e4331",
            "ink": "#40383a",
            "bay": "#6c4033",
            "cream": "#ccaa7a",
            "camel": "#be884d",
        }[r.mount]
        camel = r.mount == "camel"
        for x in [218, 268, 519, 564]:
            p(f"M{x - 25} 599l58 4 -11 118 -9 93h-19l4-115Z", animal)
            p(f"M{x - 8} 806h26l4 23h-42Z", oak)
        p("M542 450Q649 438 621 727L589 671L560 501Z", oak if camel else ink)
        if camel:
            p(
                "M74 332L125 290Q157 284 161 325L174 491Q188 532 224 496Q253 458 346 468L421 440Q506 289 558 452Q625 477 585 632L511 666Q427 678 366 662L276 677Q186 690 171 586Q121 557 129 372Q127 337 96 354L72 350Z",
                animal,
            )
            p("M109 309l6-34 20 20Z", animal)
            p("M126 418L166 401M144 474L176 457", s=gold, w=9)
        else:
            p(
                "M72 522L100 430Q146 342 199 375L308 453Q373 485 513 449Q621 415 598 616Q579 688 500 653L323 664Q191 691 183 562L182 487L125 519L98 554Z",
                animal,
            )
            p("M121 393L122 349L148 383Q192 328 303 429L259 435L178 396Z", ink)
            if r.grade == 3:
                p(
                    "M141 394L197 397L261 442L291 569L195 593L179 463L97 507Z",
                    steel,
                    gold,
                    5,
                )
        eye = (126, 317) if camel else (126, 429)
        p(f"M{eye[0]} {eye[1]}h2", s=ink, w=11)
        p(
            ("M87 345Q166 468 309 386" if camel else "M93 529Q168 567 312 398"),
            s=gold,
            w=5,
        )
        p("M267 453L439 432L555 472L578 604L525 650L410 597L289 605Z", dress, gold, 6)
        p("M271 482L538 484L560 602L511 626L421 579L304 574Z", blue, gold, 4)
        rose(500, 548, 1.15)
        if camel:
            p("M440 516Q516 495 531 605L513 646Q395 638 440 516Z", oak, gold, 4)
            for x in range(441, 527, 20):
                p(f"M{x} 640l3 25", s=sun, w=6)
        wrap("translate(149,107) scale(.64)")
        p("M296 535L153 631L188 919L277 908L280 731L367 535Z", oak)
        p("M199 761L222 911L130 912L110 883L160 857L125 766Z", ink, gold)
        p("M146 694L113 921H231L215 694", s=gold, w=7)
    else:
        wrap("translate(32,108) scale(.91)")
        for x in [276, 422]:
            p(f"M{x - 47} 551h93l-15 249h-75Z", ink)
            p(f"M{x - 41} 699h83l-14 94 9 28h-108l29-31Z", oak)
            p(f"M{x - 40} 724h74m-67 49h59", s=gold, w=6)
    if r.code == "Aetos":
        p("M399 261Q542 348 766 282L638 353L744 371Q558 461 377 315Z", sun, gold, 6)
    if r.code in ("Doma", "Toxotes"):
        for j in range(3):
            p(
                f"M{440 + j * 23} 421l42-190 23-47 8 51 -45 202Z",
                oak if r.code == "Doma" else white,
            )
    if r.code in ("Stavros", "Basileus"):
        p("M257 299L451 272L520 788Q339 844 175 783Z", dress, gold, 6)
    else:
        p("M226 526L455 512L499 651L383 668L349 595L306 669L188 647Z", dress, gold, 5)
    p(
        "M249 277L331 250L416 270Q492 282 510 398L474 523L439 509L427 356L438 524L249 533L244 362L213 512L152 490L175 352Q190 283 249 277Z",
        dress,
    )
    if r.grade >= 2:
        p("M242 301L450 291L436 480L247 471Z", steel, gold, 5)
        p(
            "M249 271L231 361L145 363Q174 273 249 271ZM431 269L452 356L513 344Q505 275 431 269Z",
            steel,
            gold,
            4,
        )
    if r.tool in ["tube", "gun", "bow", "sabre"]:
        p("M258 306L427 479L452 456L289 293Z", oak, gold)
        if r.tool in ["tube", "gun"]:
            for j in range(5):
                p(f"M{297 + 23 * j} {349 + j * 22}l12 47 15-7 -11-49Z", gold)
    if r.tool in ["axe", "cask"]:
        p("M277 338H416L448 620H239Z", oak, gold, 5)
    p("M240 484H443V530H240Z", blue, gold, 5)
    rose(336, 507, 0.81)
    p("M292 157Q326 110 391 145L396 224L371 270L309 249Z", skin)
    p("M307 199h15m27 0h14M318 235h25")
    if r.grade > 1:
        p(
            "M282 180L300 177L310 259L368 254L379 177L409 179L427 289L255 286Z",
            steel,
            gold,
        )
    h = r.helm
    if h in ["black", "crown"]:
        p(
            "M269 181L264 109L302 93L364 92L409 111L401 181Z",
            ink if h == "black" else gold,
            gold,
        )
    elif h == "linen":
        p(
            "M274 164Q350 80 414 169L436 304L383 273L376 174H304L289 275L251 279Z",
            white,
            gold,
        )
        if r.mounted:
            p("M282 212L389 214L381 287L303 304Z", white)
    else:
        p(
            "M270 180Q274 116 335 113Q405 127 404 179Z",
            "url(#silver)" if r.grade >= 2 else dress,
        )
        p("M262 178H410", s=gold, w=10)
        if h == "soft":
            p("M270 180Q274 116 335 113Q405 127 404 179Z", sun, gold, 4)
        if h == "kettle":
            p("M243 188L279 151L394 154L435 183Z", "url(#silver)")
        if h in ["eagle", "vault"] and r.mounted:
            p(
                "M344 122Q382 5 541 122Q446 95 352 136Z",
                white if h == "eagle" else sun,
                gold,
            )
        if h == "coil":
            p("M284 149L392 178M280 169L393 140", s=white, w=11)
    if h == "crown":
        for x in [273, 396]:
            p(f"M{x} 178v89", s=white, w=9)
        p("M337 62v49m-25-31h52", s=gold, w=11)
    rose(336, 161, 0.47)
    rose(332, 292, 0.79)
    if r.tool in ["staff", "orb"]:
        p("M279 273L306 746L431 682", s=gold, w=21)
    end()
    if r.mounted:
        p("M257 359L232 337L211 368L246 403Z", oak, gold, 3)
        p("M454 375L363 403L311 377L300 406L359 436L448 407Z", oak, gold, 4)
        p("M305 382l-18-3 -7 26 23 11 11-21Z", ink, gold)
    else:
        if r.tool not in ("shield", "cask"):
            p("M432 564l31 13 -8 48 -19 9 -10-31Z", oak, gold, 3)
            p("M444 597l-5 28m12-28-5 24", s=gold, w=2)

    def weapon():
        if r.tool in ["spear", "staff", "orb", "flag"]:
            p("M0 312V-281", s=oak, w=11)
            if r.tool == "spear":
                p("M0-338L-18-263L0-248L19-263Z", "url(#silver)")
            else:
                p("M0-309V-186M-45-267H45", s=gold, w=18)
                if r.tool == "orb":
                    rose(0, -210, 1.33)
                if r.tool == "flag":
                    p("M-51-237H95V-38L47-91L-51-55Z", white, sun, 7)
                    p("M19-212V-115M-19-172H61", s=sun, w=21)
        if r.tool == "bow":
            p(
                "M-27-253Q-80-219-15-122Q33-42-6 0Q30 55-34 166Q-76 223-24 260",
                s=oak,
                w=15,
            )
            p("M-50-205L-46 199", s=ink, w=2)
        if r.tool == "sabre":
            p("M-13 149Q67-42-48-224Q103-49 15 164Z", "url(#silver)")
            p("M0 167L-25 243", s=oak, w=14)
            p("M-49 144L50 174", s=gold, w=9)
        if r.tool in ["tube", "gun"]:
            p("M-21-219H15V88L52 209L-13 226Z", oak)
            p("M-21-222H17V19H-21Z", "url(#silver)")
            p("M-27-212H24M-22-162H22M-22-63H22M-21 33H22", s=gold, w=13)
        if r.tool == "axe":
            p("M-19 265L15-179", s=oak, w=20)
            p(
                "M-91-244L5-179L50-182L47-120L-3-123L-96-64Q-117-183-91-244Z",
                "url(#silver)",
            )
        if r.tool == "cask":
            p("M-60-139Q-99-20-66 126H66Q96-17 59-139Z", oak)
            p("M-70-97H70M-80-18H80M-77 79H77M0-139L15-218", s=gold, w=13)
            rose(0, 28, 1)
        if r.tool == "shield":
            p("M-95 181V-167Q0-252 95-166L94 179Z", blue, gold, 9)
            p("M0-211V175M-94-47H94", s=sun, w=23)
            rose(0, -46, 1.4)
            p("M-62 233L65 181", s=oak, w=11)
            p("M49 169L84 154L97 184L61 196Z", "url(#silver)", gold)

    wrap("translate(805,519)")
    weapon()
    end()
    wrap(
        "translate(516,532) scale(.89)"
        if r.tool == "shield"
        else "translate(337,534) scale(.87)"
        if r.tool == "cask"
        else "translate(182,486) scale(.80)"
        if r.tool == "tube"
        else "translate(182,565) scale(.80)"
        if not r.mounted
        else "translate(198,278) rotate(-18) scale(.58)"
        if r.tool == "sabre"
        else "translate(212,321) rotate(-21) scale(.64)"
        if r.tool == "gun"
        else "translate(237,369) rotate(-21) scale(.64)"
    )
    weapon()
    end()
    if r.mounted:
        p("M231 356l19 8 -4 19 -25-6 -5-17Z", ink, gold, 3)
        p("M222 366l19 5m-16 1 16 4", s=gold, w=2)
    elif r.tool == "cask":
        for x in [212, 383]:
            p(f"M{x} 534h53v20h-53Z", oak, gold)
        p("M185 505l74 34 -6 40 -87-20ZM465 509l-44 23 7 37 50-14Z", oak, gold, 3)
    else:
        if r.tool == "shield":
            p("M169 696L181 559", s=oak, w=12)
            p("M142 704l10-49 40 1 11 51Z", "url(#silver)", gold)
        p("M165 553l35 6 6 26 -36 1 -8-19Z", oak, gold, 4)
        p("M170 563l29 6m-29 5 29 5", s=gold, w=2)
    txt(729, 849, "器械   /   DETAIL", 16, oak)
    items.append("</g></svg>")
    return "\n".join(items)
