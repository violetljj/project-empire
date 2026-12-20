"""Red Iron borough — the common measure.

The market weighs the ore, the workshops change it into tools and the town
hall watches over the balance. Everything runs on muscle, water and gravity.
"""
from math import cos, pi, sin

from ironforge_guild_works import (
    bank, entry, flue, hearth, hood, implement_rack, lamp, millrace, oriel, pan, pennant,
    shed, tub, wheel,
)


def canopy(k, x, y, z, w, d, colour="madder"):
    """Back edge is at y, apron faces the street."""
    for s in (-1, 1):
        px = x+s*(w*.5-.026)
        k.beam((px, y-d, .047), (px, y-d, z-.12), .051, .051, "oak")
        k.beam((px, y-d, z-.16), (px, y+.08, z), .034, .042, "cut")
        k.box((px, y-d, .101), (.087, .087, .11), "sill")
    k.cloth((x, y-d/2, z), w, d, .145, .049, colour, "honey")


def lintel(k, x, y, z, w, height):
    """Carpenter's braces under the projecting floor."""
    k.box((x, y, z), (w, .112, .087), "oak")
    for s in (-1, 1):
        u = x+s*(w/2-.05)
        k.box((u, y, z-height/2), (.087, .089, height), "tar")
        k.beam((u, y, z-height*.38), (x+s*w*.19, y, z-.02), .064, .058, "cut")


