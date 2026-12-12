"""Working byres: rest bays, harness rails, shaded water, hay and open doors."""
from math import cos, sin, tau

from artisan_quarters_joinery import SIDES


def west_europe(k):
    # Keep the original slate, stone footing and the three arched surrounds.
    # Doors folded to half-height and the side wall cut through into stalls.
    for x in (-.79, 0, .79):
        k.box((x, -.758, .438), (.487, .072, .482), "oak")
        for i in SIDES:
            k.box((x, -.796, .438+i*.165), (.498, .049, .041), "cut")
        k.beam((x-.207, -.816, .273), (x+.207, -.816, .608), .031, .041, "tar")
        k.box((x, -.752, .676), (.517, .119, .051), "cut")
    k.box((0, .28, .292), (2.282, 1.984, .072), "tar")
    k.box((0, 1.231, .719), (2.321, .069, .817), "oak")
    k.box((0, -.734, 1.105), (2.345, .095, .102), "oak")
    for x in (-1.134, -.391, .391, 1.134):
        k.box((x, .212, .556), (.079, 1.91, .482), "oak")
        k.post(x, -.714, .289, 1.143, .091)
        k.rail((x, -.803), (x, 1.353), .775, "cut", .067)
    for s in SIDES:
        u = s*1.181
        k.box((u, .275, .531), (.091, 2.038, .368), "stone")
        k.box((u, .275, 1.037), (.121, 2.054, .136), "oak")
        for h in (.324, .699, .983):
            k.rail((u, -.758), (u, 1.334), h, "oak", .074)
        for i in range(5):
            y = -.699+i*.485
            k.post(u, y, .283, 1.139, .095)
            if i:
                k.beam((u+s*.043, y-.41, .353), (u+s*.043, y-.052, .666), .037, .051, "cut")
                k.box((u+s*.009, y-.239, .814), (.029, .04, .321), "cut")
        for y in (-.456, .489):
            k.box((s*1.226, y, .61), (.095, .369, .234), "oak")
            k.box((s*1.248, y, .737), (.163, .397, .048), "reed")
        k.beam((s*.696, -.869, 1.166), (0, -.869, 1.759), .051, .053, "oak")
    k.crest(.048, -.883, 1.548, .983)
    # Ventilated hay loft. The sill is let into the pitch, not balanced
    # above the ridge, with mortised cross braces under the split roof.
    for s in SIDES:
        for r in SIDES:
            k.post(s*.286, .51+r*.344, 1.651, 2.131, .082)
        k.rail((s*.286, .107), (s*.286, .921), 1.901, "tar", .066)
        k.rail((s*.286, .107), (s*.286, .921), 2.069, "oak", .082)
        for j in (-1, 0, 1):
            k.box((s*.286, .51+j*.149, 1.984), (.047, .041, .176), "cut")
    k.roof(0, .51, .971, .791, 2.149, .318, "slate", cross=True, steps=3, ribs=3)
    k.gable_end(0, .083, .761, 2.11, .325)
    k.trough(-.825, -1.18, .636, .315, .086, .343, True)


def nordic_viking(k):
    # Replace the old rounded stock, not the native turf or the horse carving.
    for j in range(-2, 3):
        k.beam((-.20+j*.499, 1.045, .145), (-.20+j*.499, 1.064, .867), .061, .067, "oak")
    for x in (-1.13, -.49, .15, .79):
        k.post(x, -.67, .064, .862, .077)
        k.rail((x, -.662), (x, -.023), .417)
        k.rail((x, -.662), (x, -.023), .565, "cut", .042)
        k.beam((x, -.67, .713), (x+.172, -.67, .89), .052, .054, "cut")
    for x in (-.81, -.17, .47):
        k.beam((x-.231, -.711, .166), (x+.227, -.711, .435), .041, .037, "cut")
        k.box((x, -.703, .493), (.587, .077, .046), "cut")
    # Turf stays held by a line of inset oak ribs; the visible gable rises
    # into a short crossed finial. The grass cap itself is unchanged.
    for s in SIDES:
        for j in range(7):
            u = -1.242+j*.346
            t = (u+.20)/2.17
            rise = max(.0, abs(t)-.359)*.74
            a = (u, .53, 1.454+rise)
            b = (u, .53+s*.294, 1.223+rise*.51)
            c = (u, .53+s*.624, .885)
            k.beam(a, b, .042, .047, "oak")
            k.beam(b, c, .042, .047, "oak")
        for j in range(8):
            u = -1.277+j*.318
            k.beam((u, -.35, 1.115), (u, -.35+s*.235, 1.03), .031, .028, "cut")
            k.beam((u, -.35+s*.235, 1.03), (u, -.35+s*.481, .91), .033, .033, "cut")
        k.beam((.978, .53+s*.628, .829), (.978, .53-s*.096, 1.592), .054, .068, "oak")
        k.beam((.978, .53-s*.096, 1.592), (.978, .53-s*.156, 1.727), .052, .058, "cut")
    k.rail((-1.307, -.35), (1.02, -.35), 1.139, "oak", .072)
    # Inlaid cheek and brow on the existing horse-board relief.
    k.beam((.609, -.91, 1.271), (.817, -.91, 1.17), .028, .03, "cut")
    k.beam((.779, -.91, 1.184), (.735, -.91, 1.044), .025, .031, "gold")
    k.box((.71, -.913, 1.163), (.034, .031, .03), "tar")
    k.trough(.727, -1.147, .747, stone=True)
    k.hitch(1.065, -.546, .547, .472)


