"""Stratified cut sheets. Draw at 1:3.3 for an adult 1.8 m figure."""

from pathlib import Path
import json
import sys
from codex_sun import concepts, roll

ink, skin, maize, gold, jade, clay, linen, blue = (
    "#212d32",
    "#995631",
    "#e3ac48",
    "#f1c974",
    "#13796e",
    "#a83f22",
    "#f2e1b9",
    "#2d4c8c",
)
base = dict(
    豹纹="url(#rosettes)",
    翡翠=jade,
    赭红=clay,
    靛青=blue,
    玉米="#c48434",
    白棉=linen,
    玄黑=ink,
    沙麻="#bb8958",
)
step = "M-24 0h12v-8H0v-8h12V-8H5v8h19"


def path(d, c="none", stroke=ink, w=1.5, move=""):
    return f'<path stroke-linejoin="round" stroke-linecap="round" fill="{c}" d="{d}" stroke="{stroke}" stroke-width="{w}" transform="{move or "translate(0)"}"/>'


def oval(x, y, w, h, c, s="none"):
    return f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{c}" stroke="{s}" stroke-width="1.6"/>'


def label(x, y, s, n, c=ink, b=500):
    return f'<text x="{x}" y="{y}" style="font-weight:{b};font-size:{n}px" fill="{c}">{s}</text>'


def group(tr, *shapes):
    return '<g transform="' + tr + '">' + "".join(shapes) + "</g>"


def plume(length, c, theta=0):
    return group(
        f"rotate({theta}) scale({length / 100:.3f})",
        path("M0 0 Q-20 -77 -2 -100 Q14 -79 9 -48 L5 -40 L9 -44 Q9 -20 0 0Z", c, ink, 1.2),
        path("M0 -2 Q-4 -66 -2 -88", "none", linen, 1),
    )


def emblem(r):
    feather = r.crown == "豹"
    n = 21 if feather else (12 if r.crown == "鹰" else 8)
    f = oval(0, 0, 60, 60, clay if feather else blue, ink)
    if feather:
        f = (
            "".join(
                group(f"translate({i * 10} 32)", plume(93 - abs(i) * 9, jade, 180 - 4 * i))
                for i in range(-4, 5)
            )
            + f
        )
    f += oval(0, 0, 55, 55, "none", gold)
    for i in range(n):
        f += group(
            f"rotate({360 * i / n:.2f})",
            plume(55, jade) if feather else path("M-7 -19 L0 -52 8 -20Z", gold),
        )
    return f + oval(0, 0, 22, 22, maize, ink) + oval(0, 0, 15, 15, gold, ink) + oval(0, 0, 8, 8, clay)


def head(r):
    cloth = base[r.ground]
    hair = path("M-29 28 Q-35 -36 0 -33 Q34 -33 31 29 L11 28 L-21 34Z", ink)
    face = path("M-24 1 L-17 -14 17 -14 24 1 18 28 6 37 -7 37 -18 27Z", skin)
    face += path("M-15 7 L-5 9 M5 9 L15 7 M0 12 L-3 18 L2 18 M-5 25 L5 25", w=2.7)
    for s in [-1, 1]:
        if r.crown not in ("发", "巾"):
            face += oval(24 * s, 23, 5, 7, gold, ink) + oval(24 * s, 23, 2, 3, jade)
    crest = ""
    for i in range(r.plumes):
        a = (i - (r.plumes - 1) * 0.5) / (r.plumes + 1) * 150
        crest += group(
            "translate(0 -10)",
            plume(
                (99 if r.crown == "日" else 77 if r.crown in ("鹰", "月") else 55) - abs(a) * 0.24,
                jade if i % 2 == 0 else "#44a995" if r.crown != "月" else ink,
                round(a, 1),
            ),
        )
    if r.crown == "豹":
        for s in [-1, 1]:
            face += oval(26 * s, -25, 12, 12, cloth, ink) + oval(26 * s, -25, 7, 8, ink)
        face += path("M-35 17 Q-40 -38 0 -35 Q40 -38 35 17 L14 -1 L-14 -1Z", cloth)
        for s in (1, -1):
            face += group(
                f"scale({s} 1)",
                path("M9 -17 L24 -22 L18 -13Z", ink),
                path("M12 -3l8 1 -6 15Z", linen),
                oval(11, -7, 9, 6, linen, ink),
            )
        face += path("M-8 -12 Q0 -16 8 -12 L2 -6 H-2Z", ink)
    elif r.crown == "鹰":
        face += path("M-34 11 Q-34 -30 0 -31 T34 11 L23 4 L13 -1 -12 -1 -24 4Z", maize)
        face += path("M-11 -10 L-19 -14 -13 -6 M11 -10 L19 -14 13 -6", ink)
        face += path("M-13 -5 Q0 -12 13 -5 L0 6Z", gold)
    elif r.crown != "发":
        face += path("M-30 3v-16h60V3 Q0 -4 -30 3Z", blue)
        if r.crown in ("阶", "日", "月"):
            face += path("M-30 -11 V-23 H-17 V-33 H-8 V-39 H8 V-33 H17 V-23 H30 V-11Z", gold)
            face += oval(0, -16, 10, 10, jade, ink) + oval(0, -16, 5, 5, gold)
        if r.crown == "兜":
            face += path("M-30 -8 Q0 -49 30 -8Z", maize) + path("M-32 -7H32", w=5)
    return crest + hair + face