def counter(k, x, y, w):
    k.box((x, y, .191), (w-.042, .231, .295), "oak")
    for h in (.1, .28):
        k.box((x, y, h), (w, .254, .033), "tar")
    k.box((x, y, .347), (w+.036, .297, .048), "cut")
    # Short billets in two offset ranks.
    for i in range(5):
        k.box((x+(i%3-1)*w*.21, y-.014+.029*(i//3), .398+.05*(i//3)),
              (w*.189, .167, .05), "iron" if i < 3 else "sill")


def anvil(k, x, y):
    k.drum((x, y, .047), .124, .094, .211, 7, "oak")
    k.drum((x, y, .21), .106, .106, .027, 7, "iron")
    k.box((x, y, .279), (.133, .135, .074), "tar")
    k.extrude([(x+u, y+.067, h) for u, h in
               ((-.067, .309), (.102, .309), (.141, .391), (-.172, .383))],
              (0, -.134, 0), "iron")


def exchange(k):
    """Three working bays: mill race / assayer's counter / assay furnace."""
    bank(k, .13, .278, 2.04, 1.654, 1.27, "plaster", .443)
    hood(k, .11, .235, 1.259, 2.314, 2.19, .973, lean=.107, patched=True)
    # West waterwheel with a stone runnel cutting back beneath the eaves.
    for a in (-1.402, -.941):
        k.box((a, .093, .111), (.092, 2.06, .144), "stone")
    k.box((-1.17, .091, .061), (.398, 2.039, .034), "copper")
    wheel(k, -1.149, .089, .653, .548)
    millrace(k)
    shed(k, -.597, -.064, 1.10, .898, 1.628, .561, "slate")
    for v in (-.55, .68):
        k.beam((-.917, v, .436), (-.917, v, 1.21), .075, .084, "oak")
    oriel(k, -.892, .862, .851, .329, .337, True)
    # The hoods only share a wall; the hot bay comes forward into the yard.
    bank(k, .686, -.485, 1.173, .988, 1.031, "brick", .396)
    hood(k, .682, -.449, 1.02, 1.461, 1.307, .701,
         cross=True, tile="slate", lean=-.046)
    hearth(k, .667, -.981, .981)
    k.window(.745, -1.089, 1.109, .209, .293, "cut")
    anvil(k, .316, -1.333)
    k.pot(1.22, -1.242, .048, .126, .213, "sill")
    entry(k, -.342, -.556, .477, .729)
    implement_rack(k, -.708, -.582, .741, .306)
    canopy(k, -.462, -.552, 1.032, .974, .74)
    counter(k, -.441, -1.074, .486)
    tub(k, -.806, -1.137, .128)
    tub(k, -1.147, -1.179, .172)
    k.crate(1.258, .813, .047, .278, .338, .321)
    for i in range(3):
        k.beam((1.192+i*.067, .653, .388), (1.18+i*.067, .969, .388),
               .065, .057, "sill" if i == 1 else "iron", True)
    lamp(k, .079, -1.143, .987)
    # A high dormer looks out over the weighing arm.
    bank(k, .689, .212, .681, 1.019, 1.96, "plaster", 1.547, 1.132)
    hood(k, .692, .182, 1.94, .925, 1.185, .437, True, "coal", -.028)
    k.window(.669, -.326, 1.623, .271, .266, "oak")
    flue(k, -.57, .16, 1.316, 2.78, .309)
    flue(k, -.714, .879, 1.261, 2.514, .239)
    # A triangular timber derrick: no motor, the ore is weighed by gravity.
    k.beam((1.021, -.661, 1.031), (1.021, -.661, 2.172), .131, .128, "oak")
    k.beam((.822, -.275, 1.934), (1.273, -1.328, 2.259), .114, .111, "cut", True)
    k.beam((1.019, -.665, 1.332), (1.232, -1.198, 2.193), .095, .112, "oak")
    k.beam((.379, -.529, 1.58), (1.014, -.664, 2.013), .068, .089, "tar")
    k.box((1.25, -1.293, 2.242), (.157, .092, .163), "iron")
    k.beam((1.187, -1.302, 2.235), (1.357, -1.302, 2.235), .116, .116, "gold", True)
    k.beam((1.248, -1.291, 2.302), (.831, -.276, 2.054), .022, .022, "tar")
    k.beam((1.018, -.657, 1.993), (1.227, -1.067, 2.147), .053, .071, "tar")
    pan(k, 1.247, -1.292, 2.208, .638, .172)
    pennant(k, -.887, -1.336, .867, .247, .381)


def passage(k, stage):
    """The ore carriers pass under a real vault, not a painted gate."""
    radius, head = .552, .747
    front, back, deck = -.971, 1.196, 1.335

    def side(j):
        a = (1-j/9)*pi
        return radius*cos(a), head+.452*sin(a)

    # The spandrels share one deck. Build only their visible faces and soffit;
    # the stone piers already close the ends of the vault.
    k.panel([(-radius, front, deck), (radius, front, deck),
             (radius, back, deck), (-radius, back, deck)], "stone")
    for i in range(9):
        ax, az = side(i)
        bx, bz = side(i+1)
        for y, wind in ((front, 1), (back, -1)):
            k.panel([(ax, y, az), (bx, y, bz), (bx, y, deck), (ax, y, deck)][::wind], "stone")
        k.panel([(ax, front, az), (ax, back, az), (bx, back, bz), (bx, front, bz)], "stone")
    k.arch((0, -.972, head), radius, .153, .286, "quarry", 9, .452)
    k.box((0, -1.108, 1.292), (.21, .134, .211), "sill")
    for s in (-1, 1):
        x = s*1.089
        bank(k, x, .241, 1.082, 1.984, 1.402+stage*.19, "brick", .611)
        k.box((s*.698, -.912, .395), (.31, .347, .719), "stone")
        for h in (.12, .724):
            k.box((s*.698, -.922, h), (.346, .432, .118), "sill")
        # Four long bearing stones point the way in; the middle stays open.
        for i in (0, 1):
            k.box((s*.4, -1.656+i*.839, .053), (.187, .617, .025), "quarry")


def civic_balance(k, y, z):
    """A working balance. Its two dishes hang just outside the carriageway."""
    k.beam((0, -.704, z-.01), (0, y, z+.12), .129, .176, "oak", True)
    k.beam((0, -1.052, 1.339), (0, y, z+.09), .083, .107, "tar")
    k.beam((-.997, y, z-.121), (.997, y, z+.121), .089, .111, "cut", True)
    k.beam((0, y+.104, z+.012), (0, y-.113, z+.012), .199, .217, "iron", True)
    for s in (-1, 1):
        k.box((s*.935, y, z+s*.116), (.086, .116, .136), "iron")
        pan(k, s*.922, y, z+s*.112, .614+s*.062, .188)
    pennant(k, 0, y-.123, z-.11, .321, .517)


def bell(k, x, y, z, r):
    """A flared cast bell: shoulder, sound bow, clapper and oak headstock."""
    k.box((x, y, z), (r*2.45, .131, .112), "tar")
    k.drum((x, y, z-r*.452), r*.562, r*.269, r*.453, 10, "gold")
    k.drum((x, y, z-r*1.114), r*.692, r*.56, r*.664, 10, "clay")
    k.drum((x, y, z-r*1.459), r, r*.699, r*.346, 10, "gold")
    k.drum((x, y, z-r*1.56), r*1.021, r, r*.106, 10, "clay")
    k.drum((x, y, z-r*1.82), r*.169, r*.201, r*.271, 6, "iron")


def belfry(k, stage):
    floor = (1.361, 2.023, 2.312)[stage]
    top = (1.993, 2.819, 3.298)[stage]
    w = (1.039, 1.124, 1.252)[stage]
    if not stage:
        # The first measuring lodge keeps records in the low attic.
        bank(k, 0, -.431, .946, 1.341, 1.959, "plaster", 1.487, 1.335)
        k.window(.013, -1.114, 1.555, .51, .274)
    else:
        bank(k, 0, -.486, w-.132, 1.311, floor, "plaster", 1.518, 1.328)
        k.window(.008, -1.159, 1.572, .592, floor-1.666, "cut")
        k.box((0, -.501, floor), (w+.158, 1.582, .117), "tar")
        for a in (-1, 1):
            x = a*(w*.5-.079)
            for v in (-1.119, -.089):
                k.beam((x, v, floor), (x, v, top), .117, .134, "oak", True)
                k.box((x, v, floor+.141), (.167, .176, .189), "cut")
            k.beam((x, -1.091, floor+.059), (x, -.099, top-.06), .069, .078, "oak")
        lintel(k, 0, -1.132, top-.045, w-.025, top-floor-.07)
        bell(k, 0, -.916, top-.089, .339 if stage == 1 else .42)
    if stage == 2:
        # Lantern and shutters of the night shift, above the open bell stage.
        k.box((0, -.515, top), (1.363, 1.631, .136), "tar")
        k.roof((0, -.512, top+.059), 1.591, 1.741, .367, "slate", "iron", .475)
        k.box((0, -.551, 3.604), (.722, .856, .503), "oak")
        for s in (-1, 1):
            k.window(s*.154, -.993, 3.602, .208, .175, "cut")
        hood(k, 0, -.552, 3.83, 1.032, 1.154, .531, True, "coal", -.042)
    else:
        hood(k, 0, -.504, top, w+.226, 1.582, .664, True, "slate", .011)


def town(k, stage):
    """Weighhouse -> bell court -> royal assay office, built round the same gate."""
    passage(k, stage)
    eave = (1.761, 1.947, 2.198)[stage]
    bank(k, 0, .323, 3.124, 1.88, eave, "plaster", 1.454, 1.33)
    hood(k, 0, .333, eave-.014, 3.583, 2.275, .58+.162*stage, tile="coal")
    flue(k, -.98, .74, 1.626, (2.69, 3.15, 3.64)[stage], .329+.026*stage)
    if stage:
        flue(k, -1.423, .54, 1.668, 2.774+.291*(stage-1), .247, False)
    for a in (-1, 1):
        k.window(a*1.082, -.641, 1.516, .521, eave-1.62, "oak")
    # West: the communal fire and a charcoal bin under a short return.
    bank(k, -1.276, -.684, .856, 1.311, 1.071, "brick", .393)
    hood(k, -1.266, -.638, 1.058, 1.114, 1.658, .559, True, "slate", .055)
    hearth(k, -1.262, -1.342, .828)
    oriel(k, -1.63, .558, 1.019, .513, .381, True)
    tub(k, -1.742, -1.572, .161)
    k.crate(-1.818, -.881, .047, .238, .259, .245)
    # East: an outdoor yard becomes a two-storey assayer's office.
    if stage == 2:
        bank(k, 1.314, -.582, .921, 1.364, 1.947, "plaster", 1.02)
        hood(k, 1.302, -.571, 1.926, 1.213, 1.674, .716, True, "slate", -.081)
        k.door(1.299, -1.271, .048, .487, .751)
        k.window(1.306, -1.283, 1.191, .446, .516, "oak")
        shed(k, 1.329, -1.356, .886, 1.046, .477, .104)
        pennant(k, 1.652, -1.414, 1.951, .277, .493)
    else:
        k.door(1.266, -.768, .047, .485, .746)
        canopy(k, 1.312, -.767, .975, .889, .598, "madder")
        counter(k, 1.325, -1.198, .614)
        if stage:
            shed(k, 1.26, -.856, 1.289, 1.09, .887, .304)
            lintel(k, 1.277, -1.227, 1.294, 1.017, 1.254)
    k.crate(1.665, -1.643, .047, .361, .375, .342)
    k.crate(1.704, -1.637, .389, .216, .226, .211)
    belfry(k, stage)
    civic_balance(k, -1.742, 2.015+.124*stage)


def build(k, role, variant):
    if role == "market":
        exchange(k)
    elif role == "house":
        import ironforge_lane
        ironforge_lane.build(k, variant)
    else:
        town(k, ("dark", "feudal", "castle").index(variant))