def east_asia(k):
    # Lintels for three actual loose boxes under the original hip. The
    # centre bay stays open down to the sunken stone threshold.
    for x in (-.87, -.28, .31, .90):
        k.post(x, .175, .109, 1.031, .089, "clay")
        k.rail((x, .15), (x, .972), .702, "oak", .083)
        for s in SIDES:
            k.beam((x, .162, .812), (x+s*.142, .162, .978), .062, .055, "clay")
            k.box((x+s*.128, .106, .978), (.059, .127, .042), "gold")
    for x in (-.573, .606):
        k.box((x, .155, .319), (.489, .055, .401), "oak")
        for j in (-2, -1, 0, 1, 2):
            k.box((x+j*.085, .112, .38), (.05, .041, .393), "cut")
        for z in (.255, .507):
            k.box((x, .095, z), (.534, .041, .046), "tar")
    k.rail((-1.083, .18), (1.009, .18), 1.011, "clay", .092)
    k.trough(-.601, -1.103, .782, stone=True)
    k.hitch(.433, -1.125, .957)
    # A gatehouse on the hay side; court cistern and free yard opposite.
    for u in (-1.086, -.449):
        for v in (-.758, -.067):
            k.post(u, v, .052, .887, .076, "clay")
            k.box((u, v, .807), (.132, .122, .068), "oak")
            k.box((u, v, .871), (.194, .164, .049), "cut")
    k.rail((-1.163, -.807), (-.387, -.807), .894, "clay", .097)
    k.roof(-.768, -.416, 1.103, .936, .955, .281, "slate", hip=.586, sweep=.101,
           trim="blue", ribs=5, steps=3)
    k.crest(-.76, -.847, .749, .54)
    for s in SIDES:
        k.beam((-.768+s*.271, -.416, 1.248), (-.768+s*.371, -.416, 1.304), .057, .052, "slate")
        k.beam((-.768+s*.371, -.416, 1.304), (-.768+s*.352, -.416, 1.378), .046, .049, "blue")
        y = .67+s*.55
        k.rail((-1.115, y), (1.055, y), 1.069, "slate", .045)


def byzantine_med(k):
    # Corbel the low tiled stable roof onto a three-arched loggia. A warm
    # lime bleached cistern stands outside the court at the rear right.
    for j in range(3):
        x = -.014+j*.453
        k.arch(x, -.581, .059, .402, .166, .058, .112, n=7)
    for j in range(4):
        x = -.24+j*.453
        k.rail((x, -.673), (x, .144), .501, "oak", .061)
        k.box((x, -.569, .55), (.096, .114, .168), "stone")
        k.box((x, -.534, .595), (.158, .228, .068), "chalk")
    k.rail((-.396, -.6), (1.199, -.6), .632, "clay", .054)
    k.trough(.602, -1.077, 1.139, stone=True)
    k.hitch(-.846, -.94, .816, .527)
    for s in SIDES:
        k.rail((-1.322, .612+s*.599), (.531, .612+s*.599), .765, "clay", .041)
        k.rail((-1.193, .612+s*.321), (.397, .612+s*.321), .925, "baked", .029)
        k.rail((-.254, -.171+s*.213), (1.033, -.171+s*.213), .706, "clay", .03)
    for x in (.716, 1.241):
        for y in (.286, .933):
            k.post(x, y, .045, .979, .087, "chalk")
            k.box((x, y, .851), (.148, .177, .088), "clay")
    k.arch(.979, .288, .051, .68, .213, .103, .165)
    k.trough(.968, .612, .573, .467, .058, .451, True)
    k.roof(.975, .618, .923, .972, 1.006, .37, "baked", hip=.42, trim="clay", ribs=5, steps=3)
    k.crest(.745, -.279, 1.018, .854, "gold")
    k.post(.68, -.254, .581, .845, .065)


