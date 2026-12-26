"""Draw the eight turnaround plates before making fittings. No render inputs."""

import sys
from pathlib import Path

from roster import kits

ink, steel, gold, ivory, boot, skin = "#20272c", "#75838a", "#d4a555", "#f7eac9", "#452e26", "#b97450"


def design(i):
    key, _, civ, title, role, note, cloth, trim, dye = kits[i]
    b = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1040" viewBox="0 0 1440 1040">',
        '<rect width="1440" height="1040" fill="#f3efdf"/>',
        '<g stroke="#242c32" stroke-width="2" stroke-linejoin="round" stroke-linecap="round">',
    ]

    def p(d, f="none", s=ink, w=2):
        b.append(f'<path d="{d}" fill="{f}" stroke="{s}" stroke-width="{w}"/>')

    def txt(x, y, t, n=19, c=ink):
        b.append(
            f'<text x="{x}" y="{y}" font-family="Microsoft YaHei,sans-serif" font-size="{n}" fill="{c}" stroke="none">{t}</text>'
        )

    def circle(x, y, r, f, s=ink, w=2):
        b.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>')

    def g(tr):
        b.append('<g transform="' + tr + '">')

    def end():
        b.append("</g>")

    txt(52, 52, "边 境 八 役    /    VANGUARD     +     " + civ, 19, dye)
    txt(47, 118, title, 50)
    txt(418, 110, role + "   /   " + key.upper().replace("_", " "), 25, cloth)
    txt(1225, 105, "0" + str(i + 1) + "    /    08", 31, dye)
    p("M50 148H1390M50 923H1390", w=1)
    for y in [300, 411, 576, 710, 831]:
        p("M50 " + str(y) + "H1390", s="#d6d1bf", w=1)
    for x in [490, 950]:
        p(f"M{x} 175V900", s="#cdc6b6", w=1)
    txt(52, 983, note, 26)
    for j, c in enumerate((cloth, trim, dye, gold, steel, ink)):
        circle(1070 + j * 54, 971, 17, c, "none")

    def axe():
        p("M-6 75V-78H5V75Z", boot)
        p("M-9 -43L-57 -57Q-63 -28 -54 -6L-22 -29H14V-58H-8Z", steel)
        p("M-56 -55Q-64 -29 -54 -8", s=ivory, w=5)
        p("M-6 -54H7V-31H-6Z", gold)

    def club():
        if i == 0:
            p("M-6 193V-270H6V193Z", boot)
            p("M-10 -224L-8 -276Q-19 -319 -1 -365L10 -315Q50 -282 43 -252L26 -273L11 -280L10 -224Z", steel)
            p("M1 -348L-1 -268", s=ivory, w=3)
            p("M-12 -232H10M-12 -242H10", s=gold, w=6)
        elif i in (1, 5):
            p("M-5 -222H5V193H-5Z", boot)
            p("M-7 -199L-20 -235L0 -305L21 -235L5 -199Z", steel)
            p("M0 -295V-222", s=ivory, w=3)
            p("M-13 -204H13L0 -183 -25 -112 -12 -167Z", dye)
            if i == 5:
                p("M-32 -221H32L13 -202H-13Z", gold)
        elif i == 2:
            p("M38 -193Q-19 -174 -13 -91Q-12 -40 0 0Q-30 123 36 175", s=boot, w=13)
            p("M38 -193Q-19 -174 -13 -91Q-12 -40 0 0Q-30 123 36 175", s=gold, w=5)
            p("M38 -193L36 175", s=ink, w=2)
        elif i == 3:
            p("M-6 45L-10 -33Q-76 -170 -25 -273Q-48 -157 11 -36L7 42Z", steel)
            p("M-26 -45Q12 -57 37 -23L-4 -39 -26 -33Z", gold)
            p("M-9 35V-34H9V35Z", boot)
        elif i == 4:
            axe()
        elif i == 6:
            p("M-5 37V-31H-17L-22 -141Q0 -171 22 -141L15 -31H6V37Z", boot)
            for k in (-1, 1):
                for j in range(4):
                    p(f"M{k * 13} {-132 + j * 26}h{k * 13}v20h{-k * 13}Z", ink)
            p("M0 -124V-50", s=gold, w=6)
        else:
            p("M-6 160V-136H6V160Z", boot)
            p("M-72 -154L-36 -142H45L64 -154V-86L45 -99H-36L-72 -86Z", steel)
            p("M-19 -146H19V-93H-19Z", boot)
            p("M-64 -143V-95M58 -142V-95", s=ivory, w=5)
            circle(0, -120, 10, gold)

    def pack(back):
        if i == 0:
            for d in (-15, -8, 0, 8, 15):
                g(f"rotate({d})")
                p("M0 48V-36", s=gold, w=4)
                p("M0 -30L-6 -58L0 -90L6 -58Z", trim)
                end()
            p("M-21 8H21", s=boot, w=11)
        if i in (1, 6):
            for q in range(4):
                circle(0, 0, 32 + q * 5, "none", gold, 4)
            if i == 6:
                for q in range(-2, 3):
                    p(f"M{q * 8} -28l{q * 11} 103", s=trim, w=4)
                for q in range(5):
                    p(f"M{-16 - 4 * q} {-10 + q * 17}l{32 + 8 * q} 0", s=gold, w=4)
                for q in (-1, 0, 1):
                    circle(33 * q, 77, 8, steel)
        if i == 2:
            p("M-24 -38Q0 -62 24 -38L31 29Q0 48 -31 29Z", cloth)
            p("M-25 -30H25M-27 20H27M0 38V65", s=gold, w=6)
            p("M-8 -33V21M9 -33V21", s=trim, w=3)
        if i == 4:
            for k in (-1, 1):
                g(f"scale({k} 1) rotate(-26)")
                axe()
                end()
        if i == 7:
            for j in range(-2, 3):
                p(f"M{j * 13 - 5} -72h10v10h-2v70h-6v-70h-2Z", steel)
            p("M-41 -35H41V72H-41Z", boot)
            p("M-39 -16H40M-39 51H40", s=trim, w=8)

    def shield(back):
        if i in (3, 4):
            circle(0, 0, 82, boot if back else dye)
            circle(0, 0, 72, "none", gold, 5)
            if i == 3:
                for j in (-2, -1, 0, 1, 2):
                    g(f"rotate({j * 21})")
                    p("M0 78V97", s=gold, w=4)
                    circle(0, 101, 9, gold)
                    end()
            if not back:
                for a in range(8):
                    g(f"rotate({a * 45})")
                    p("M-9 45L0 27L10 46L0 64Z", trim)
                    end()
                circle(0, 0, 25, steel)
        elif i == 5:
            p("M-83 -131Q0 -201 83 -131L68 115L0 189L-68 115Z", boot if back else dye)
            if not back:
                p("M-70 -125Q0 -175 70 -125L53 109L0 160L-53 109Z", s=gold, w=8)
                for y in (-84, 66, 90):
                    p(f"M-51 {y}q22 -20 43 0t55 0", s=ivory, w=7)
                circle(0, 0, 37, gold)
                circle(0, 0, 21, steel)
        if back:
            p("M-34 -32V36M34 -32V36", s=trim, w=8)

    def head(side, back):
        p("M-42 -9Q-36 -75 0 -65Q49 -58 40 -4L36 42Q27 67 4 69L-28 56Z", boot if back else skin)
        if not back:
            if side:
                p("M-24 0L-49 28L-31 30", skin)
                p("M-33 4L-12 6", s=ink, w=6)
            else:
                p("M-30 1L-9 6M10 6L31 1", s=ink, w=6)
                p("M-2 14L-9 30L3 30", s=boot, w=3)
            if i == 2:
                p("M-38 -2L-27 -31L21 -37L36 -6L31 27L47 -8L25 -49L-37 -45Z", boot)
            elif i != 6:
                p("M-32 44L-9 39L8 44L18 38L35 29L26 65L-5 77L-28 59Z", boot)
        if i == 0:
            p("M-70 -5L-42 -18Q-34 -74 0 -66Q39 -64 46 -17L72 -5L0 1Z", steel)
            p("M-36 -19H36", s=gold, w=6)
        if i == 1:
            p("M-48 -12L-21 -67L0 -83L22 -61L51 -12L54 21L36 4H-45Z", cloth)
            p("M-51 -27Q-36 -9 0 -13T55 -24L52 -1L-53 3Z", trim)
        if i == 2:
            p("M-84 -7L-11 -69H12L85 -7Q0 13 -84 -7Z", boot)
            p("M-75 -10Q0 6 75 -10", s=cloth, w=9)
            circle(0, -70, 9, gold)
        if i == 3:
            p("M-52 -11Q-65 -78 8 -71Q75 -56 44 4L71 106L22 81L30 0Z", ivory)
            p("M-39 -42Q14 -47 49 -7M-42 -22Q0 -13 38 -45", s=trim, w=7)
            p("M-41 25Q1 12 32 33L19 77L-35 62Z", dye)
        if i == 4:
            p("M-44 -22L-31 -60L7 -69L34 -57L47 -20L40 16L19 -32L-42 -5Z", gold)
            p("M-45 -21L46 -31V-12L-46 -5Z", dye)
        if i == 5:
            p("M-48 -4Q-53 -51 0 -76Q55 -58 48 0L45 53L26 32L25 -7Z", steel)
            p("M-40 -12H35M-2 -64V-8", s=gold, w=7)
        if i == 6:
            for a in range(-3, 4):
                g(f"rotate({a * (7 if side else 19)})")
                p("M-2 -45L-15 -84L-4 -132L10 -103L12 -78Z", dye if a % 2 else trim)
                end()
            p("M-49 -23H47V-3H-49Z", cloth)
            circle(0, -12, 16, gold)
        if i == 7:
            p("M-49 -1L-39 -48L-8 -61L34 -51L52 -3H-51Z", steel)
            p("M-55 -15H54", s=boot, w=10)
            circle(-10, -16, 14, gold)

    def horse(side, back):
        brown = "#935635"
        if side:
            for x in (-145, -103, 91, 151):
                g(f"translate({x} 0)")
                p("M-25 269L-15 390L-29 470L-4 487L15 389L29 258Z", brown)
                p("M-34 462H-1L-3 487H-54Z", ink)
                end()
            p("M146 179Q225 129 249 290L272 400L221 346L183 247Z", boot)
            p(
                "M-276 46L-279 -9L-251 14Q-196 -30 -136 98Q-59 186 104 156Q206 120 194 220L186 296L115 333L48 296Q-19 333 -138 308Q-190 298 -205 208L-230 104L-298 177L-326 145Z",
                brown,
            )
            p("M-253 13Q-186 -31 -120 84L-52 136L-179 120Z", boot)
            p("M-302 97L-269 134M-269 46Q-197 205 0 71", s=gold, w=7)
            circle(-274, 64, 8, ink)
            p("M-146 129L123 140L130 260L-102 245Z", cloth)
            p("M-97 224L121 231", s=gold, w=12)
        else:
            for x in (-1, 1):
                g(f"scale({x} 1)")
                p("M12 268H87L72 480H30Z", brown)
                p("M28 460H78L85 489H23Z", ink)
                end()
            p("M-109 141Q0 71 109 141Q141 289 56 337L-55 337Q-137 311 -109 141Z", brown)
            if back:
                p("M-34 202Q-12 329 -55 403L18 423Q50 236 34 202Z", boot)
            else:
                p("M-52 52L-67 6L-31 28H32L70 6L57 69L23 213H-27Z", brown)
                p("M-16 28H19V200H-16Z", ivory)
                p("M-43 151H39M-57 63H53", s=boot, w=9)
                for x in [-1, 1]:
                    circle(x * 35, 82, 8, ink)

    for col, (center, name) in enumerate(((265, "正  面"), (720, "侧  面"), (1175, "背  面"))):
        txt(center - 30, 884, name)
        side, back = col == 1, col == 2
        mounted = i == 1
        g(f"translate({center} {498 if mounted else 429}) scale({0.67 if mounted else 1})")
        if mounted and side:
            horse(True, False)
        q = 21 if side else 48
        for sign in [-1, 1]:
            g(
                f"translate({sign * (106 if mounted and not side else q)} 0) scale({1 if side else -sign} {0.76 if mounted else 1})"
            )
            if side:
                p("M-39 122H29L12 237L23 338H-23L-41 228Z", cloth)
            else:
                p("M-41 120H32L25 277L21 348H-27L-36 225Z", cloth)
            if i in (3, 6):
                p("M-28 263H25L17 369L24 394L-52 393L-27 365Z", skin)
                p("M-55 386H25V403H-59Z", boot)
                p("M-42 375L-5 392M-27 346L22 363M-24 366L21 337", s=dye, w=9)
                if i == 3:
                    p("M-34 229H34L25 290L-28 277Z", ivory)
                else:
                    p("M-32 248H26L21 283H-28Z", gold)
            else:
                p("M-32 240H35L24 341L27 384Q31 404 9 404H-51Q-68 390 -28 357Z", boot)
                if i in (0, 5):
                    p("M-35 259L-4 241L29 255L19 342L-8 354L-30 338Z", steel if i == 0 else trim)
                    p("M-6 253V343", s=ivory, w=4)
                    for y in (266, 324):
                        circle(10, y, 4, gold)
                if i == 1:
                    p("M-35 230L35 244L29 270L-31 258Z", trim)
                    p("M-41 380L27 375M-27 341H24", s=gold, w=6)
                if i == 2:
                    p("M-33 249H31L-33 281L23 311L-25 341", s=trim, w=6)
                if i == 4:
                    p("M-40 247L-27 231L-16 244L5 234L31 239L36 283L18 278L8 291L-2 277L-31 287Z", trim)
                    p("M-27 313H22", s=ink, w=12)
                if i == 7:
                    p("M-40 371L4 365L8 399H-55Z", steel)
                    for y in (257, 287, 317):
                        p(f"M-27 {y}H24", s=trim, w=9)
                        circle(6, y, 5, gold)
                p("M-49 397H19", s=ink, w=7)
            end()
        if mounted and not side and back:
            horse(False, True)
        g("translate(0 -52)" if mounted else "translate(0 0)")
        g("translate(0 0)")
        if side:
            p("M-30 -60Q-73 -32 -65 11L-42 81L-68 176L-31 202L29 187L76 197L44 73L58 -22Q49 -64 -30 -60Z", cloth)
            p("M-33 -55L-21 55L-46 182L-69 175L-41 86L-66 1L-61 -32Z", dye)
            p("M33 -47L55 -26L45 82L75 190L38 181L20 82Z", dye)
            p("M-49 70L48 83L54 106L-57 97Z", boot)
            p("M-34 -32L42 73", s=boot, w=11)
            if i == 4:
                p("M-59 -38L-27 -77L33 -73L70 -46L30 -17L6 -21L-9 -9Z", trim)
            if i == 7:
                p("M-49 95L-75 190L-61 210L-36 103Z", boot)
        else:
            p("M-79 -43L-46 -62H48L85 -44L64 84L97 172L39 207L0 172L-40 207L-97 175L-64 88Z", cloth)
            p("M-77 -42L-16 -10L0 185L-37 191L-45 17Z", dye)
            p("M76 -40L40 -12L35 191L5 175L14 0Z", dye)
            if i in (0, 2, 5, 7):
                for row in range(5):
                    p(f"M-55 {row * 15}q55 15 109 0", s=trim, w=4)
                    for x in range(-45, 50, 18):
                        circle(x, row * 15 + 3, 2, gold)
            p("M-53 -42L74 88", s=boot, w=18)
            p("M-70 74H67L71 102H-71Z", boot)
            p("M-18 73H13V100H-18Z", gold)
            if i in (0, 7):
                p("M-46 104H49L41 221L-41 213Z", boot)
                p("M-37 191L35 197", s=trim, w=6)
            if i == 4:
                p("M-109 -44L-45 -89H47L108 -37L71 -19L55 -25L14 0L-17 -16L-53 -9Z", trim)
        end()
        if mounted and not side and not back:
            horse(False, False)
        for sign in [1] if side else [-1, 1]:
            g(f"translate({0 if side else sign * 84} 0) scale({-1 if side else sign} 1)")
            p("M-17 -46Q26 -75 39 -25L59 58L48 112L6 105L9 65L-22 7Z", cloth)
            p("M-19 -36Q21 -76 38 -28L41 -3L-16 2Z", trim if i not in (0, 5, 7) else steel)
            p("M10 43L59 34L53 94L7 99Z", boot)
            p("M13 56L49 51M12 88L51 82", s=gold, w=5)
            p("M12 97L48 95L48 126L21 134L11 122Z", skin)
            end()
        g("translate(0 -109)")
        head(side, back)
        end()
        if i == 2:
            g(f"translate({-58 if side else 61 if not back else -61} 95)")
            pack(back)
            end()
        if i in (0, 1, 4, 6, 7) and (side or back or i == 6):
            if i in (1, 6):
                if mounted:
                    g("translate(104 191)" if side else "translate(112 124)")
                else:
                    g("translate(-63 136)" if side else "translate(-115 147)" if back else "translate(115 147)")
            else:
                g("translate(78 18)" if side else "translate(0 6)")
            pack(back)
            end()
        if not side or i not in (3, 4, 5):
            g(
                f"translate({-38 if side else 112 if back else -112} 108) rotate({(8 if back else -8) if i in (0, 1, 5, 6) else (-6 if back else 6)})"
            )
            club()
            end()
        if i in (3, 4, 5):
            if side:
                g("translate(-82 84)")
                p("M38 -23H-6V27H38", s=boot, w=9)
                p(
                    "M-22 -139L-9 -159L0 -125V140L-8 170L-23 148Z" if i == 5 else "M-15 -77L0 -72V72L-15 77L-32 0Z",
                    dye,
                )
                p("M-19 -18L-42 -7V8L-19 19Z", gold)
                if i == 3:
                    circle(-14, 86, 9, gold)
            else:
                g(f"translate({-106 if back else 106} 84) scale(.91)")
                shield(back)
            end()
        end()
        end()
    return "".join(b) + "</g></svg>"


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    for i, kit in enumerate(kits):
        (out / (kit[0] + ".svg")).write_text(design(i), encoding="utf8")
