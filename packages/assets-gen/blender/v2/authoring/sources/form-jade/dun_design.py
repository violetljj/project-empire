"""Dun / beast at the gate. One unit in the lacquer cartoon is 2.5 mm."""

from pathlib import Path

RED = "#b93722"
GOLD = "#d4a859"
BLACK = "#15222e"
IVORY = "#f3dfa9"
BLUE = "#276587"
# Mirror around the shield spine. Crown, brows, folded muzzle, fangs, waves.
PAINT = [
    (
        GOLD,
        [
            (6, -134),
            (48, -164),
            (87, -169),
            (64, -150),
            (85, -153),
            (46, -126),
            (45, -140),
        ],
    ),
    (
        RED,
        [
            (7, -108),
            (39, -120),
            (80, -144),
            (67, -114),
            (85, -120),
            (56, -89),
            (22, -81),
        ],
    ),
    (IVORY, [(18, -71), (64, -88), (54, -68), (31, -58)]),
    (
        GOLD,
        [(9, -51), (68, -66), (84, -88), (79, -47), (56, -24), (57, -46), (29, -33)],
    ),
    (
        RED,
        [
            (7, -33),
            (36, -22),
            (36, -9),
            (56, -5),
            (78, -26),
            (72, 0),
            (45, 16),
            (12, 2),
        ],
    ),
    (IVORY, [(23, 15), (44, 22), (33, 63), (29, 40)]),
    (GOLD, [(66, 12), (80, 5), (75, 55), (51, 70), (51, 46)]),
    (RED, [(5, 16), (24, 65), (63, 95), (78, 77), (58, 122), (12, 100)]),
    (GOLD, [(11, 113), (59, 139), (85, 118), (77, 148), (49, 164), (11, 139)]),
    (RED, [(12, 152), (49, 176), (81, 162), (70, 180), (29, 193)]),
]


