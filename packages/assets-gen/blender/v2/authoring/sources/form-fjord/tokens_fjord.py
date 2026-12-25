"""The signs of office, blades and yokes. Offsets in illustration space."""

from math import cos, sin, tau


def mark(k, P, C, G, E):
    ink, pine, blue, pale, white = "#233039", "#193f4b", "#306188", "#a4bcc0", "#f4eacd"
    _rust, tan, pitch, amber = "#944634", "#87583d", "#453131", "#d1a55e"

    def detail():
        if k in ("Ulf", "Skald", "Hook", "Adze"):
            if k == "Ulf":
                P("M-23 -32Q59 -15 86 -71Q124 -13 97 112Q43 112 39 46Q35 26 -23 29Z", ink)
                P("M86 -71Q124 -13 97 112L73 98Q109 5 72 -49Z", pale)
            if k == "Skald":
                P("M-23 -28Q52 -25 74 -91Q125 0 79 96Q44 36 -50 24L-103 58 -71 -15Z", pine)
                P("M74 -91Q125 0 79 96L64 74Q98 12 59 -61Z", pale)
                P("M68 -49L28 -4 67 37 29 39", e=amber, w=7)
            if k == "Hook":
                P("M-8 -12L-9 -58 0 -108 14 -59 12 5Z", pale)
                P("M-19 -23L69 -24 94 -57Q113 19 77 74L47 36 -11 30Q-61 18 -89 65L-92 13 -71 -3Z", ink)
                P("M94 -57Q113 19 77 74L61 52Q89 19 74 -26Z", pale)
            if k == "Adze":
                P("M0 -16Q101 -4 109 50L27 18 -29 21 -89 42 -94 -49Z", ink)
                P("M-94 -49L-72 -34 -69 35 -89 42Z", pale)
            P("M-15 -31H12V28H-15Z", amber)
        if k in ("Ash", "Spray"):
            P("M-8 57Q-43 21 -2 -97Q38 26 7 57Z", pale)
            P("M0 -95L-4 57 -23 29Z", ink)
            P("M-13 55H12V76H-13Z", amber)
            if k == "Ash":
                P("M8 64Q28 49 102 67L69 78 99 97 7 88Z", blue)
        if k in ("Rim", "Spray"):
            if k == "Spray":
                return
            for r, c in [(112, ink), (106, amber), (103, tan), (94, blue)]:
                C(0, 0, r, c)
            for i in range(4):
                G(f"rotate({90 * i})")
                P("M0 0Q8 -72 70 -62Q8 -89 -18 -50L-19 0Z", white)
                E()
            C(0, 0, 35, pitch)
            C(0, 0, 27, pale)
            for j in range(16):
                C(round(99 * sin(j * tau / 16)), round(99 * cos(j * tau / 16)), 3, white)
        if k == "Keel":
            P("M-11 41L-11 -100Q29 -82 21 41Z", pale)
            P("M-31 39H34L31 53H-31Z", amber)
        if k == "Rook":
            P("M-9 -80H9V92L-24 105Z", tan)
            P("M-113 -14Q5 -99 117 -15L0 38Z", e=white, w=7)
            P("M-113 -14Q5 -99 117 -15", e=ink, w=19)
            P("M-113 -14Q5 -99 117 -15", e=pale, w=9)
            P("M0 33V-78", e=white, w=5)
        if k == "Pine":
            P("M0 -109V107", e=ink, w=3)
            P("M0 -109Q109 0 0 107", e=tan, w=11)
            P("M53 -26L53 26", e=pitch, w=14)
            P("M-98 0H92", e=tan, w=5)
            P("M74 -8L112 0 74 8Z", ink)
        if k == "Gull":
            P("M4 -94L107 -87 59 -23 98 56 4 46Z", blue)
            P("M10 -37L68 14M11 13L69 -37", e=white, w=16)
        if k == "Rune":
            C(0, 0, 69, amber)
            C(0, 0, 49, blue)
            P("M0 -44V46M-46 0H46", e=white, w=9)
        if k == "Jarl":
            P("M-7 59L-80 -39 -97 -98 -18 -55 11 -98 91 -38 22 -41 32 32Z", amber)
            C(13, -58, 7, ink)
        if k == "Tar":
            P("M-80 -83Q-98 0 -80 83H80Q98 0 80 -83Z", tan)
            for x in range(-60, 80, 34):
                P(f"M{x} -80V80", e=pitch, w=3)
            P("M-87 -55H88M-87 52H88", e=ink, w=21)
            P("M-55 -92L47 88M43 -90L-51 89", e=amber, w=7)
            P("M15 -80Q20 -111 48 -106", e=pitch, w=10)

    G("translate(805 736)")
    if k not in ("Rim", "Rook", "Pine", "Tar"):
        P("M-8 0H8V105H-8Z", pitch)
    detail()
    E()
    if k == "Rim":
        G("translate(464 573) scale(1.34)")
        detail()
        E()
        P("M193 601L51 433 118 554Z", pale)
        P("M136 608L195 559", e=amber, w=11)
    else:
        if k in ("Pine", "Rook", "Tar"):
            G(
                {
                    "Tar": "translate(315 568) scale(1.42)",
                    "Pine": "translate(439 559) scale(1.72) rotate(-43)",
                    "Rook": "translate(342 564) scale(1.42) rotate(69)",
                }[k]
            )
            detail()
            E()
        else:
            scale = 0.84 if k in ("Skald", "Ulf", "Adze", "Hook") else 0.91
            y = (
                304
                if k in ("Ash", "Gull", "Hook", "Rune", "Jarl", "Spray")
                else 356
                if k == "Skald"
                else 406
                if k == "Ulf"
                else 500
                if k == "Keel"
                else 460
            )
            G(f"translate(134 {y}) scale({scale})")
            h = (
                (916 - y) / scale
                if y == 304
                else 136
                if k == "Keel"
                else 404
                if k in ("Ulf", "Skald")
                else 342
            )
            P(f"M-10 -14H10V{h}H-10Z", tan)
            detail()
            E()
            P("M196 547L127 579 131 616 199 609Z", pitch)
            P("M142 587H164M142 603H161", e=amber, w=4)
            if k == "Spray":
                C(464, 572, 98, blue)
                C(464, 572, 85, tan)
                C(464, 572, 28, ink)
                C(464, 572, 23, pale)