def desert_oasis(k):
    # Segmental brick fronts sit just inside the deep reed overhang.
    for x, r in ((-.801, .296), (-.04, .296), (.68, .259)):
        k.arch(x, -.058, .064, .791, r, .075, .141, ("stone", "chalk"))
    for x in (-1.18, -.42, .34, 1.02):
        k.box((x, -.038, 1.011), (.121, .157, .317), "stone")
        k.box((x, -.038, 1.115), (.192, .22, .091), "chalk")
    for j in range(9):
        x = -1.239+j*.287
        k.beam((x, -.192, 1.24), (x, 1.112, 1.546), .042, .052, "oak")
    for j in range(4):
        k.rail((-1.291, -.157+j*.403), (1.125, -.157+j*.403), 1.243+j*.093, "cut", .061)
    # Raised exhaust lantern. Slatted sides admit light through the roof.
    for s in SIDES:
        for r in SIDES:
            k.post(-.713+s*.214, .635+r*.203, 1.316, 1.96, .081, "stone")
        k.rail((-.991, .635+s*.21), (-.441, .635+s*.21), 1.642, "chalk", .094)
        for j in (-1, 0, 1):
            k.box((-.713+s*.219, .635+.091*j, 1.793), (.048, .037, .271), "oak")
            k.box((-.713+.091*j, .635+s*.216, 1.793), (.032, .057, .281), "oak")
    k.box((-.71, .635, 1.583), (.537, .524, .209), "stone")
    k.box((-.71, .635, 1.95), (.591, .576, .071), "clay")
    k.box((-.71, .635, 2.016), (.652, .622, .081), "chalk")
    k.trough(-.571, -1.153, 1.057, stone=True)
    # Projecting cedar louvre below the scarp of the reed roof.
    k.box((1.081, .459, .635), (.051, .416, .311), "shade")
    for j in range(-2, 3):
        k.box((1.113, .459+j*.088, .635), (.055, .025, .336), "cut")
    for s in SIDES:
        k.box((1.115, .459, .635+s*.158), (.147, .501, .064), "chalk")
    k.reeded(.906, -.464, .054, .186, .5)
    for j in range(3):
        x = .516+j*.214
        k.box((x, -1.148, .118), (.209, .357, .126), "stone")
    k.crest(-.024, -.196, 1.473, .885)
    k.box((-.058, -.18, 1.269), (.107, .096, .122), "cut")


def ironforge_guild(k):
    # Keep the original horses and their approaches free. Build the raised
    # hay winch over the shed instead of covering the horses with a loft.
    for s in SIDES:
        for v in (.591, 1.076):
            k.box((s*.342, v, 1.232), (.082, .086, .608), "oak")
            k.box((s*.342, v, 1.451), (.14, .109, .062), "cut")
        k.rail((s*.34, .511), (s*.34, 1.151), 1.509, "oak")
        k.rail((-.389, .828+s*.246), (.389, .828+s*.246), 1.506, "tar")
        for i in range(3):
            x = s*(.539+i*.34)
            k.beam((x, .473, .919), (x, .819, 1.113), .033, .04, "blue")
            k.beam((x, .819, 1.113), (x, 1.171, .913), .033, .04, "blue")
        k.beam((s*1.176, .51, .527), (s*.871, .51, .873), .059, .065, "cut")
    k.roof(0, .809, 1.046, .704, 1.535, .336, "jade", steps=2, rafters=True)
    k.crest(.019, .441, 1.294, .677)
    k.box((0, .452, 1.242), (.077, .075, .382), "oak")
    k.trough(-.669, -1.301, 1.004, .251, .047, .214, True)
    for x in (-1.248, 0, 1.248):
        k.box((x, -.971, .599), (.129, .142, .081), "gold")
        k.box((x, .511, .582), (.136, .143, .062), "oak")
    k.rail((.174, -1.127), (1.171, -1.127), .348, "cut", .054)


def steppe_nomad(k):
    # Oval remount court stays open. Two hanging fabrics bridge the rear
    # hurdle: a deep weatherproof shade and its smaller upwind rain flap.
    for x in (-1.158, -.48, .182, .826):
        k.post(x, .319, .09, .918, .073)
        k.post(x, .978, .086, 1.186, .064)
        k.beam((x, .318, .882), (x, .981, 1.166), .054, .068, "oak")
        k.rail((x, .296), (x, .934), .461, "cut")
        k.rail((x, .296), (x, .934), .639, "oak", .046)
    for j in range(3):
        u = -.819+j*.66
        for v in (.321, 1.014):
            k.rail((u-.373, v), (u+.362, v), .882 if v < .5 else 1.129, "oak")
        def p(i, y, z):
            return u+i*.33, y, z+abs(i)*.065
        profile = ((.126, .776), (.126, .963), (.478, 1.208), (.759, 1.338), (1.213, .991))
        for side in SIDES:
            for i in range(4):
                a, b = profile[i], profile[i+1]
                strip = [p(0, *a), p(side, *a), p(side, *b), p(0, *b)]
                if side < 0:
                    strip.reverse()
                k.panel(strip, ("clay" if j == 1 else "jade") if not i else "chalk")
                underside = [(x, y+.012, z-.023) for x, y, z in strip]
                k.panel(underside[::-1], "stone")
                if side < 0 or j == 2:
                    k.beam(p(side, *a), p(side, *b), .029, .031, "oak")
            k.beam(p(0, .759, 1.338), p(side, .759, 1.338), .041, .039, "cut")
        k.box((u, .164, .852), (.087, .071, .079), "gold")
    k.trough(.638, .481, .666, .275, .093, .311)
    k.hitch(-.649, -.245, .794, .592)
    k.reeded(.968, .045, .088, .179, .487)
    k.reeded(.912, -.297, .088, .158, .423)
    k.crest(-.487, .182, 1.102, .687)
    k.post(-.493, .216, .716, 1.033, .061)