def implement(r):
    if r.role == "Warden":
        teeth = 8 if r.crown != "鹰" else 5
        x = path("M0 43V-15", "none", ink, 11) + path("M0 41V-26", "none", "#643519", 7)
        for i in range(teeth):
            for s in (1, -1):
                x += path(
                    "M9 0 L17 0 L21 12 L18 18 L9 17Z",
                    ink,
                    "#b57844",
                    0.8,
                    f"translate(0 {-20 - 20 * (i + 1)}) scale({s} 1)",
                )
        lo = -25 - 20 * teeth
        return (
            x
            + path(f"M-10 {lo}H10V-12L0 -5 -10 -12Z", "#873e21")
            + path(f"M0 {lo + 5}V-18", "none", gold, 1.6)
        )
    if r.role in ("Archer", "Arbalest"):
        b = (
            path("M-25 -168 Q42 -15 -25 168", "none", ink, 9)
            + path("M-25 -168 Q42 -15 -25 168", "none", "#c18241", 5)
            + path("M-25 -168 V168", "none", ink, 1.6)
        )
        return (
            b
            if r.role == "Archer"
            else group("rotate(35) scale(.51)", b, path("M-85 0H52", "none", skin, 23))
        )
    if r.role == "Order":
        return (
            path("M0 206V-270", w=8)
            + path("M2 -258h100v128l-50 -15 -50 15Z", blue)
            + oval(52, -201, 30, 30, linen)
            + path("M52 -225V-177M28 -201H76", "none", clay, 11)
        )
    if r.role == "Petard":
        return (
            path("M-36 -61 Q-46 -10 -36 58H36Q46 -10 36 -61Z", skin)
            + path("M-36 -46H36 M-40 -13H40 M-39 27H39 M-37 50H37", "none", maize, 6)
            + path("M4 -60q5 -33 29 -29", "none", clay, 4)
        )
    if r.part == "captive":
        return path("M-13 -30 Q-49 2 -23 27 C-7 68 58 -8 13 -30Z", "none", "#b47838", 7) + oval(
            0, -28, 28, 10, "none", ink
        )
    if r.role in ("Levy", "Pioneer", "Civic"):
        return (
            path("M0 66V-99", "none", ink, 9)
            + path("M-37 -102 Q-3 -128 40 -90 L41 -72 -1 -88 -39 -88Z", "#505156")
            + path("M-7 -102L7 -88M-5 -89 L7 -101", "none", maize, 4)
        )
    length = {"Spear": 246, "Friar": 214, "Skirmisher": 185, "Regent": 114}[r.role]
    return group(
        f"translate(0 {-length})",
        path(f"M0 0V{length + 175}", "none", "#824425", 8),
        path("M0 0V36", "none", gold, 8),
        oval(0, -14, 29, 29, maize, ink) + oval(0, -14, 18, 18, jade, ink)
        if r.role in ("Friar", "Regent")
        else path("M0 12 L-13 -3 0 -62 13 -3Z", ink) + path("M0 6V-49", "none", "#768891"),
        path("M0 -29 L44 -2 L29 42 L8 20Z", ink) if r.stock == "Ji" else "",
    )