def design(folder):
    glyph = "".join(
        f'<polygon fill="{color}" points="' + " ".join(f"{x},{y}" for x, y in poly) + '"/>'
        for color, poly in PAINT
    )
    plate = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1440" height="1000">
    <defs>
    <linearGradient id="gun"><stop stop-color="#141e2c"/><stop offset=".48" stop-color="#435465"/><stop offset="1" stop-color="#1f2838"/></linearGradient>
    <pattern id="plate" width="19" height="23" patternUnits="userSpaceOnUse"><path d="M0 0H19V20L10 23L0 20Z" fill="url(#gun)" stroke="#0a121a"/><circle fill="{GOLD}" r="2" cx="9" cy="9"/><path d="M3 17L7 19M12 19L16 17" stroke="{RED}" stroke-width="2"/></pattern>
    <g id="eye">{glyph}<circle cx="39" cy="-73" r="9" fill="{BLACK}"/><circle cx="39" cy="-73" r="4" fill="{RED}"/></g>
    <g id="dun"><path fill="{BLACK}" stroke="{RED}" stroke-width="10" d="M-99 -187L-71 -205L0 -216L71 -205L99 -187V165L67 208H-67L-99 165Z"/>
    <path fill="none" stroke="{GOLD}" stroke-width="2" d="M-94 -185L-69 -200L0 -210L69 -200L94 -185V164L64 202H-64L-94 164Z"/>
    <use xlink:href="#eye"/><use xlink:href="#eye" transform="scale(-1 1)"/>
    <path d="M0 -192L18 -165L0 -136L-18 -165ZM0 -116L12 -68L0 -47L-12 -68ZM0 47L13 82L0 119L-13 82Z" fill="{GOLD}"/>
    <circle r="22" cy="-15" fill="url(#gun)" stroke="{GOLD}" stroke-width="6"/><circle r="9" cy="-15" fill="{GOLD}"/></g>
    <g id="arm" stroke="#141925" stroke-width="2"><path d="M4 611L105 570L143 684L126 838L51 845L32 713Z" fill="#40444a"/><path d="M43 711L148 691L136 835L182 859V878H43Z" fill="#312522"/><path d="M47 726L140 713L124 811L61 825Z" fill="url(#plate)" stroke="{RED}" stroke-width="6"/>
    <path d="M0 493L80 464L145 648L23 666L0 635" fill="{BLUE}"/><path d="M8 480L90 465L121 600L20 624Z" fill="url(#plate)" stroke="{RED}" stroke-width="6"/>
    <path d="M79 282L137 288L183 465L128 493L89 417Z" fill="{BLUE}"/><path d="M88 260Q131 230 157 286L181 369L93 373Z" fill="url(#plate)" stroke="{RED}" stroke-width="6"/>
    <path d="M73 274L115 241L157 251L180 291L129 277Z" fill="url(#gun)" stroke="{GOLD}" stroke-width="4"/></g>
    <g id="dao"><path d="M0 -14L337 -14L408 -13L354 10L0 14Z" fill="#72828e" stroke="{BLACK}" stroke-width="2"/><path d="M4 5L350 3L399 -10L354 10L4 14Z" fill="#fffef7"/><path d="M-91 -8H1V8H-91Z" fill="#552a22"/><path d="M-88 0H-3" stroke="{RED}" stroke-width="16" stroke-dasharray="6"/><ellipse rx="7" ry="26" fill="{GOLD}"/><circle r="17" cx="-108" stroke="{GOLD}" fill="none" stroke-width="9"/></g>
    </defs>
    <rect width="1440" height="1000" fill="#e8dfcb"/><path d="M45 92H1395M45 912H1395M711 123V878" stroke="#967647"/><circle cx="337" cy="431" r="255" fill="#cec5af"/>
    <g fill="{BLACK}" font-family="Microsoft YaHei, sans-serif"><text x="48" y="66" font-size="37" letter-spacing="6">玄曜皇朝　重盾剑士</text><text x="1095" y="64" font-size="22" letter-spacing="4">JADE　/　DUN　 05</text>
    <text x="1192" y="179" font-size="38">饕餮</text><text x="1195" y="224" font-size="21">朱漆勾眉</text><text x="1195" y="259" font-size="21">蚌白留睛</text><text x="1195" y="294" font-size="21">铜鼻衔环</text>
    <text x="1195" y="509" font-size="21">弧木包沿</text><text x="1195" y="544" font-size="21">内执竖握</text>
    <text x="802" y="852" font-size="23">环首长刀　/　厚脊，偏锋，刃随斜劈</text>
    <text x="50" y="962" font-size="21" letter-spacing="4">束髻贯金簪　·　披膊扬角　·　玄札朱绦　·　前探立盾，开门劈落</text></g>
    <use xlink:href="#dun" transform="translate(963 404) scale(1.29)"/>
    <use xlink:href="#dao" transform="translate(940 768)"/>
    <g transform="translate(319 0)"><ellipse cx="30" cy="879" rx="248" ry="10" fill="#b7a98a"/>
    <use xlink:href="#arm"/><use xlink:href="#arm" transform="scale(-1 1)"/>
    <path fill="url(#plate)" stroke="{RED}" stroke-width="6" d="M-106 272L0 230L106 272L81 477H-81Z"/>
    <path d="M-94 256L72 365L87 333L-61 240Z" fill="{BLUE}" stroke="{GOLD}" stroke-width="3"/>
    <path d="M-96 449H96V481H-96Z" fill="#492722"/><circle cy="465" r="23" fill="{GOLD}"/>
    <path d="M-61 279L-52 171L52 171L61 279L0 261Z" fill="url(#plate)"/>
    <path d="M-32 181H32L25 250L0 258L-25 250Z" fill="#b47e5b"/><path d="M-24 212L-5 217M24 212L5 217M-13 240H13" stroke="#241811" stroke-width="5"/>
    <ellipse rx="26" ry="24" cy="138" fill="#20191b"/><path d="M-38 144H39" stroke="{GOLD}" stroke-width="6"/>
    <path d="M-64 195Q0 103 64 195L0 204Z" fill="url(#gun)" stroke="{GOLD}" stroke-width="4"/>
    <path d="M-172 419L-121 436L-144 507L-194 483Z" fill="url(#gun)" stroke="{GOLD}" stroke-width="4"/>
    <use xlink:href="#dao" transform="translate(-184 430) rotate(-108) scale(.76)"/>
    <ellipse cx="-172" cy="468" rx="21" ry="23" fill="#532f20"/>
    <use xlink:href="#dun" transform="translate(198 490) scale(1.06)"/></g></svg>"""
    (folder / "DunDesign.svg").write_text(plate, encoding="utf8")


if __name__ == "__main__":
    import sys

    design(Path(sys.argv[1]))