def figure(r):
    c = base[r.ground]
    y = int(202 - 285 * (r.hem - 0.5))
    x = oval(0, 354, 114, 9, "#ded2ba")
    for s in [-1, 1]:
        x += group(
            f"scale({s} 1)",
            path("M6 67 L50 58 Q65 114 48 191 Q64 240 41 322H18 L21 190 Q-2 122 6 67Z", skin),
            path("M15 240 L54 234 L43 324 H18Z", "#4c3a30"),
            path("M16 321H43 L63 348 Q55 353 17 350Z", skin),
            path("M20 243l26 32 -25 30 M49 244 L20 275 42 297 M22 339L46 328", "none", gold, 2.4),
        )
    if r.plumes > 1 and r.crown == "鹰":
        for i in range(-4, 5):
            x += group(f"translate({i * 14} -67)", plume(223 - 7 * abs(i), jade, 180 - 3 * i))
    x += path(f"M-48 48L{-66 - int(0.06 * y)} {y}Q0 {y + 17} {66 + int(0.06 * y)} {y}L48 48Z", c)
    x += path(f"M-26 50 L-30 {y + 18}H30L26 50Z", blue) + group(
        f"translate(0 {y})", path(step, stroke=gold, w=4)
    )
    x += path("M-22 -97 H22 L22 -70 72 -50 56 28 47 58H-47L-71 -50 -22 -70Z", skin if r.totem else c)
    for s in [-1, 1]:
        x += group(
            f"scale({s} 1)",
            path("M54 -52 Q93 -56 93 26 L101 83 78 86 61 32Z", skin),
            path("M71 48L94 41 102 79 80 86Z", maize if r.totem else "#49342b"),
            oval(94, 90, 12, 17, skin, ink),
        )
    x += (
        path("M-53 24H53V65L-53 64Z", blue)
        + path("M-51 31H51M-51 57H51", "none", maize, 3)
        + oval(0, 46, 16, 16, gold, ink)
    )
    if r.crown != "发":
        x += path(
            "M0 -66Q75 -77 96 -19L67 -25 54 -3 27 -15 0 -1 -27 -15 -54 -3 -67 -25 -96 -19Q-75 -77 0 -66Z", c
        )
        x += (
            path("M-52 -64 Q0 -9 52 -64", "none", gold, 11)
            + oval(0, -34, 20, 20, maize, ink)
            + oval(0, -34, 12, 12, jade, ink)
        )
    if r.totem:
        x += path(
            "M-43 -11Q-25 1 -6 -7M43 -11Q25 1 6 -7M-24 5L-4 8M24 5L4 8M0 -13V19", stroke="#713b28", w=2
        )
    x += group("translate(0 -115)", head(r))
    if r.role == "Warden":
        x += group("translate(104 49)", emblem(r))
    if r.part != "captive":
        x += group(
            "translate(0 66)"
            if r.role == "Petard"
            else "translate(-97 83) rotate(-30)"
            if r.role == "Warden"
            else "translate(-97 83)",
            implement(r),
        )
    x += path("M-104 83L-94 80 M-104 88L-94 85M-103 93L-93 90", "none", skin, 4)
    return x


def draw(folder, key, r, serial):
    page = [
        f'<svg width="1250" height="846" viewBox="0 0 1250 846" xmlns="http://www.w3.org/2000/svg"><title>{r.cn} — {key}</title>',
        """<defs><pattern id="rosettes" width="23" height="19" patternUnits="userSpaceOnUse">
        <rect width="23" height="19" fill="#d48a32"/><path stroke="#372315" stroke-width="3" fill="none" d="M2 8q0 -6 7 -5M13 5q3 7 -3 7M6 13l-3 -1M18 18q2 -5 6 -4"/><circle cx="8" cy="8" r="1.7" fill="#643315"/></pattern></defs>
        <rect width="1250" height="846" fill="#f5eee0"/><g font-family="Microsoft YaHei UI,Microsoft YaHei,sans-serif">
        <rect x="550" width="700" height="846" fill="#ede4d1"/><path d="M42 97H1207 M42 777H1207 M552 406H1207" fill="none" stroke="#cbb897" stroke-width="1.5"/>""",
        label(42, 56, "曦阳神国   /   " + r.cn, 28, ink, 700),
        label(580, 56, "SOLARIS    /    " + key.upper(), 19, jade, 700),
        label(1088, 56, f"{serial:02d}   /   16", 20, ink, 700),
        label(42, 135, "01   /   全身比例与色块", 16),
        label(583, 135, "02   /   冠饰", 16),
        label(912, 135, "03   /   " + r.weapon, 16),
        group("translate(284 442) scale(.89)", figure(r)),
        group("translate(710 310) scale(1.33)", head(r)),
        group(
            "translate(1069 281) rotate(34) scale(.432)"
            if r.role not in ("Warden", "Civic")
            else "translate(1001 314) rotate(26) scale(.79)",
            implement(r),
        ),
        group("translate(1118 255) scale(.88)", emblem(r)) if r.role == "Warden" else "",
        label(583, 453, "04   /   裁片与动作", 16),
        label(583, 510, r.note, 20, ink, 600),
        label(583, 557, r.grip, 19),
        label(583, 625, "05   /   材质", 16),
    ]
    for j, (name, color) in enumerate(
        [(r.ground, base[r.ground]), ("队色", blue), ("绿石", jade), ("金片", gold), ("黑曜石", ink)]
    ):
        x = 584 + 123 * j
        page += [path(f"M{x} 654h100v44h-100Z", color, "none"), label(x, 733, name, 15)]
    page += [
        label(42, 818, "着装设定     /     人体母模 V2", 15),
        label(583, 818, r.asset, 15, jade),
        "</g></svg>",
    ]
    svg = concepts / (key + "Design.svg")
    svg.write_text("\n".join(page) + "\n", encoding="utf8", newline="\n")
    return dict(
        key=r.asset,
        cn=r.cn,
        tag=key,
        draft=svg.resolve().as_posix(),
        pic=(folder / (key + "Front.png")).as_posix(),
        model=(folder / (key + ".blend")).as_posix(),
    )


if __name__ == "__main__":
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "F:/Atelier/Solar").resolve()
    dest.mkdir(exist_ok=True, parents=True)
    concepts.mkdir(exist_ok=True, parents=True)
    entries = [draw(dest, key, r, i) for i, (key, r) in enumerate(roll.items(), 1)]
    (dest / "Roster.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf8")
